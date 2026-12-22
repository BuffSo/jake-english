// The app update rules (spec app-auto-update 「폰 앱」, ADR-0016). Pure: the flow (updater.ts) and the band
// (ui/UpdateBand.tsx) read them, the tests need no device.
import type { Latest } from "../api/types";

export type { Latest } from "../api/types";

export const DAY_MS = 86_400_000;
// coming back to the front checks again only after this long, so a trip to the installer or settings does not
// ask again each time
export const ACTIVE_GAP_MS = 1_800_000;

const isText = (v: unknown): v is string => typeof v === "string";
const isCount = (v: unknown): v is number => typeof v === "number" && Number.isInteger(v) && v >= 1;

// null for anything that is not the newest-version shape: the app then stays quiet
export function parseLatest(raw: unknown): Latest | null {
  if (typeof raw !== "object" || raw === null) return null;
  const r = raw as Record<string, unknown>;
  if (!isCount(r.versionCode) || !isText(r.version) || !isText(r.builtAt) || !isCount(r.sizeBytes)) return null;
  if (!isText(r.md5) || !/^[0-9a-f]{32}$/i.test(r.md5) || !isText(r.commit)) return null;
  return {
    versionCode: r.versionCode,
    version: r.version,
    builtAt: r.builtAt,
    sizeBytes: r.sizeBytes,
    md5: r.md5,
    commit: r.commit,
  };
}

export const apkName = (vc: number) => `jake-english-${vc}.apk`;
export const partName = (vc: number) => `${apkName(vc)}.part`;
const OURS = /^jake-english-(\d+)\.apk(\.part)?$/;

export function checkOnActive(lastCheckAt: number | null, now: number): boolean {
  if (lastCheckAt === null) return true;
  const gap = now - lastCheckAt;
  return gap < 0 || gap >= ACTIVE_GAP_MS; // a clock that went back must not stop checks
}

export type Mark = { versionCode: number; at: number } | null;
// later: 「✕」 on that version; bad: its file did not match the manifest (size or md5)
export type Memo = { later: Mark; bad: Mark };

// within a day of the mark, for that version only; a mark in the future (the clock went back) counts as passed
function withinDay(mark: Mark, vc: number, now: number): boolean {
  if (!mark || mark.versionCode !== vc) return false;
  const gap = now - mark.at;
  return gap >= 0 && gap < DAY_MS;
}

function parseMark(v: unknown): Mark {
  if (typeof v !== "object" || v === null) return null;
  const m = v as Record<string, unknown>;
  return typeof m.versionCode === "number" && typeof m.at === "number" ? { versionCode: m.versionCode, at: m.at } : null;
}

// the memo file's text (null when there is none); anything unreadable is an empty memo
export function parseMemo(text: string | null): Memo {
  let raw: unknown = null;
  try {
    raw = text ? JSON.parse(text) : null;
  } catch {
    raw = null;
  }
  const r = (typeof raw === "object" && raw !== null ? raw : {}) as Record<string, unknown>;
  return { later: parseMark(r.later), bad: parseMark(r.bad) };
}

export const isLater = (later: Mark, vc: number, now: number) => withinDay(later, vc, now);
// a version whose file did not match is fetched again by hand (「다시 시도」) only, for a day: not 22MB per check
export const autoDownload = (bad: Mark, vc: number, now: number) => !withinDay(bad, vc, now);

// files of ours to remove from the update folder: every half download, and every apk but the one wanted that is
// still newer than the installed app. `keep` "newer" is for when the newest is not known (the Mac not reached): a
// checked apk above the installed app may still be the one to install, so only installed and older ones go.
// Names that are not ours stay.
export function staleFiles(names: string[], installed: number, keep: number | "newer" | null): string[] {
  return names.filter((name) => {
    const m = OURS.exec(name);
    if (!m) return false;
    if (m[2]) return true;
    const vc = Number(m[1]);
    if (vc <= installed) return true;
    return keep !== "newer" && vc !== keep;
  });
}

export function fileMatches(facts: { size: number; md5: string }, latest: Latest): boolean {
  return facts.size === latest.sizeBytes && facts.md5.toLowerCase() === latest.md5.toLowerCase();
}

export type Phase =
  | { kind: "idle" }
  | { kind: "ask"; latest: Latest }
  | { kind: "downloading"; latest: Latest }
  | { kind: "ready"; latest: Latest; tapped: boolean }
  | { kind: "failed"; latest: Latest };

export type Band = { title: string; sub: string; action: "download" | "install" | "retry" | null; closable: boolean };

// the date as the Mac wrote it, so the phone's time zone does not move it to another day
export function buildDay(builtAt: string): string {
  const m = /^\d{4}-(\d{2})-(\d{2})/.exec(builtAt);
  return m ? `${Number(m[1])}월 ${Number(m[2])}일` : "";
}

export const sizeMb = (bytes: number) => `${Math.round(bytes / 1048576)}MB`;

// the words of the band on the first screen (spec 「띠」). Never 「판」: 「버전」, 「새 버전」, 「업데이트」.
export function bandFor(phase: Phase): Band | null {
  switch (phase.kind) {
    case "idle":
      return null;
    case "ask":
      return {
        title: `새 버전이 있어요 (${sizeMb(phase.latest.sizeBytes)})`,
        sub: "와이파이가 아니어서 받기 전에 물어요",
        action: "download",
        closable: true,
      };
    case "downloading":
      return { title: "새 버전을 받고 있어요", sub: "다 받으면 여기서 설치할 수 있어요", action: null, closable: false };
    case "ready": {
      const day = buildDay(phase.latest.builtAt);
      const sub = phase.tapped
        ? "허용을 켰으면 「설치」를 한 번 더 눌러 주세요"
        : `${day ? `${day} 빌드 · ` : ""}설치하면 앱이 잠깐 닫혀요`;
      return { title: "새 버전이 준비됐어요", sub, action: "install", closable: true };
    }
    case "failed":
      return { title: "새 버전을 받지 못했어요", sub: "", action: "retry", closable: true };
  }
}
