import type { Home, Said } from "../api/types";

// What Ryan says on the first screen, in order; nothing after the question (spec home-tip-removal). He greets once,
// when the app starts; coming back he only asks again (2026-11-06 user: 「다시 첫 화면으로 오면 또 안녕하세요로 시작해.
// 이상하지?」). The app cannot tell why the learner came back, so the line assumes nothing about a finished roleplay.
export function homeLines(home: Pick<Home, "lines">, returning: boolean): Said[] {
  const { lines } = home;
  return returning ? [homeShown(home, true)] : [lines.greeting, homeShown(home, false)];
}

// The words under Ryan: the question alone, the greeting is only heard (spec home-ryan-video, user).
export function homeShown({ lines }: Pick<Home, "lines">, returning: boolean): Said {
  return (returning && lines.ask_again) || lines.ask_mode; // an older server has no ask_again
}

// The video in which Ryan says `homeLines`, or none: then the sounds play. A video needs the still picture under it:
// over the older picture, with another background, it would jump.
export function homeVideo({ images, videos }: Pick<Home, "images" | "videos">, returning: boolean): string | undefined {
  if (!images.still) return undefined;
  return returning ? videos?.again : videos?.opening;
}

// Ryan's picture for a screen reader: all he says, as the greeting is not among the words on the screen.
export function ryanLabel(home: Pick<Home, "lines">, returning: boolean): string {
  return `라이언: ${homeLines(home, returning)
    .map((l) => l.text)
    .join(" ")}`;
}
