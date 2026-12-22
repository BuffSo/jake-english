import * as fs from "fs";
import * as path from "path";

import { NAME_MAX } from "../flow/talkHistory";
import { NdjsonSplitter } from "./ndjson";
import {
  type Home,
  EVENT_TYPES,
  FIX_KEYS,
  HEARD_TRY_KEYS,
  LATEST_KEYS,
  ISSUE_KEYS,
  LINE_KEYS,
  PAST_KEYS,
  PICK_KEYS,
  RESUME_KEYS,
  ROLEPLAY_KEYS,
  SAVED_KEYS,
  SUMMARY_KEYS,
  SYLLABLE_KEYS,
  TALK_END_KEYS,
  TALK_EVENT_TYPES,
  TALK_ITEM_KEYS,
  TALK_ROW_KEYS,
  TOPIC_KEYS,
  TRANSCRIPT_KEYS,
  TRY_KEYS,
} from "./types";
import roleplay from "../../../contract/roleplay.json";
import lineUser from "../../../contract/line-user.json";
import summary from "../../../contract/summary.json";
import past from "../../../contract/past.json";
import saved from "../../../contract/saved.json";
import { homeVideo } from "../flow/homeLines";
import homeTopics from "../../../contract/home-topics.json";
import homeVideoExample from "../../../contract/home-video.json";
import resume from "../../../contract/resume.json";
import talk from "../../../contract/talk.json";
import talkEnd from "../../../contract/talk-end.json";
import talks from "../../../contract/talks.json";
import talkName from "../../../contract/talk-name.json";
import appLatest from "../../../contract/app-latest.json";

const sorted = (a: readonly string[]) => [...a].sort();

test("roleplay example has the keys the app reads", () => {
  expect(sorted(Object.keys(roleplay))).toEqual(sorted(ROLEPLAY_KEYS));
  for (const l of roleplay.lines) expect(sorted(Object.keys(l))).toEqual(sorted(LINE_KEYS));
});

test("user line example has three lines with syllable keys", () => {
  expect(sorted(Object.keys(lineUser))).toEqual(sorted(LINE_KEYS));
  for (const w of lineUser.three.words) for (const s of w.syl) expect(sorted(Object.keys(s))).toEqual(sorted(SYLLABLE_KEYS));
});

test("every example event type is known", () => {
  const text = fs.readFileSync(path.join(__dirname, "../../../contract/attempt-events.ndjson"), "utf8");
  const events = new NdjsonSplitter().push(text) as { type: string }[];
  expect(events.length).toBeGreaterThan(3);
  for (const e of events) expect(EVENT_TYPES).toContain(e.type);
});

test("summary example has the keys the end screen reads", () => {
  expect(sorted(Object.keys(summary))).toEqual(sorted(SUMMARY_KEYS));
  for (const l of summary.lines) {
    expect(sorted(Object.keys(l))).toEqual(sorted(TRANSCRIPT_KEYS));
    expect(sorted(Object.keys(l.line))).toEqual(sorted(LINE_KEYS));
    for (const t of l.tries) {
      expect(sorted(Object.keys(t))).toEqual(sorted(TRY_KEYS));
      for (const i of t.issues) expect(sorted(Object.keys(i))).toEqual(sorted(ISSUE_KEYS));
    }
  }
});

test("past and saved examples have the keys the review screens read", () => {
  for (const i of past.items) expect(sorted(Object.keys(i))).toEqual(sorted(PAST_KEYS));
  // `chunk` (key-chunk spec 3) is on a saved sentence only when it has one: a piece of its text
  for (const i of saved.items as { text: string; chunk?: string }[]) {
    expect(sorted(Object.keys(i).filter((k) => k !== "chunk"))).toEqual(sorted(SAVED_KEYS));
    if (i.chunk !== undefined) expect(i.chunk.length > 0 && i.text.includes(i.chunk)).toBe(true);
  }
});

test("home topics example has the keys the situation screen reads", () => {
  for (const t of homeTopics.topics) {
    expect(sorted(Object.keys(t))).toEqual(sorted(TOPIC_KEYS));
    for (const p of t.picks) expect(sorted(Object.keys(p))).toEqual(sorted(PICK_KEYS));
  }
});

