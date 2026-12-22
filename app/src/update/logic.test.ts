// The app update rules (spec app-auto-update 「폰 앱」): pure functions, no device.
import latestExample from "../../../contract/app-latest.json";
import {
  ACTIVE_GAP_MS,
  DAY_MS,
  type Latest,
  type Phase,
  apkName,
  autoDownload,
  bandFor,
  buildDay,
  checkOnActive,
  fileMatches,
  isLater,
  parseLatest,
  parseMemo,
  partName,
  sizeMb,
  staleFiles,
} from "./logic";

const L: Latest = { ...latestExample };
const NOW = Date.UTC(2026, 11, 22, 5, 0, 0);
const MIN = 60_000;

describe("parseLatest", () => {
  test("reads the contract example", () => {
    expect(parseLatest(latestExample)).toEqual(latestExample);
  });

  test("ignores keys it does not know", () => {
    expect(parseLatest({ ...latestExample, notes: "x" })).toEqual(latestExample);
  });

  test.each([
    ["null", null],
    ["a string", "{}"],
    ["versionCode 0", { ...latestExample, versionCode: 0 }],
    ["versionCode not whole", { ...latestExample, versionCode: 1.5 }],
    ["versionCode as text", { ...latestExample, versionCode: "515040" }],
    ["sizeBytes 0", { ...latestExample, sizeBytes: 0 }],
    ["md5 short", { ...latestExample, md5: "abc" }],
    ["no commit", { ...latestExample, commit: undefined }],
    ["builtAt a number", { ...latestExample, builtAt: 5 }],
  ])("refuses %s", (_, raw) => {
    expect(parseLatest(raw)).toBeNull();
  });
});

test("file names", () => {
  expect(apkName(515040)).toBe("jake-english-515040.apk");
  expect(partName(515040)).toBe("jake-english-515040.apk.part");
});

describe("checkOnActive", () => {
  test("checks when nothing was checked yet", () => expect(checkOnActive(null, NOW)).toBe(true));
  test("not within 30 minutes", () => expect(checkOnActive(NOW - 29 * MIN, NOW)).toBe(false));
  test("after 30 minutes", () => {
    expect(checkOnActive(NOW - ACTIVE_GAP_MS, NOW)).toBe(true);
    expect(checkOnActive(NOW - 31 * MIN, NOW)).toBe(true);
  });
  test("a clock that went back does not stop checks", () => expect(checkOnActive(NOW + 5 * MIN, NOW)).toBe(true));
});

describe("isLater", () => {
  const vc = L.versionCode;
  test("hides the same version for a day", () => {
    expect(isLater({ versionCode: vc, at: NOW - (DAY_MS - MIN) }, vc, NOW)).toBe(true);
    expect(isLater({ versionCode: vc, at: NOW - DAY_MS }, vc, NOW)).toBe(false);
  });
  test("a newer version shows at once", () => expect(isLater({ versionCode: vc, at: NOW }, vc + 1, NOW)).toBe(false));
  test("a mark in the future (clock went back) does not hide forever", () =>
    expect(isLater({ versionCode: vc, at: NOW + MIN }, vc, NOW)).toBe(false));
  test("no mark", () => expect(isLater(null, vc, NOW)).toBe(false));
});

describe("autoDownload", () => {
  const vc = L.versionCode;
  test("a version whose file did not match waits a day", () => {
    expect(autoDownload({ versionCode: vc, at: NOW - (DAY_MS - MIN) }, vc, NOW)).toBe(false);
    expect(autoDownload({ versionCode: vc, at: NOW - DAY_MS }, vc, NOW)).toBe(true);
  });
  test("a newer version downloads even when an older one is blocked", () =>
    expect(autoDownload({ versionCode: vc, at: NOW }, vc + 1, NOW)).toBe(true));
  test("a mark in the future does not block forever", () =>
    expect(autoDownload({ versionCode: vc, at: NOW + MIN }, vc, NOW)).toBe(true));
  test("no mark", () => expect(autoDownload(null, vc, NOW)).toBe(true));
});

