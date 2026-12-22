// Ryan's talking video on the first screen, from asking for it to the still picture again (spec home-ryan-video).
// waiting: the video loads under the still picture. talking: its frames are drawn over it. still: over, and whatever
// the player reports after that is late and ignored. `ui/RyanClip` ties this to the player.
export type ClipPhase = "waiting" | "talking" | "still";

export const CLIP_WAIT_MS = 3000; // no first frame by then: Ryan says it in his sounds instead
export const CLIP_MAX_MS = 15_000; // from the start; the videos are under 7 seconds, so this one is stuck

type Deps = {
  play: () => void;
  stop: () => void; // the video and its sound
  fallback: () => void; // the same words as sounds; only ever after `stop`, so Ryan is not heard twice at once
  onPhase: (p: ClipPhase) => void;
};

export function createRyanClip({ play, stop, fallback, onPhase }: Deps) {
  let phase: ClipPhase = "waiting";
  let waitTimer: ReturnType<typeof setTimeout> | undefined;
  let maxTimer: ReturnType<typeof setTimeout> | undefined;

  const to = (p: ClipPhase) => {
    phase = p;
    onPhase(p);
  };
  const dropTimers = () => {
    clearTimeout(waitTimer);
    clearTimeout(maxTimer);
  };
  const finish = () => {
    dropTimers();
    stop();
    to("still");
  };
  const failed = () => {
    if (phase === "still") return;
    const unheard = phase === "waiting"; // while talking he is not made to start over
    finish();
    if (unheard) fallback();
  };

  return {
    start() {
      to("waiting");
      waitTimer = setTimeout(failed, CLIP_WAIT_MS);
      maxTimer = setTimeout(failed, CLIP_MAX_MS);
      play();
    },
    firstFrame() {
      if (phase !== "waiting") return;
      clearTimeout(waitTimer);
      to("talking");
    },
    // also without a first frame: the sound was heard, so no fallback
    ended() {
      if (phase !== "still") finish();
    },
    failed,
    // a card was pressed or the app went to the back: Ryan is silent at once and stays so
    leave() {
      if (phase !== "still") finish();
    },
    // the screen is gone, and the player is let go with it: only the timers are ours to stop
    dispose() {
      dropTimers();
      phase = "still";
    },
  };
}