test("home video example gives the first screen both of Ryan's videos", () => {
  const home = homeVideoExample as unknown as Pick<Home, "images" | "videos">;
  expect(homeVideo(home, false)).toBe("/videos/open-1.mp4?v=1");
  expect(homeVideo(home, true)).toBe("/videos/again.mp4?v=1");
});

test("resume example has the keys the situation screen reads", () => {
  expect(sorted(Object.keys(resume.resume))).toEqual(sorted(RESUME_KEYS));
  expect(sorted(Object.keys(resume.resume.roleplay))).toEqual(sorted(ROLEPLAY_KEYS));
  expect(resume.resume.said.length).toBeGreaterThan(0);
  for (const s of resume.resume.said) expect(sorted(Object.keys(s))).toEqual(sorted(HEARD_TRY_KEYS));
});

test("talk example has the keys the talk screens read", () => {
  expect(sorted(Object.keys(talk))).toEqual(sorted(ROLEPLAY_KEYS));
  for (const l of talk.lines) {
    expect(sorted(Object.keys(l))).toEqual(sorted(LINE_KEYS));
    if (l.fix) expect(sorted(Object.keys(l.fix))).toEqual(sorted(FIX_KEYS));
  }
});

test("talk events example types are known", () => {
  const text = fs.readFileSync(path.join(__dirname, "../../../contract/talk-events.ndjson"), "utf8");
  const events = new NdjsonSplitter().push(text) as { type: string }[];
  expect(events.length).toBeGreaterThan(3);
  for (const e of events) expect(TALK_EVENT_TYPES).toContain(e.type);
  // a reply with Ryan's say-it sentence carries `say` on top of the usual keys
  const replies = events.filter((e) => e.type === "reply") as unknown as { say?: Record<string, unknown> }[];
  const withSay = replies.find((e) => e.say);
  expect(withSay).toBeDefined();
  // it may also carry the key chunk, a piece of its own text
  expect(sorted(Object.keys(withSay!.say!).filter((k) => k !== "chunk"))).toEqual(["idx", "parts", "text"]);
  const chunk = withSay!.say!.chunk;
  expect(typeof chunk === "string" && chunk.length > 0 && (withSay!.say!.text as string).includes(chunk)).toBe(true);
  for (const e of replies.filter((e) => !e.say)) expect(sorted(Object.keys(e))).toEqual(["idx", "kind", "parts", "type"]);
});

test("talk end example has the keys the review screen reads", () => {
  expect(sorted(Object.keys(talkEnd))).toEqual(sorted(TALK_END_KEYS));
  expect(talkEnd.items.length).toBeGreaterThan(0);
  for (const i of talkEnd.items) {
    expect(sorted(Object.keys(i))).toEqual(sorted(TALK_ITEM_KEYS));
    // `chunk` (key-chunk spec 2) is on a fixed line only when it has one: a piece of its text
    const line = i.line as typeof i.line & { chunk?: string };
    expect(sorted(Object.keys(line).filter((k) => k !== "chunk"))).toEqual(sorted(LINE_KEYS));
    if (line.chunk !== undefined) expect(line.chunk.length > 0 && line.text.includes(line.chunk)).toBe(true);
    expect(sorted(Object.keys(i.line.fix))).toEqual(sorted(FIX_KEYS));
  }
});

test("talks example has the keys the app reads", () => {
  expect(talks.items.length).toBeGreaterThan(0);
  for (const i of talks.items) expect(sorted(Object.keys(i))).toEqual(sorted(TALK_ROW_KEYS));
});

test("a talk's name has the Mac's limit (spec talk-history 4)", () => {
  // past it 「저장」 is off; the Mac answers 422 to a longer name
  expect(talkName).toEqual({ max: NAME_MAX });
});

test("app update example has the keys the app reads (spec app-auto-update)", () => {
  expect(sorted(Object.keys(appLatest))).toEqual(sorted(LATEST_KEYS));
});
