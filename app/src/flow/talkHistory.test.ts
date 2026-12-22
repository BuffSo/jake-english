import { ApiError } from "../api/client";
import type { Roleplay, SavedItem, ScriptLine, TalkRow } from "../api/types";
import talk from "../../../contract/talk.json";
import { OFFLINE } from "./state";
import { deleteFailure, deleteNotice, freshRow, historyBubbles, historyFixes, nameToSave, orderFrom, practiceOrder, rowTitle, rowWhen, savedOnTalk, withName } from "./talkHistory";

const rp = talk as unknown as Roleplay;
const line = (idx: number, over: Partial<ScriptLine>): ScriptLine => ({
  ...rp.lines[0],
  idx,
  parts: null,
  ...over,
});
const withLines = (lines: ScriptLine[]): Roleplay => ({ ...rp, lines, attempts: {} });

test("bubbles from a talk record", () => {
  const b = historyBubbles(rp);
  expect(b.map((x) => x.kind)).toEqual(["ryan", "me", "me", "ryan", "me", "ryan"]); // help and fix are left out
  expect(b[1]).toMatchObject({ kind: "me", idx: 1, korean: true, rec: { rp_id: rp.id, idx: 1, n: 1 } });
  expect(b[2]).toMatchObject({ kind: "me", korean: false, text: rp.lines[3].text });
  expect(b[3]).toEqual({ kind: "ryan", idx: 4, text: rp.lines[4].text, parts: rp.lines[4].parts, heard: 1, say: null });
});

test("a dropped turn and Ryan's reply after it are left out; a say line goes under its reply", () => {
  const parts = [{ text: "I like it.", audio: "a".repeat(64) }];
  const b = historyBubbles(
    withLines([
      line(0, { kind: "reply" }),
      line(1, { speaker: "user", kind: "turn", dropped: true }),
      line(2, { kind: "reply", dropped: true }),
      line(3, { speaker: "user", kind: "say", dropped: true }),
      line(4, { speaker: "user", kind: "turn", text: "I like the park." }),
      line(5, { kind: "reply", text: "Say this." }),
      line(6, { speaker: "user", kind: "say", text: "I like it.", parts, chunk: "like it" }),
    ]),
  );
  expect(b.map((x) => x.idx)).toEqual([0, 4, 5]);
  expect(b[0]).toMatchObject({ kind: "ryan", parts: [], heard: null, say: null });
  expect(b[2]).toMatchObject({ kind: "ryan", say: { idx: 6, text: "I like it.", parts, chunk: "like it" } });
});

test("a turn's recording is its last try inside the talk, and none without one", () => {
  const tried = rp.attempts["3"][0];
  const b = historyBubbles({
    ...rp,
    attempts: { "3": [tried, { ...tried, n: 2 }, { ...tried, n: 3, mode: "shadow" }], "5": [{ ...tried, mode: "practice" }] },
  });
  const mine = b.filter((x) => x.kind === "me").map((x) => (x.kind === "me" ? x.rec : undefined));
  expect(mine).toEqual([null, { rp_id: rp.id, idx: 3, n: 2 }, null]);
});

test("the corrected sentences, in line order, without dropped ones", () => {
  expect(historyFixes(rp).map((l) => l.idx)).toEqual([7]);
  const fixes = historyFixes(
    withLines([line(2, { kind: "fix" }), line(0, { kind: "reply" }), line(1, { kind: "fix" }), line(3, { kind: "fix", dropped: true })]),
  );
  expect(fixes.map((l) => l.idx)).toEqual([1, 2]);
});

// spec talk-history 9
test("practiceOrder goes Ryan, his sentence to say, then the fixes", () => {
  const opened = withLines([
    line(0, { kind: "reply" }),
    line(1, { speaker: "user", kind: "turn" }),
    line(2, { kind: "reply" }),
    line(3, { speaker: "user", kind: "say" }),
    line(4, { speaker: "user", kind: "turn" }),
    line(5, { speaker: "user", kind: "fix" }),
    line(6, { speaker: "user", kind: "fix" }),
  ]);
  expect(practiceOrder(historyBubbles(opened), historyFixes(opened))).toEqual([0, 2, 3, 5, 6]);
});

