import type { Home } from "../api/types";
import { homeLines, homeShown, homeVideo, ryanLabel } from "./homeLines";

const said = (text: string) => ({ text, audio: text.padEnd(64, "0") });
const lines: Home["lines"] = {
  greeting: said("greeting"),
  ask_mode: said("ask_mode"),
  ask_again: said("ask_again"),
  ask_recommend: said("ask_recommend"),
  ask_topic: said("ask_topic"),
  ask_how: said("ask_how"),
  ask_pick: said("ask_pick"),
  ask_describe: said("ask_describe"),
};

test("when the app has just started Ryan greets, then asks which way to talk", () => {
  expect(homeLines({ lines }, false).map((l) => l.text)).toEqual(["greeting", "ask_mode"]);
});

test("coming back to the first screen Ryan only asks again, with no greeting", () => {
  expect(homeLines({ lines }, true).map((l) => l.text)).toEqual(["ask_again"]);
});

test("an older server without the ask-again line still skips the greeting", () => {
  const { ask_again, ...old } = lines;
  expect(homeLines({ lines: old }, true).map((l) => l.text)).toEqual(["ask_mode"]);
});

// the words under Ryan are the question alone; the greeting is only heard (spec home-ryan-video, user)
test("only the question is shown, at a start and coming back", () => {
  expect(homeShown({ lines }, false).text).toBe("ask_mode");
  expect(homeShown({ lines }, true).text).toBe("ask_again");
});

test("an older server's question is shown coming back too", () => {
  const { ask_again, ...old } = lines;
  expect(homeShown({ lines: old }, true).text).toBe("ask_mode");
});

test("a screen reader is told the greeting that is no longer shown", () => {
  expect(ryanLabel({ lines }, false)).toBe("라이언: greeting ask_mode");
  expect(ryanLabel({ lines }, true)).toBe("라이언: ask_again");
});

describe("which video Ryan talks in", () => {
  const images = { still: "/assets/ryan-still.png?v=1" } as Home["images"];
  const videos = { opening: "/videos/open-1.mp4?v=1", again: "/videos/again.mp4?v=1" };

  test("the opening's at a start, the question's coming back", () => {
    expect(homeVideo({ images, videos }, false)).toBe(videos.opening);
    expect(homeVideo({ images, videos }, true)).toBe(videos.again);
  });

  test("none without the still: a video over the older picture would jump", () => {
    const { still, ...older } = images;
    expect(homeVideo({ images: older, videos }, false)).toBeUndefined();
    expect(homeVideo({ images: older, videos }, true)).toBeUndefined();
  });

  test("none when the server has no videos, or not this one", () => {
    expect(homeVideo({ images }, false)).toBeUndefined();
    expect(homeVideo({ images, videos: {} }, true)).toBeUndefined();
    expect(homeVideo({ images, videos: { again: videos.again } }, false)).toBeUndefined();
    expect(homeVideo({ images, videos: { opening: videos.opening } }, true)).toBeUndefined();
  });
});
