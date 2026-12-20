// The key chunk of a sentence (spec key-chunk 4): the Mac sends the chunk in the sentence's own letters, so the app
// finds it by its first place in the text, with no case folding. The three lines follow that same place: the words at
// the chunk's place in the text, compared word by word since their words carry punctuation and come in syllables.
import type { ThreeLine } from "../api/types";

export type ChunkPiece = { text: string; chunk: boolean };

export function chunkPieces(text: string, chunk?: string | null): ChunkPiece[] {
  const at = chunk ? text.indexOf(chunk) : -1;
  if (!chunk || at < 0) return [{ text, chunk: false }];
  return [
    { text: text.slice(0, at), chunk: false },
    { text: chunk, chunk: true },
    { text: text.slice(at + chunk.length), chunk: false },
  ].filter((p) => p.text !== "");
}

// lowercase, ’ as ', no punctuation at either end
const norm = (w: string): string =>
  w
    .toLowerCase()
    .replace(/[’‘]/g, "'")
    .replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, "");

// The three-line words (both ends included) at the chunk's place in the text, or null. The place is the one chunkPieces
// paints (the first exact occurrence). The sentence's whitespace words must line up with the three lines' words (same
// count), and the words there must read as the chunk's words; otherwise the three lines stay unpainted.
export function chunkWordRange(
  three: ThreeLine,
  text: string | null | undefined,
  chunk?: string | null,
): [number, number] | null {
  if (!text || !chunk) return null;
  const at = text.indexOf(chunk);
  if (at < 0) return null;
  const count = (s: string): number => s.split(/\s+/).filter(Boolean).length;
  if (count(text) !== three.words.length) return null;
  const first = count(text.slice(0, at));
  const want = chunk.split(/\s+/).filter(Boolean).map(norm);
  if (want.length === 0 || first + want.length > three.words.length) return null;
  const have = three.words.map((w) => norm(w.syl.map((s) => s.en).join("")));
  return want.every((w, k) => have[first + k] === w) ? [first, first + want.length - 1] : null;
}
