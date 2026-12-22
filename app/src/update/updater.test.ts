// The update flow (spec app-auto-update 「흐름」, 「받기에 실패하면」) against in-memory device parts.
import latestExample from "../../../contract/app-latest.json";
import { DAY_MS, type Latest, type Memo, apkName, partName } from "./logic";
import { type UpdateDeps, createUpdater } from "./updater";

const MIN = 60_000;
const NEW: Latest = { ...latestExample };
const VC = NEW.versionCode;

type Fake = UpdateDeps & {
  files: Map<string, { size: number; md5: string }>;
  memo: Memo;
  wifi: boolean;
  installedVc: number;
  latestValue: Latest | null;
  clock: number;
  downloads: string[];
  opened: string[];
  latestCalls: number;
  failDownload: boolean;
  badFile: boolean;
  failInstaller: boolean;
};

function fake(over: Partial<Fake> = {}): Fake {
  const f: Fake = {
    files: new Map(),
    memo: { later: null, bad: null },
    wifi: true,
    installedVc: VC - 10,
    latestValue: NEW,
    clock: Date.UTC(2026, 11, 22, 5, 0, 0),
    downloads: [],
    opened: [],
    latestCalls: 0,
    failDownload: false,
    badFile: false,
    failInstaller: false,
    installed: async () => f.installedVc,
    latest: async () => {
      f.latestCalls++;
      return f.latestValue;
    },
    onWifi: async () => f.wifi,
    listFiles: async () => [...f.files.keys()],
    deleteFile: async (name) => {
      f.files.delete(name);
    },
    fileFacts: async (name) => f.files.get(name) ?? null,
    download: async (vc, name) => {
      f.downloads.push(name);
      if (f.failDownload) {
        f.files.set(name, { size: 3, md5: "0".repeat(32) }); // a half file left behind
        throw new Error("network");
      }
      const latest = f.latestValue!;
      f.files.set(name, { size: latest.sizeBytes, md5: f.badFile ? "f".repeat(32) : latest.md5 });
    },
    rename: async (from, to) => {
      const v = f.files.get(from)!;
      f.files.delete(from);
      f.files.set(to, v);
    },
    openInstaller: async (name) => {
      f.opened.push(name);
      if (f.failInstaller) throw new Error("no installer");
    },
    loadMemo: async () => ({ ...f.memo }),
    saveMemo: async (m) => {
      f.memo = { ...m };
    },
    now: () => f.clock,
    ...over,
  };
  return Object.assign(f, over);
}

test("no latest: idle and half downloads removed", async () => {
  const f = fake({ latestValue: null });
  f.files.set(partName(VC), { size: 1, md5: "" });
  f.files.set("other.txt", { size: 1, md5: "" });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "idle" });
  expect([...f.files.keys()]).toEqual(["other.txt"]);
});

test("no latest (Mac not reached) keeps a checked newer apk and the band", async () => {
  const f = fake();
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "ready", latest: NEW, tapped: false });
  f.latestValue = null;
  await u.check();
  expect(u.phase()).toEqual({ kind: "ready", latest: NEW, tapped: false });
  expect([...f.files.keys()]).toEqual([apkName(VC)]);
});

test("not newer: idle and the downloaded apk removed", async () => {
  const f = fake({ installedVc: VC });
  f.files.set(apkName(VC), { size: NEW.sizeBytes, md5: NEW.md5 });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "idle" });
  expect(f.files.size).toBe(0);
  expect(f.downloads).toEqual([]);
});

test("wifi downloads to ready", async () => {
  const f = fake();
  f.files.set(apkName(VC - 5), { size: 1, md5: "" }); // an older version downloaded before
  const u = createUpdater(f);
  await u.check();
  expect(f.downloads).toEqual([partName(VC)]);
  expect([...f.files.keys()]).toEqual([apkName(VC)]);
  expect(u.phase()).toEqual({ kind: "ready", latest: NEW, tapped: false });
});