describe("staleFiles", () => {
  test("removes parts, the installed and older apks, keeps the wanted one and unknown files", () => {
    expect(
      staleFiles(["jake-english-5.apk", "jake-english-6.apk.part", "jake-english-7.apk", "other.txt"], 5, 7),
    ).toEqual(["jake-english-5.apk", "jake-english-6.apk.part"]);
  });
  test("with nothing to keep every apk goes", () => {
    expect(staleFiles(["jake-english-8.apk", "jake-english-9.apk.part", "notes"], 7, null)).toEqual([
      "jake-english-8.apk",
      "jake-english-9.apk.part",
    ]);
  });
  test("not knowing the newest keeps every checked apk above the installed one", () => {
    expect(
      staleFiles(["jake-english-5.apk", "jake-english-6.apk.part", "jake-english-7.apk", "other.txt"], 5, "newer"),
    ).toEqual(["jake-english-5.apk", "jake-english-6.apk.part"]);
  });
  test("a kept file already installed goes", () => {
    expect(staleFiles(["jake-english-7.apk"], 7, 7)).toEqual(["jake-english-7.apk"]);
  });
  test("names that only look alike stay", () => {
    expect(staleFiles(["jake-english-7.apk.bak", "xjake-english-7.apk", "jake-english-.apk"], 1, null)).toEqual([]);
  });
});

describe("fileMatches", () => {
  test("same size and md5, any case", () => {
    expect(fileMatches({ size: L.sizeBytes, md5: L.md5.toUpperCase() }, L)).toBe(true);
  });
  test("size differs", () => expect(fileMatches({ size: L.sizeBytes - 1, md5: L.md5 }, L)).toBe(false));
  test("md5 differs", () => expect(fileMatches({ size: L.sizeBytes, md5: "f".repeat(32) }, L)).toBe(false));
});

test("buildDay reads the date as written, whatever the phone's time zone", () => {
  expect(buildDay("2026-12-22T23:30:00+09:00")).toBe("12월 22일");
  expect(buildDay("2026-01-05T00:10:00-08:00")).toBe("1월 5일");
  expect(buildDay("soon")).toBe("");
});

test("sizeMb", () => {
  expect(sizeMb(22754304)).toBe("22MB");
  expect(sizeMb(1048576 * 1.6)).toBe("2MB");
});

describe("bandFor", () => {
  const latest: Latest = { ...L, builtAt: "2026-12-22T14:05:00+09:00", sizeBytes: 22754304 };
  const bands: [Phase, ReturnType<typeof bandFor>][] = [
    [{ kind: "idle" }, null],
    [
      { kind: "ask", latest },
      { title: "새 버전이 있어요 (22MB)", sub: "와이파이가 아니어서 받기 전에 물어요", action: "download", closable: true },
    ],
    [
      { kind: "downloading", latest },
      { title: "새 버전을 받고 있어요", sub: "다 받으면 여기서 설치할 수 있어요", action: null, closable: false },
    ],
    [
      { kind: "ready", latest, tapped: false },
      { title: "새 버전이 준비됐어요", sub: "12월 22일 빌드 · 설치하면 앱이 잠깐 닫혀요", action: "install", closable: true },
    ],
    [
      { kind: "ready", latest, tapped: true },
      {
        title: "새 버전이 준비됐어요",
        sub: "허용을 켰으면 「설치」를 한 번 더 눌러 주세요",
        action: "install",
        closable: true,
      },
    ],
    [
      { kind: "failed", latest },
      { title: "새 버전을 받지 못했어요", sub: "", action: "retry", closable: true },
    ],
  ];

  test.each(bands)("%j", (phase, band) => {
    expect(bandFor(phase)).toEqual(band);
  });

  test("no band says 판", () => {
    for (const [phase] of bands) {
      const b = bandFor(phase);
      if (b) expect(b.title + b.sub).not.toContain("판");
    }
  });

  test("ready without a readable build date drops the date", () => {
    expect(bandFor({ kind: "ready", latest: { ...latest, builtAt: "?" }, tapped: false })?.sub).toBe(
      "설치하면 앱이 잠깐 닫혀요",
    );
  });
});

describe("parseMemo", () => {
  test("reads what was saved", () => {
    const memo = { later: { versionCode: 5, at: 100 }, bad: null };
    expect(parseMemo(JSON.stringify(memo))).toEqual(memo);
  });
  test.each([[null], [""], ["{"], ["[]"], ['{"later": {"versionCode": "5", "at": 1}}'], ['{"bad": 3}']])(
    "a missing or broken file is an empty memo: %j",
    (text) => {
      expect(parseMemo(text)).toEqual({ later: null, bad: null });
    },
  );
  test("keeps the good mark when the other is broken", () => {
    expect(parseMemo('{"later": {"versionCode": 7, "at": 2}, "bad": "x"}')).toEqual({
      later: { versionCode: 7, at: 2 },
      bad: null,
    });
  });
});
