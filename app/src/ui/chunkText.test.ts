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

const SEVEN_TEXT = "I'm thinking of going camping this weekend.";

test("word range in the three lines", () => {
  expect(chunkWordRange(SEVEN, SEVEN_TEXT, "I'm thinking of")).toEqual([0, 2]);
  expect(chunkWordRange(SEVEN, SEVEN_TEXT, "this weekend")).toEqual([5, 6]);
  expect(chunkWordRange(SEVEN, SEVEN_TEXT, "camping trip")).toBeNull();
  expect(chunkWordRange(SEVEN, SEVEN_TEXT, null)).toBeNull();
});

test("curly apostrophe and case are matched", () => {
  expect(chunkWordRange(SEVEN, SEVEN_TEXT, "I\u2019m Thinking of")).toBeNull(); // not in the text's letters: no place
  expect(chunkWordRange(SEVEN, SEVEN_TEXT, "I'm thinking of")).toEqual([0, 2]);
  // the three lines' words are compared normalized
  const curly = three([word("I\u2019m"), word("Think", "ing"), word("of")]);
  expect(chunkWordRange(curly, "I'm thinking of", "I'm thinking of")).toEqual([0, 2]);
});

test("a three line whose words do not line up gives null", () => {
  const split = three([word("I'm"), word("think"), word("ing"), word("of")]);
  expect(chunkWordRange(split, "I'm thinking of", "I'm thinking of")).toBeNull();
});

test("the three lines paint the text's chunk place, not the first run of words", () => {
  const T = "go, there and go there";
  const t = three([word("go,"), word("there"), word("and"), word("go"), word("there")]);
  expect(chunkWordRange(t, T, "go there")).toEqual([3, 4]);
});

test("no text: no paint", () => {
  expect(chunkWordRange(SEVEN, null, "this weekend")).toBeNull();
  expect(chunkWordRange(SEVEN, "", "this weekend")).toBeNull();
});

test("a different word count gives null", () => {
  const six = three(SEVEN.words.slice(0, 6));
  expect(chunkWordRange(six, SEVEN_TEXT, "I'm thinking of")).toBeNull();
});
