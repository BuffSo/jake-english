import { CLIP_MAX_MS, CLIP_WAIT_MS, createRyanClip, type ClipPhase } from "./ryanClip";

beforeEach(() => jest.useFakeTimers());
afterEach(() => jest.useRealTimers());

// `did`: what reached the player and the sound queue, in order. `phase`: what the screen draws.
function setUp() {
  const did: string[] = [];
  const phases: ClipPhase[] = [];
  const clip = createRyanClip({
    play: () => did.push("play"),
    stop: () => did.push("stop"),
    fallback: () => did.push("fallback"),
    onPhase: (p) => phases.push(p),
  });
  return { clip, did, phases, phase: () => phases[phases.length - 1] };
}

test("the video plays at once but is shown only when its first frame is drawn", () => {
  const { clip, did, phase } = setUp();
  clip.start();
  expect(did).toEqual(["play"]);
  expect(phase()).toBe("waiting");
  clip.firstFrame();
  expect(phase()).toBe("talking");
  jest.advanceTimersByTime(CLIP_WAIT_MS);
  expect(did).toEqual(["play"]); // talking: no sound on top of the video
});

test("after three seconds with nothing drawn the sounds take over, once the video is stopped", () => {
  const { clip, did, phase } = setUp();
  clip.start();
  jest.advanceTimersByTime(2999);
  expect(did).toEqual(["play"]);
  jest.advanceTimersByTime(1);
  expect(did).toEqual(["play", "stop", "fallback"]);
  expect(phase()).toBe("still");
});

test("a late first frame does not bring the video back over the sounds", () => {
  const { clip, did, phase } = setUp();
  clip.start();
  jest.advanceTimersByTime(CLIP_WAIT_MS);
  clip.firstFrame();
  expect(phase()).toBe("still");
  expect(did).toEqual(["play", "stop", "fallback"]);
});

test("a broken video gives way to the sounds once", () => {
  const { clip, did, phase } = setUp();
  clip.start();
  clip.failed();
  clip.failed();
  jest.advanceTimersByTime(CLIP_MAX_MS);
  expect(did).toEqual(["play", "stop", "fallback"]);
  expect(phase()).toBe("still");
});

test("a video that breaks while Ryan talks stops, and he does not start over", () => {
  const { clip, did, phase } = setUp();
  clip.start();
  clip.firstFrame();
  clip.failed();
  expect(did).toEqual(["play", "stop"]);
  expect(phase()).toBe("still");
});

test("a video that never ends stops 15 seconds after it was started", () => {
  const { clip, did, phase } = setUp();
  clip.start();
  jest.advanceTimersByTime(2000);
  clip.firstFrame();
  jest.advanceTimersByTime(12_999);
  expect(phase()).toBe("talking");
  jest.advanceTimersByTime(1);
  expect(did).toEqual(["play", "stop"]);
  expect(phase()).toBe("still");
});

test("at the end the still picture is back, and nothing more is said", () => {
  const { clip, did, phase } = setUp();
  clip.start();
  clip.firstFrame();
  clip.ended();
  jest.advanceTimersByTime(CLIP_MAX_MS);
  expect(phase()).toBe("still");
  expect(did).not.toContain("fallback");
});

test("an end without a first frame was heard, so the sounds do not say it again", () => {
  const { clip, did, phase } = setUp();
  clip.start();
  clip.ended();
  jest.advanceTimersByTime(CLIP_MAX_MS);
  expect(phase()).toBe("still");
  expect(did).not.toContain("fallback");
});

test.each([
  ["waiting", false],
  ["talking", true],
])("leave while %s stops Ryan at once, and nothing brings him back", (_, drawn) => {
  const { clip, did, phase, phases } = setUp();
  clip.start();
  if (drawn) clip.firstFrame();
  clip.leave();
  expect(did).toEqual(["play", "stop"]);
  expect(phase()).toBe("still");
  const seen = phases.length;
  clip.firstFrame();
  clip.failed();
  clip.ended();
  clip.leave();
  jest.advanceTimersByTime(CLIP_MAX_MS);
  expect(did).toEqual(["play", "stop"]);
  expect(phases).toHaveLength(seen);
});

test("dispose only drops the timers: the player is already gone", () => {
  const { clip, did } = setUp();
  clip.start();
  clip.dispose();
  jest.advanceTimersByTime(CLIP_MAX_MS);
  expect(did).toEqual(["play"]);
});
