// The app update flow (spec app-auto-update 「흐름」): ask the Mac for the newest version, download it on wifi (ask
// first on mobile data), check its size and md5, and open Android's installer when 「설치」 is tapped. The device
// parts come in as `UpdateDeps` (device.ts on the phone, plain objects in the tests). Checks and taps run one after
// another, never side by side (「설치」 only opens Android's installer and is not queued); nothing here throws to the
// screen: a failure leaves the band quiet or on 「다시 시도」.
import {
  type Latest,
  type Memo,
  type Phase,
  apkName,
  autoDownload,
  checkOnActive,
  fileMatches,
  isLater,
  partName,
  staleFiles,
} from "./logic";

export type UpdateDeps = {
  installed(): Promise<number>;
  latest(): Promise<Latest | null>;
  onWifi(): Promise<boolean>;
  listFiles(): Promise<string[]>;
  deleteFile(name: string): Promise<void>;
  fileFacts(name: string): Promise<{ size: number; md5: string } | null>;
  download(vc: number, name: string): Promise<void>;
  rename(from: string, to: string): Promise<void>;
  openInstaller(name: string): Promise<void>;
  loadMemo(): Promise<Memo>;
  saveMemo(m: Memo): Promise<void>;
  now(): number;
};

export type Updater = {
  phase(): Phase;
  subscribe(fn: () => void): () => void;
  check(): Promise<void>;
  onActive(): void;
  download(): Promise<void>;
  install(): Promise<void>;
  later(): Promise<void>;
};

const IDLE: Phase = { kind: "idle" };

export function createUpdater(deps: UpdateDeps): Updater {
  let phase: Phase = IDLE;
  let lastCheckAt: number | null = null;
  let tail: Promise<void> = Promise.resolve();
  let checking: Promise<void> | null = null;
  let fetching: Promise<void> | null = null;
  const subscribers = new Set<() => void>();

  function set(next: Phase) {
    phase = next;
    for (const fn of subscribers) fn();
  }

  // one at a time, in order: a tap during a check (「✕」, 「받기」) is done after it, not dropped
  function queue(work: () => Promise<void>): Promise<void> {
    tail = tail.then(work).catch(() => {}); // a broken disk or module must not reach the screen
    return tail;
  }

  // a second check asked for while one waits or runs gets the same promise
  function checkOnce(): Promise<void> {
    if (!checking) {
      checking = queue(runCheck).finally(() => {
        checking = null;
      });
    }
    return checking;
  }

  async function removeStale(installed: number, keep: number | "newer" | null) {
    for (const name of staleFiles(await deps.listFiles(), installed, keep)) {
      await deps.deleteFile(name).catch(() => {});
    }
  }

  async function fetchFile(latest: Latest) {
    const vc = latest.versionCode;
    const part = partName(vc);
    set({ kind: "downloading", latest });
    try {
      await deps.download(vc, part);
    } catch {
      // the network: no mark, so the next check (start, or back after 30 minutes) tries again on wifi
      await deps.deleteFile(part).catch(() => {});
      set({ kind: "failed", latest });
      return;
    }
    const facts = await deps.fileFacts(part).catch(() => null);
    if (facts && fileMatches(facts, latest)) {
      try {
        await deps.rename(part, apkName(vc));
        set({ kind: "ready", latest, tapped: false });
      } catch {
        await deps.deleteFile(part).catch(() => {});
        set({ kind: "failed", latest });
      }
      return;
    }
    // a file that does not match the manifest: held for a day so each check does not fetch 22MB again
    await deps.deleteFile(part).catch(() => {});
    set({ kind: "failed", latest });
    const memo = await deps.loadMemo().catch(() => null);
    if (memo) await deps.saveMemo({ ...memo, bad: { versionCode: vc, at: deps.now() } }).catch(() => {});
  }

  async function runCheck() {
    lastCheckAt = deps.now();
    const memo = await deps.loadMemo();
    const installed = await deps.installed();
    const latest = await deps.latest();
    if (!latest) {
      // 404, the Mac not reached or a wrong shape (spec 「흐름」 1): end quietly. A checked apk above the installed
      // app stays, and so does the band: leaving home wifi before Tailscale is up must not cost 22MB again.
      await removeStale(installed, "newer");
      return;
    }
    if (latest.versionCode <= installed) {
      await removeStale(installed, null);
      set(IDLE);
      return;
    }
    const vc = latest.versionCode;
    await removeStale(installed, vc);
    const now = deps.now();
    if (isLater(memo.later, vc, now)) {
      set(IDLE);
      return;
    }
    if ((await deps.listFiles()).includes(apkName(vc))) {
      // keep 「한 번 더 눌러 주세요」 when coming back from the installer's settings
      const tapped = phase.kind === "ready" && phase.latest.versionCode === vc && phase.tapped;
      set({ kind: "ready", latest, tapped });
      return;
    }
    if (!autoDownload(memo.bad, vc, now)) {
      set({ kind: "failed", latest });
      return;
    }
    if (await deps.onWifi()) await fetchFile(latest);
    else set({ kind: "ask", latest });
  }

  return {
    phase: () => phase,
    subscribe(fn) {
      subscribers.add(fn);
      return () => {
        subscribers.delete(fn);
      };
    },
    check: checkOnce,
    onActive() {
      if (checkOnActive(lastCheckAt, deps.now())) void checkOnce();
    },
    // 「받기」 and 「다시 시도」: by hand, so a version held for a bad file is fetched too. The newest is asked again
    // first: the shown version's apk is gone from the Mac once a newer one is published.
    // A second tap before the band redraws (REVIEW.md 「앱 화면」) gets the same promise: a failed first try must not
    // run a second download right after it.
    download() {
      if (fetching) return fetching;
      fetching = queue(async () => {
        if (phase.kind !== "ask" && phase.kind !== "failed") return;
        const fresh = await deps.latest().catch(() => null);
        if (fresh && fresh.versionCode !== phase.latest.versionCode) {
          const installed = await deps.installed();
          if (fresh.versionCode <= installed) {
            await removeStale(installed, null);
            set(IDLE);
            return;
          }
          await removeStale(installed, fresh.versionCode);
        }
        await fetchFile(fresh ?? phase.latest);
      }).finally(() => {
        fetching = null;
      });
      return fetching;
    },
    // not queued, so the installer opens at once; a check may run meanwhile, so 「한 번 더」 is set only on the band
    // that was tapped
    async install() {
      if (phase.kind !== "ready") return;
      const { latest } = phase;
      await deps.openInstaller(apkName(latest.versionCode)).catch(() => {});
      if (phase.kind === "ready" && phase.latest.versionCode === latest.versionCode) {
        set({ kind: "ready", latest, tapped: true });
      }
    },
    // 「✕」: that version stays hidden for a day
    later: () =>
      queue(async () => {
        if (phase.kind === "idle" || phase.kind === "downloading") return;
        const memo = await deps.loadMemo();
        await deps.saveMemo({ ...memo, later: { versionCode: phase.latest.versionCode, at: deps.now() } });
        set(IDLE);
      }),
  };
}