test("mobile data asks, then downloads on 받기", async () => {
  const f = fake({ wifi: false });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "ask", latest: NEW });
  expect(f.downloads).toEqual([]);
  await u.download();
  expect(u.phase()).toEqual({ kind: "ready", latest: NEW, tapped: false });
});

test("a ready file is reused", async () => {
  const f = fake();
  f.files.set(apkName(VC), { size: NEW.sizeBytes, md5: NEW.md5 });
  const u = createUpdater(f);
  await u.check();
  expect(f.downloads).toEqual([]);
  expect(u.phase()).toEqual({ kind: "ready", latest: NEW, tapped: false });
});

test("network failure: failed, half file removed, tried again at the next check", async () => {
  const f = fake({ failDownload: true });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "failed", latest: NEW });
  expect(f.files.size).toBe(0);
  expect(f.memo.bad).toBeNull();
  f.failDownload = false;
  await u.check();
  expect(f.downloads).toEqual([partName(VC), partName(VC)]);
  expect(u.phase().kind).toBe("ready");
});

test("md5 mismatch: held for a day, 다시 시도 still downloads", async () => {
  const f = fake({ badFile: true });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "failed", latest: NEW });
  expect(f.files.size).toBe(0);
  expect(f.memo.bad).toEqual({ versionCode: VC, at: f.clock });

  await u.check();
  expect(f.downloads).toHaveLength(1);
  expect(u.phase()).toEqual({ kind: "failed", latest: NEW });

  f.badFile = false;
  await u.download();
  expect(f.downloads).toHaveLength(2);
  expect(u.phase().kind).toBe("ready");
});

test("md5 mismatch: the next day the check downloads again", async () => {
  const f = fake({ badFile: true });
  const u = createUpdater(f);
  await u.check();
  f.badFile = false;
  f.clock += 25 * 60 * MIN;
  await u.check();
  expect(f.downloads).toHaveLength(2);
  expect(u.phase().kind).toBe("ready");
});

test("「✕」 hides that version for a day, a newer one shows", async () => {
  const f = fake();
  const u = createUpdater(f);
  await u.check();
  await u.later();
  expect(u.phase()).toEqual({ kind: "idle" });
  expect(f.memo.later).toEqual({ versionCode: VC, at: f.clock });

  f.clock += 60 * MIN;
  await u.check();
  expect(u.phase()).toEqual({ kind: "idle" });

  f.latestValue = { ...NEW, versionCode: VC + 1 };
  await u.check();
  expect(u.phase().kind).toBe("ready");
});

test("「✕」 is remembered by a new updater (the app restarted)", async () => {
  const f = fake();
  await createUpdater(f).check();
  const first = createUpdater(f);
  await first.check();
  await first.later();
  const again = createUpdater(f);
  await again.check();
  expect(again.phase()).toEqual({ kind: "idle" });
  f.clock += DAY_MS;
  await again.check();
  expect(again.phase().kind).toBe("ready");
});

test("설치 opens the installer and remembers the tap", async () => {
  const f = fake();
  const u = createUpdater(f);
  await u.check();
  await u.install();
  expect(f.opened).toEqual([apkName(VC)]);
  expect(u.phase()).toEqual({ kind: "ready", latest: NEW, tapped: true });
  await u.check(); // back from 「이 출처 허용」: still asks for one more tap
  expect(u.phase()).toEqual({ kind: "ready", latest: NEW, tapped: true });
});

test("an installer that does not open leaves the band ready", async () => {
  const f = fake({ failInstaller: true });
  const u = createUpdater(f);
  await u.check();
  await expect(u.install()).resolves.toBeUndefined();
  expect(u.phase()).toEqual({ kind: "ready", latest: NEW, tapped: true });
});

test("coming back checks only after 30 minutes", async () => {
  const f = fake({ latestValue: null });
  const u = createUpdater(f);
  await u.check();
  f.clock += 29 * MIN;
  u.onActive();
  await Promise.resolve();
  expect(f.latestCalls).toBe(1);
  f.clock += 2 * MIN;
  u.onActive();
  await new Promise((r) => setTimeout(r, 0));
  expect(f.latestCalls).toBe(2);
});

