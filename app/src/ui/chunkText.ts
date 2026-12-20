// The key chunk of a sentence (spec key-chunk 4): the Mac sends the chunk in the sentence's own letters, so the app
// finds it by its first place in the text, with no case folding. The three lines compare word by word instead, since
// their words carry punctuation and come in syllables.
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

// The first run of three-line words (both ends included) that reads as the chunk's words, or null. Words that do not
// line up with the chunk (a different word count, a word split in two) give no match, so the three lines stay unpainted.
export function chunkWordRange(
  three: ThreeLine,
  chunk?: string | null,
): [number, number] | null {
  const want = (chunk ?? "").split(/\s+/).map(norm).filter(Boolean);
  if (want.length === 0) return null;
  const have = three.words.map((w) => norm(w.syl.map((s) => s.en).join("")));
  for (let i = 0; i + want.length <= have.length; i++) {
    if (want.every((w, k) => have[i + k] === w))
      return [i, i + want.length - 1];
  }
  return null;
}