test("practiceOrder leaves out what the talk does not show", () => {
  const opened = withLines([
    line(0, { kind: "reply" }),
    line(1, { speaker: "user", kind: "turn", dropped: true }),
    line(2, { kind: "reply", dropped: true }),
    line(3, { speaker: "user", kind: "say", dropped: true }), // the Mac drops it with its reply
    line(4, { speaker: "user", kind: "ask" }),
    line(5, { kind: "help" }), // an old record's fixed line
    line(6, { kind: "reply" }),
    line(7, { speaker: "user", kind: "fix", dropped: true }),
  ]);
  expect(practiceOrder(historyBubbles(opened), historyFixes(opened))).toEqual([0, 6]);
});

test("orderFrom starts at the line tapped", () => {
  expect(orderFrom([0, 2, 3, 5], 3)).toEqual([3, 5]);
  expect(orderFrom([0, 2], 9)).toEqual([]);
});

const row: TalkRow = {
  id: "a1b2c3d4e5f6",
  title: "연습",
  first: "I went hiking.",
  created: "2026-12-22T12:59:00",
  turns: 10,
  recordings: 8,
  saved: 2,
};

test("row text", () => {
  expect(rowWhen({ created: "2026-12-22T12:59:00", turns: 10 })).toBe("12월 22일 오후 12:59 · 10번 말함");
  expect(rowWhen({ created: "2026-12-22T00:05:00", turns: 1 })).toBe("12월 22일 오전 12:05 · 1번 말함");
  expect(rowWhen({ created: "2026-11-05T09:00:00", turns: 3 })).toBe("11월 5일 오전 9:00 · 3번 말함");
  expect(rowWhen({ created: "2026-11-05T23:30:00", turns: 3 })).toBe("11월 5일 오후 11:30 · 3번 말함");
  expect(rowTitle(row)).toBe("연습");
  expect(rowTitle({ ...row, title: null })).toBe("“I went hiking.”");
});

test("names to save", () => {
  expect(nameToSave("  연습  ")).toBe("연습");
  expect(nameToSave(" ")).toBeNull();
  expect(nameToSave("가".repeat(30))).toBe("가".repeat(30));
  expect(nameToSave("가".repeat(31))).toBeNull();
  expect(nameToSave("🙂".repeat(30))).toBe("🙂".repeat(30)); // counted as the Mac counts, by character
});

test("the saved count of the delete notice is what the phone has now", () => {
  const item = (rp_id: string, idx: number): SavedItem => ({
    key: `${rp_id}:${idx}`, rp_id, idx, speaker: "user", text: "Hi.", title_ko: "자유 대화", at: "2026-12-22T10:00:00",
  });
  const row = { id: "00000000000a", saved: 0 };
  // a ☆ made on the opened talk counts, though the list said 0; another record's does not
  expect(savedOnTalk(row, [item("00000000000a", 3), item("00000000000b", 1)])).toBe(1);
  expect(savedOnTalk({ ...row, saved: 2 }, [])).toBe(0); // both taken out since the list came
  expect(savedOnTalk({ ...row, saved: 2 }, null)).toBe(2); // no saved list on the phone yet: the list's value
});

// the counts of the delete question move while the talk is practised, so the row is asked for again (spec talk-history 6, 9)
test("freshRow takes the Mac's row of now, else the list's", () => {
  expect(freshRow(row, { ...row, title: "새 이름", recordings: 11, saved: 3 })).toEqual({ ...row, title: "새 이름", recordings: 11, saved: 3 });
  expect(freshRow(row, null)).toBe(row);
});

// the practice screen shows the record's name, which a ✎ on the opened talk does not change (spec talk-history 4, 9)
test("withName puts the name on screen into the record that is practised", () => {
  expect(withName({ ...rp, name: "옛 이름" }, "새 이름").name).toBe("새 이름");
  expect(withName(rp, null)).toBe(rp);
});

test("delete notice", () => {
  expect(deleteNotice({ recordings: 3, saved: 0 })).toBe("맥에 남은 이 대화와 내 녹음 3개가 지워져요. 되돌릴 수 없어요.");
  expect(deleteNotice({ recordings: 3, saved: 2 })).toBe(
    "맥에 남은 이 대화와 내 녹음 3개가 지워져요. 되돌릴 수 없어요.\n이 대화에서 모아 둔 문장 2개는 남아요.",
  );
});

test("deleteFailure", () => {
  expect(deleteFailure(new ApiError("not_found", undefined, 404))).toBe("gone");
  expect(deleteFailure(new ApiError("unknown", undefined, 409))).toBe("맥이 아직 이 대화를 정리하고 있어요. 잠시 뒤에 다시 지워 주세요.");
  expect(deleteFailure(new ApiError("offline"))).toBe(OFFLINE);
});