test("one check at a time", async () => {
  const f = fake();
  const u = createUpdater(f);
  await Promise.all([u.check(), u.check()]);
  expect(f.latestCalls).toBe(1);
  expect(f.downloads).toHaveLength(1);
});

test("a check that throws stays quiet", async () => {
  const f = fake({
    listFiles: async () => {
      throw new Error("disk");
    },
  });
  const u = createUpdater(f);
  await expect(u.check()).resolves.toBeUndefined();
  expect(u.phase()).toEqual({ kind: "idle" });
});

test("subscribers hear each change and can leave", async () => {
  const f = fake();
  const u = createUpdater(f);
  const seen: string[] = [];
  const off = u.subscribe(() => seen.push(u.phase().kind));
  await u.check();
  expect(seen).toEqual(["downloading", "ready"]);
  off();
  await u.later();
  expect(seen).toEqual(["downloading", "ready"]);
});

test("a download that cannot be renamed does not stay on 받는 중", async () => {
  const f = fake({
    rename: async () => {
      throw new Error("disk full");
    },
  });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "failed", latest: NEW });
  expect(f.files.has(partName(VC))).toBe(false);
});

test("받기 after a newer version went up fetches the newer one", async () => {
  const f = fake({ wifi: false });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "ask", latest: NEW });
  const NEWER = { ...NEW, versionCode: VC + 1 }; // the shown version's apk is gone from the Mac
  f.latestValue = NEWER;
  await u.download();
  expect(f.downloads).toEqual([partName(VC + 1)]);
  expect(u.phase()).toEqual({ kind: "ready", latest: NEWER, tapped: false });
});

test("다시 시도 when the newest is no longer newer than the installed app goes quiet", async () => {
  const f = fake({ failDownload: true });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase().kind).toBe("failed");
  f.latestValue = { ...NEW, versionCode: f.installedVc };
  await u.download();
  expect(u.phase()).toEqual({ kind: "idle" });
});

test("a tap during a check is done after it, not dropped", async () => {
  let open!: () => void;
  const gate = new Promise<void>((r) => (open = r));
  const f = fake();
  const u = createUpdater(f);
  await u.check(); // ready
  f.latest = async () => {
    await gate;
    return f.latestValue;
  };
  const checking = u.check();
  const closing = u.later(); // 「✕」 while the check waits for the Mac
  open();
  await Promise.all([checking, closing]);
  expect(f.memo.later).toEqual({ versionCode: VC, at: f.clock });
  expect(u.phase()).toEqual({ kind: "idle" });
});

test("a memo that cannot be written does not leave the band on 받는 중", async () => {
  const f = fake({
    badFile: true,
    saveMemo: async () => {
      throw new Error("disk");
    },
  });
  const u = createUpdater(f);
  await u.check();
  expect(u.phase()).toEqual({ kind: "failed", latest: NEW });
});

test("받기 tapped twice while the first waits runs one download, even when it fails", async () => {
  const f = fake({ wifi: false });
  const u = createUpdater(f);
  await u.check();
  f.failDownload = true;
  await Promise.all([u.download(), u.download()]);
  expect(f.downloads).toEqual([partName(VC)]);
  expect(u.phase()).toEqual({ kind: "failed", latest: NEW });
});

test("설치 does not put back an older ready band a check replaced meanwhile", async () => {
  let close!: () => void;
  const f = fake();
  const u = createUpdater(f);
  await u.check();
  f.openInstaller = (name) => {
    f.opened.push(name);
    return new Promise<void>((r) => (close = r)); // the installer stays open
  };
  const installing = u.install();
  const NEWER = { ...NEW, versionCode: VC + 1 };
  f.latestValue = NEWER;
  await u.check(); // a newer version went up while the installer was open
  expect(u.phase()).toEqual({ kind: "ready", latest: NEWER, tapped: false });
  close();
  await installing;
  expect(u.phase()).toEqual({ kind: "ready", latest: NEWER, tapped: false });
});
