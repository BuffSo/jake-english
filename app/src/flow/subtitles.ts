// Ryan's subtitles in the free talk, remembered (spec talk-subtitle-remember): new bubbles come with the last choice of
// 「자막 보기」 / 「자막 접기」, hidden until one is made (free-talk-design 9: a real talk has no subtitles). Kept free of
// React and of the phone's files so it can be tested; `ui/subtitlePref.ts` wires the store to a file.
import type { TalkBubble } from "./talk";

export const SUBTITLE_FILE = "talk-subtitles.json";

// shown only for a saved `{"subtitles": true}`; anything else (no file, a broken or other file) is hidden
export function parseSubtitles(text: string | null): boolean {
  if (!text) return false;
  try {
    const v: unknown = JSON.parse(text);
    return typeof v === "object" && v !== null && !Array.isArray(v) && (v as { subtitles?: unknown }).subtitles === true;
  } catch {
    return false;
  }
}

// `read` gives null when there is no file
export type SubtitleIO = { read: () => Promise<string | null>; write: (text: string) => Promise<void> | void };
export type SubtitlePref = { load: () => Promise<void>; on: () => boolean; set: (on: boolean) => Promise<void> };

export function createSubtitlePref(io: SubtitleIO): SubtitlePref {
  let shown = false;
  // a choice made before the file was read wins over the older file
  let chosen = false;
  // the writes, one after another in the order chosen, so the file ends with the last choice
  let writing: Promise<void> = Promise.resolve();
  return {
    async load() {
      let text: string | null = null;
      try {
        text = await io.read();
      } catch {
        // unreadable: hidden, as on first use
      }
      if (!chosen) shown = parseSubtitles(text);
    },
    on: () => shown,
    set(on) {
      shown = on;
      chosen = true;
      const text = JSON.stringify({ subtitles: on });
      // a failed write keeps the choice while the app runs; the next start reads the last one written
      writing = writing.then(() => io.write(text)).catch(() => {});
      return writing;
    },
  };
}

// Ryan bubbles not seen yet take the remembered choice; a bubble keeps the state it came with
export function withNewBubbles(
  open: Record<number, boolean>,
  bubbles: readonly TalkBubble[],
  remembered: boolean,
): Record<number, boolean> {
  const fresh = bubbles.filter((b) => b.kind === "ryan" && !(b.idx in open));
  if (fresh.length === 0) return open;
  return { ...open, ...Object.fromEntries(fresh.map((b) => [b.idx, remembered])) };
}

// a tap on one bubble's 「자막 보기」 / 「자막 접기」: that bubble flips, and its new state is the one to remember
export function tapSub(open: Record<number, boolean>, idx: number): { open: Record<number, boolean>; remember: boolean } {
  const remember = open[idx] !== true;
  return { open: { ...open, [idx]: remember }, remember };
}
