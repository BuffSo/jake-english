// The free-talk screen's flow as a pure reducer (spec free-talk-design 2, 6). The screen does the sounds and requests
// and sends what happened as actions; this decides what the screen shows.
//
// Spec 2: Ryan asks the first question and the first turn is mine. The mic may cut Ryan off once his text is complete
// (phase `ryan`): `recordStart` carries how many of his sentences had started, kept on his bubble (`heard`) so the
// Mac is told what I did not hear, and a cancelled recording leaves it cut. `turn` grows with every recording and with
// 「대화 끝내기」, so a stream I left behind (a cut-off answer's late sounds, a late reply after 「뒤로」) is dropped by
// `isCurrent`. Spec 6: 「대화 끝내기」 works from my turn or while Ryan speaks (`canEnd`), takes the same cut, moves past
// the turn as the mic does (Ryan's later sentences must not play while the fixes are made), and shows the fixes.
// 「영어 차례가 없으면 첫 화면」: with no English turn there is nothing to review, so the screen decides by
// `englishTurns` and goes back instead of asking the Mac for fixes.
import type { Roleplay, Said, SayLine, ScriptLine, TalkEnd, TalkEvent, TryRef } from "../api/types";
import type { ErrorCode } from "../api/client";
import { MIC_FAILED, NO_SPEECH, messageFor } from "./state";

export type TalkPhase = "opening" | "ryan" | "ready" | "recording" | "waiting" | "replying" | "ending" | "fixes" | "error";

export type TalkBubble =
  | { kind: "ryan"; idx: number; text: string; parts: Said[]; heard: number | null; say: SayLine | null }
  | { kind: "help"; idx: number; text: string; audio: string | null }
  | { kind: "me"; idx: number; text: string; rec: TryRef | null; korean: boolean }; // no rec: a past talk's turn without one

export type TalkState = {
  phase: TalkPhase;
  roleplay: Roleplay | null;
  bubbles: TalkBubble[];
  turn: number; // grows with every recording and with the end; events carry the number of the turn they belong to
  heardIn: boolean; // my words came back in this turn
  pending: string; // Ryan's text so far, before his line is whole
  done: boolean; // everything Ryan has to say is in
  message: string | null;
  // the message says something failed (a request, Claude, the mic): drawn in red, as in the roleplay, though my turn
  // comes back at once. Ryan's no-speech words and the no-speech notice are not failures (`talkMessageIsError`).
  failure: boolean;
  micUsed: boolean; // for the first-turn hint 「🎤를 누르고 말하세요」
  end: TalkEnd | null;
  errorFrom: "opening" | "ending" | null;
};

export const talkInitial: TalkState = {
  phase: "opening",
  roleplay: null,
  bubbles: [],
  turn: 0,
  heardIn: false,
  pending: "",
  done: false,
  message: null,
  failure: false,
  micUsed: false,
  end: null,
  errorFrom: null,
};

export type TalkAction =
  | { type: "opened"; roleplay: Roleplay }
  | { type: "openFailed"; message: string }
  | { type: "retry" }
  | { type: "ryanDone" }
  | { type: "redo"; idx: number }
  | { type: "recordStart"; heard: number | null }
  | { type: "recordCancel" }
  | { type: "micFailed" }
  | { type: "noSpeech" }
  | { type: "recordStop" }
  | { type: "event"; turn: number; e: TalkEvent }
  | { type: "failed"; turn: number; message: string }
  | { type: "endStart"; heard: number | null }
  | { type: "ended"; end: TalkEnd }
  | { type: "endFailed"; message: string };

export const canSpeak = (s: TalkState) => s.phase === "ready" || s.phase === "ryan";
export const canEnd = canSpeak;
// the 🔊, interpretation and my recording of past bubbles: only on my turn, not over Ryan's sound
export const mayListenTalk = (s: TalkState) => s.phase === "ready";
// Ryan's current bubble while he is still on: no buttons on it yet and its bars move (spec free-talk-design 9). Only
// in `ryan`, when his reply is the last bubble. In `waiting` and `replying` the last Ryan bubble is his previous,
// finished line (what he writes now is the pending bubble), so its opened subtitle must not fold (Task 7 review).
export function ryanSpeaking(s: TalkState, idx: number): boolean {
  if (s.phase !== "ryan") return false;
  const last = s.bubbles[s.bubbles.length - 1];
  return last?.kind === "ryan" && last.idx === idx;
}
export const isCurrent = (s: TalkState, turn: number) => turn === s.turn;
// the message is drawn in red after a failure; Ryan's no-speech words and the no-speech notice are not one
export const talkMessageIsError = (s: TalkState) => s.phase === "error" || (s.message !== null && s.failure);
// the roleplay's soft errors (`state.ts` event): my turn again, said in plain words
const SOFT = new Set(["no_speech", "too_long"]);
export const englishTurns = (s: TalkState) => s.bubbles.filter((b) => b.kind === "me" && !b.korean).length;
// 「N번째」: my turns so far, plus the one being taken until my words come back
export const turnNo = (s: TalkState) =>
  s.bubbles.filter((b) => b.kind === "me").length + ((s.phase === "waiting" || s.phase === "replying") && s.heardIn ? 0 : 1);

