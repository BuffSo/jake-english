import type { ThreeLine, Word } from "../api/types";
import { chunkPieces, chunkWordRange } from "./chunkText";

const S = "I'm thinking of going camping this weekend.";

test("pieces around the chunk", () => {
  expect(chunkPieces(S, "I'm thinking of")).toEqual([
    { text: "I'm thinking of", chunk: true },
    { text: " going camping this weekend.", chunk: false },
  ]);
  expect(chunkPieces("Go there, go there.", "go there")).toEqual([
    { text: "Go there, ", chunk: false },
    { text: "go there", chunk: true },
    { text: ".", chunk: false },
  ]);
  expect(chunkPieces(S, "this weekend")).toEqual([
    { text: "I'm thinking of going camping ", chunk: false },
    { text: "this weekend", chunk: true },
    { text: ".", chunk: false },
  ]);
});

test("no chunk or not found: the text alone", () => {
  expect(chunkPieces(S, null)).toEqual([{ text: S, chunk: false }]);
  expect(chunkPieces(S, undefined)).toEqual([{ text: S, chunk: false }]);
  expect(chunkPieces(S, "")).toEqual([{ text: S, chunk: false }]);
  expect(chunkPieces(S, "planning to")).toEqual([{ text: S, chunk: false }]);
});

const word = (...en: string[]): Word => ({
  syl: en.map((e) => ({ en: e, ko: "", m: "n", hi: "" })),
  emph: false,
  link: false,
});
const three = (words: Word[]): ThreeLine => ({ words, reading: "" });

const SEVEN = three([
  word("I'm"),
  word("think", "ing"),
  word("of"),
  word("go", "ing"),
  word("camp", "ing"),
  word("this"),
  word("week", "end."),
]);

test("word range in the three lines", () => {
  expect(chunkWordRange(SEVEN, "I'm thinking of")).toEqual([0, 2]);
  expect(chunkWordRange(SEVEN, "this weekend")).toEqual([5, 6]);
  expect(chunkWordRange(SEVEN, "camping trip")).toBeNull();
  expect(chunkWordRange(SEVEN, null)).toBeNull();
});

test("curly apostrophe and case are matched", () => {
  expect(chunkWordRange(SEVEN, "I’m Thinking of")).toEqual([0, 2]);
});

test("a three line whose words do not line up gives null", () => {
  const split = three([word("I'm"), word("think"), word("ing"), word("of")]);
  expect(chunkWordRange(split, "I'm thinking of")).toBeNull();
});
