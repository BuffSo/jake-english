import { createSubtitlePref, parseSubtitles, tapSub, withNewBubbles } from "./subtitles";
import type { TalkBubble } from "./talk";

const ryan = (idx: number): TalkBubble => ({ kind: "ryan", idx, text: "Hi there.", parts: [], heard: null, say: null });
const me = (idx: number): TalkBubble => ({
  kind: "me",
  idx,
  text: "I like coffee.",
  rec: { rp_id: "aaaaaaaaaaaa", idx, n: 1 },
  korean: false,
});
const help = (idx: number): TalkBubble => ({ kind: "help", idx, text: "Try it in English.", audio: null });

// a promise the test settles by hand
function later<T>() {
  let resolve: (v: T) => void = () => {};
  const promise = new Promise<T>((r) => (resolve = r));
  return { promise, resolve };
}

describe("parseSubtitles", () => {
  test.each([null, "", "{", '{"subtitles":"yes"}', "[true]", '{"subtitles":false}', "true"])(
    "reads %p as hidden",
    (text) => expect(parseSubtitles(text)).toBe(false),
  );

  test("reads a saved true as shown", () => {
    expect(parseSubtitles('{"subtitles":true}')).toBe(true);
  });
});

describe("createSubtitlePref", () => {
  test("is hidden before it is loaded", () => {
    const pref = createSubtitlePref({ read: async () => '{"subtitles":true}', write: () => {} });
    expect(pref.on()).toBe(false);
  });

  test("takes the saved choice once loaded", async () => {
    const pref = createSubtitlePref({ read: async () => '{"subtitles":true}', write: () => {} });
    await pref.load();
    expect(pref.on()).toBe(true);
  });

  test("stays hidden with no file", async () => {
    const pref = createSubtitlePref({ read: async () => null, write: () => {} });
    await pref.load();
    expect(pref.on()).toBe(false);
  });

  test("stays hidden when the file cannot be read", async () => {
    const pref = createSubtitlePref({
      read: async () => {
        throw new Error("disk");
      },
      write: () => {},
    });
    await expect(pref.load()).resolves.toBeUndefined();
    expect(pref.on()).toBe(false);
  });

  test("set changes the choice at once and writes it", async () => {
    const write = jest.fn();
    const pref = createSubtitlePref({ read: async () => null, write });
    const done = pref.set(true);
    expect(pref.on()).toBe(true);
    await done;
    expect(write).toHaveBeenCalledWith('{"subtitles":true}');
  });

  test("a tap before the file is read is not overwritten by the older file", async () => {
    const read = later<string | null>();
    const pref = createSubtitlePref({ read: () => read.promise, write: () => {} });
    const loading = pref.load();
    await pref.set(true);
    read.resolve('{"subtitles":false}');
    await loading;
    expect(pref.on()).toBe(true);
  });

  test("writes one after another in the order set was called", async () => {
    const first = later<void>();
    const written: string[] = [];
    const write = jest.fn((text: string) => {
      written.push(text);
      return written.length === 1 ? first.promise : undefined;
    });
    const pref = createSubtitlePref({ read: async () => null, write });
    const a = pref.set(true);
    const b = pref.set(false);
    await Promise.resolve();
    await Promise.resolve();
    expect(write).toHaveBeenCalledTimes(1);
    first.resolve();
    await Promise.all([a, b]);
    expect(written).toEqual(['{"subtitles":true}', '{"subtitles":false}']);
    expect(pref.on()).toBe(false);
  });

  test("a failed write keeps the choice and does not throw", async () => {
    const pref = createSubtitlePref({
      read: async () => null,
      write: () => {
        throw new Error("disk full");
      },
    });
    await expect(pref.set(true)).resolves.toBeUndefined();
    expect(pref.on()).toBe(true);
  });

  test("a write after a failed one still goes", async () => {
    const written: string[] = [];
    let calls = 0;
    const pref = createSubtitlePref({
      read: async () => null,
      write: async (text) => {
        calls += 1;
        if (calls === 1) throw new Error("disk full");
        written.push(text);
      },
    });
    await pref.set(true);
    await pref.set(false);
    expect(written).toEqual(['{"subtitles":false}']);
  });
});

describe("withNewBubbles", () => {
  test("gives only Ryan bubbles with no state the remembered choice", () => {
    expect(withNewBubbles({ 0: false }, [ryan(0), me(1), ryan(2)], true)).toEqual({ 0: false, 2: true });
  });

  test("leaves the yellow help bubble out", () => {
    expect(withNewBubbles({}, [help(3)], true)).toEqual({});
  });

  test("returns the same object when no bubble is new", () => {
    const open = { 0: true, 2: false };
    expect(withNewBubbles(open, [ryan(0), me(1), ryan(2)], true)).toBe(open);
  });

  test("a Ryan bubble with a say sentence and its key chunk takes the choice, the bubble itself untouched", () => {
    const say = { idx: 1, text: "I had a picnic.", parts: [], chunk: "had a picnic" };
    const withSay: TalkBubble = { kind: "ryan", idx: 0, text: "Hi there.", parts: [], heard: null, say };
    const bubbles = Object.freeze([Object.freeze(withSay)]);
    expect(withNewBubbles({}, bubbles, true)).toEqual({ 0: true });
    expect(withNewBubbles({}, bubbles, false)).toEqual({ 0: false });
    expect(bubbles[0]).toEqual({ kind: "ryan", idx: 0, text: "Hi there.", parts: [], heard: null, say: { ...say } });
  });

  test("a bubble keeps its state when the remembered choice changes", () => {
    const open = withNewBubbles({}, [ryan(0)], true);
    expect(withNewBubbles(open, [ryan(0), me(1), ryan(2)], false)).toEqual({ 0: true, 2: false });
  });
});

describe("tapSub", () => {
  test("opens one bubble and remembers shown", () => {
    const open = { 0: true, 2: false };
    expect(tapSub(open, 2)).toEqual({ open: { 0: true, 2: true }, remember: true });
    expect(open).toEqual({ 0: true, 2: false });
  });

  test("closes one bubble and remembers hidden, the others as they were", () => {
    expect(tapSub({ 0: true, 2: false }, 0)).toEqual({ open: { 0: false, 2: false }, remember: false });
  });

  test("a bubble with no state opens", () => {
    expect(tapSub({ 0: false }, 4)).toEqual({ open: { 0: false, 4: true }, remember: true });
  });
});