// 「↻ 다시 말하기」 (spec talk-resay 1, 4): the `idx` of my last turn's bubble while it may be taken back, else null.
// From the moment my words are heard (waiting, replying, Ryan's reply, my turn again) until the next recording or the
// end. After that bubble there is nothing or only Ryan's one reply. Pressing 「소희 찬스」 on that reply (`asked` says
// whether it was) makes the button go away: the chance accepts the turn.
export function redoTarget(s: TalkState, asked: (idx: number) => boolean): number | null {
  if (s.phase === "waiting" || s.phase === "replying") {
    if (!s.heardIn) return null;
  } else if (s.phase !== "ryan" && s.phase !== "ready") return null;
  let at = -1;
  s.bubbles.forEach((b, i) => {
    if (b.kind === "me") at = i;
  });
  if (at < 0) return null;
  const after = s.bubbles.slice(at + 1);
  if (after.length > 1) return null;
  if (after.length === 1) {
    const r = after[0];
    if (r.kind !== "ryan" || asked(r.idx)) return null;
  }
  return s.bubbles[at].idx;
}

// sentences up to the last one whose sound has started; 0 when none has
export function heardCount(parts: Said[], started: ReadonlySet<string>): number {
  let n = 0;
  parts.forEach((p, i) => {
    if (started.has(p.audio)) n = i + 1;
  });
  return n;
}

// How much of Ryan's last line I did not hear. The Mac takes it only when his reply is the last line (spec 2).
export function cutOf(s: TalkState): number | null {
  const last = s.bubbles[s.bubbles.length - 1];
  return last && last.kind === "ryan" ? last.heard : null;
}

// the sentence Ryan gave on his last bubble, to say; null when there is none
export function sayOf(s: TalkState): SayLine | null {
  const last = s.bubbles[s.bubbles.length - 1];
  return last && last.kind === "ryan" ? last.say : null;
}

// 「🔊 다시 듣기」 on Ryan's bubble: his reply whole (a cut-off one too, spec 2), then the sentence he gave to say (spec
// talk-say-it 2). Played under the bubble's own tag, so the cut count (`heardCount`) never sees them.
export function replaySounds(b: { parts: Said[]; say: SayLine | null }): string[] {
  return [...b.parts, ...(b.say?.parts ?? [])].map((p) => p.audio);
}

// The words over 🎤 (spec 2, record-feedback 3): my first turn says to tap it first; a turn with Ryan's sentence to
// say asks to say it (spec talk-say-it 3). None while I cannot speak.
export function micHint(s: TalkState): string | null {
  if (!canSpeak(s)) return null;
  if (sayOf(s)) return "🎤를 누르고 말해 보세요";
  return s.micUsed ? null : "🎤를 누르고 말하세요";
}

export function lineSounds(line: Pick<ScriptLine, "parts" | "audio">): string[] {
  if (line.parts) return line.parts.map((p) => p.audio);
  return line.audio ? [line.audio] : [];
}

// the cut kept on Ryan's last bubble; a cut at or past the whole answer, or none, is no cut
function withCut(s: TalkState, heard: number | null): TalkBubble[] {
  const last = s.bubbles[s.bubbles.length - 1];
  if (s.phase !== "ryan" || !last || last.kind !== "ryan") return s.bubbles;
  const cut = heard !== null && heard < last.parts.length ? heard : null;
  return [...s.bubbles.slice(0, -1), { ...last, heard: cut }];
}

const joined = (parts: Said[]) => parts.map((p) => p.text).join(" ");

// A talk error says what happened in the app's Korean. Ryan's English `say` still plays (the screen queues its
// sound), but its text is not shown: the English words would be Ryan's subtitles.
export function talkErrorText(code: string): string {
  if (code === "no_speech") return "잘 안 들렸어요. 한 번 더 말해 줄래요?";
  if (code === "too_long") return "녹음이 너무 길어요. 한 문장씩 짧게 말해 볼까요?";
  return messageFor(code as ErrorCode);
}

