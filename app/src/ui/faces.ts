// Which face the situation screen's big circle shows, where the face sits in each tall picture, and which pictures
// to load before they are needed.
import type { Home } from "../api/types";
import type { SituationStep } from "../flow/situation";

export type Face = "listening" | "jake";

// Jake's own face while his suggestion waits for 「이걸로 할게요」 or 「다른 걸로요」 (2026-11-06 user, after the phone
// test); 「Do you want Jake to suggest one?」 is Ryan asking, so it stays Ryan's listening face. `jake`: Jake's picture is there (an
// older server has none, and one that fails to load leaves Ryan). A wait keeps the face it started with, `before`:
// the thinking face takes over only once the wait has gone on a while, and a short wait changes nothing.
export function circleFace(step: SituationStep, before: Face, jake: boolean): Face {
  if (step === "working") return before;
  return step === "confirm" && jake ? "jake" : "listening";
}

// The square around the face in each picture (572×1024 PNG in the private assets folder), in its pixels. The circle
// shows only this square.
export const FACE_BOX: Record<Face, { x: number; y: number; size: number }> = {
  listening: { x: 100, y: 60, size: 440 },
  jake: { x: 66, y: 175, size: 440 },
};

// The pictures shown after the home screen: Ryan's listening face, Jake's face, the thinking faces and Sohee's. Loaded
// as soon as /home is back, so that none first shows as an empty circle (2026-11-06, after the phone test). The home
// screen draws its own picture already (the still, or an older server's front one). An older server's missing ones are
// skipped.
export function laterPictures(images: Home["images"]): string[] {
  const t = images.thinking;
  return [images.listening, ...(images.jake ? [images.jake] : []), ...(t?.jake ?? []), ...(t?.ryan ?? []), ...(t?.sohee ?? []), ...(images.sohee ? [images.sohee.face, images.sohee.whisper] : [])];
}