export function talkReduce(s: TalkState, a: TalkAction): TalkState {
  switch (a.type) {
    case "opened": {
      const line = a.roleplay.lines[0];
      const bubble: TalkBubble = { kind: "ryan", idx: line.idx, text: line.text, parts: line.parts ?? [], heard: null, say: null };
      return { ...s, phase: "ryan", roleplay: a.roleplay, bubbles: [bubble], done: true, message: null, errorFrom: null };
    }
    case "openFailed":
      return { ...s, phase: "error", message: a.message, errorFrom: "opening" };
    case "endFailed":
      return { ...s, phase: "error", message: a.message, errorFrom: "ending" };
    case "retry":
      if (s.phase !== "error" || !s.errorFrom) return s;
      return { ...s, phase: s.errorFrom, message: null, errorFrom: null };
    case "ryanDone":
      return s.phase === "ryan" && s.done ? { ...s, phase: "ready" } : s;
    case "redo": {
      // spec talk-resay 2: the guard is the button's own (no Sohee chance is known here; the screen hides the button
      // once one is asked). My turn and what follows go, the cut on the Ryan line before stays, and a late event of
      // the dropped turn is dropped by the turn number as after 「🎤 말하기」.
      if (redoTarget(s, () => false) !== a.idx) return s;
      const at = s.bubbles.findIndex((b) => b.kind === "me" && b.idx === a.idx);
      return {
        ...s,
        phase: "recording",
        bubbles: s.bubbles.slice(0, at),
        turn: s.turn + 1,
        pending: "",
        heardIn: false,
        micUsed: true,
        message: null,
        failure: false,
      };
    }
    case "recordStart":
      if (!canSpeak(s)) return s;
      return { ...s, phase: "recording", bubbles: withCut(s, a.heard), turn: s.turn + 1, micUsed: true, message: null };
    case "recordCancel":
      return s.phase === "recording" ? { ...s, phase: "ready" } : s;
    case "micFailed":
      // no permission or the recorder failed: my turn again, saying why, as the roleplay does (todo 20261108_34 1).
      // Like 「취소」, a cut made by the tap stays for the next turn.
      return s.phase === "recording" ? { ...s, phase: "ready", message: MIC_FAILED, failure: true } : s;
    case "noSpeech":
      return s.phase === "recording" ? { ...s, phase: "ready", message: NO_SPEECH, failure: false } : s;
    case "recordStop":
      return s.phase === "recording" ? { ...s, phase: "waiting", heardIn: false, pending: "", done: false } : s;
    case "event": {
      if (!isCurrent(s, a.turn) || !s.roleplay) return s;
      if (s.phase !== "waiting" && s.phase !== "replying" && s.phase !== "ryan") return s;
      const e = a.e;
      switch (e.type) {
        case "heard": {
          const me: TalkBubble = {
            kind: "me",
            idx: e.idx,
            text: e.text,
            rec: { rp_id: s.roleplay.id, idx: e.idx, n: e.n },
            korean: e.korean,
          };
          return { ...s, bubbles: [...s.bubbles, me], heardIn: true };
        }
        case "text":
          return { ...s, phase: s.phase === "waiting" ? "replying" : s.phase, pending: s.pending + e.delta };
        case "reply": {
          const bubble: TalkBubble =
            e.kind === "help"
              ? { kind: "help", idx: e.idx, text: joined(e.parts), audio: e.parts[0]?.audio ?? null }
              : {
                  kind: "ryan",
                  idx: e.idx,
                  // `pending` also holds the say sentence, so with one the text is Ryan's lead only
                  text: e.say ? joined(e.parts) : s.pending.trim() || joined(e.parts),
                  parts: e.parts,
                  heard: null,
                  say: e.say ?? null,
                };
          return { ...s, phase: "ryan", bubbles: [...s.bubbles, bubble], pending: "" };
        }
        case "done":
          return { ...s, done: true };
        case "error":
          return {
            ...s,
            phase: "ready",
            pending: "",
            message: talkErrorText(e.code),
            failure: !SOFT.has(e.code),
          };
        default:
          return s; // `audio` only tells the screen to preload
      }
    }
    case "failed":
      if (!isCurrent(s, a.turn)) return s;
      if (s.phase !== "waiting" && s.phase !== "replying" && s.phase !== "ryan") return s;
      return { ...s, phase: "ready", pending: "", message: a.message, failure: true };
    case "endStart":
      if (!canEnd(s)) return s;
      // past the turn on screen, as `recordStart` is: the reply's later sounds still on their way are not played
      return { ...s, phase: "ending", bubbles: withCut(s, a.heard), turn: s.turn + 1, message: null };
    case "ended":
      return s.phase === "ending" ? { ...s, phase: "fixes", end: a.end } : s;
  }
}

// 「모아 둔 문장」의 앞 대사 (spec free-talk-design 8). A fix line plays Ryan's line before the turn it fixes
// (`fix.of`, like the server's `fixes.line_before`), any other line the one right before it. Ryan's `help` lines (his
// fixed English after a Korean turn) are not part of the talk, so they are walked past: the fix goes back to Ryan's
// reply. A dropped line (spec talk-resay 3) is walked past too.
// A kept record holds only the starred sentences of a deleted talk, so the line above is another starred one, not what
// came before: it shows none (spec talk-history, 「보관 기록」).
export function savedBefore(rp: Roleplay, line: ScriptLine): ScriptLine | undefined {
  if (rp.kept) return undefined;
  let at = (line.fix ? line.fix.of : line.idx) - 1;
  const skip = (l: ScriptLine) => l.dropped === true || (line.fix ? !(l.speaker === "ryan" && l.kind !== "help") : l.kind === "help");
  while (at >= 0 && rp.lines[at] && skip(rp.lines[at])) at -= 1;
  return at >= 0 ? rp.lines[at] : undefined;
}

// 「이 상황 다시 하기」 is for scripted roleplays; a free talk has no situation to play again. A record from before
// free talk has no `kind` and is a roleplay.
export const replaysSituation = (rp: Roleplay): boolean => rp.kind !== "talk";
