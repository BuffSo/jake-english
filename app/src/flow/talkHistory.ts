// Past free talks (spec docs/superpowers/specs/2026-12-22-talk-history-design.md): a list row's text, the delete
// question, and a kept record turned back into the talk screen's bubbles.
import { ApiError } from "../api/client";
import type { Roleplay, SavedItem, ScriptLine, TalkRow, TryRef } from "../api/types";
import { dayKo } from "./review";
import { messageFor } from "./state";
import type { TalkBubble } from "./talk";

export const NAME_MAX = 30; // the Mac's `NAME_MAX` (spec 4); contract/talk-name.json keeps the two in step

// Spec 5: the talk as it was on screen. Lines said again are gone, as are the corrected sentences (`historyFixes`)
// and an old record's fixed `help` line; the sentence Ryan gave to say goes under the reply right before it.
export function historyBubbles(rp: Roleplay): TalkBubble[] {
  const lines = rp.lines.filter((l) => !l.dropped);
  return lines.flatMap((line, i): TalkBubble[] => {
    const { idx, text } = line;
    if (line.kind === "reply") {
      const next = lines[i + 1];
      const say = next?.kind === "say" ? { idx: next.idx, text: next.text, parts: next.parts ?? [], chunk: next.chunk } : null;
      return [{ kind: "ryan", idx, text, parts: line.parts ?? [], heard: line.heard_upto ?? null, say }];
    }
    if (line.kind === "turn" || line.kind === "ask") {
      return [{ kind: "me", idx, text, rec: turnRec(rp, idx), korean: line.kind === "ask" }];
    }
    return [];
  });
}

// what I said on that turn: the last try made inside the talk, not a later practice of the line; null when none
function turnRec(rp: Roleplay, idx: number): TryRef | null {
  const last = [...(rp.attempts[String(idx)] ?? [])].reverse().find((a) => a.mode === "turn");
  return last ? { rp_id: rp.id, idx, n: last.n } : null;
}

// 「라이언이 고쳐 준 문장」, in the order of the talk (spec 5)
export function historyFixes(rp: Roleplay): ScriptLine[] {
  return rp.lines.filter((l) => l.kind === "fix" && !l.dropped).sort((a, b) => a.idx - b.idx);
}

// Spec 9: following along goes in the order of the talk: Ryan's lines, the sentence he gave to say right after its
// line, then the corrected sentences; my own bubbles are not practised. Made from the bubbles, so what the screen does
// not show is not practised either.
export function practiceOrder(bubbles: TalkBubble[], fixes: ScriptLine[]): number[] {
  const said = bubbles.flatMap((b) => (b.kind === "ryan" ? [b.idx, ...(b.say ? [b.say.idx] : [])] : []));
  return [...said, ...fixes.map((l) => l.idx)];
}

// from the line tapped to the end (spec 9); [] for a line that is not practised
export function orderFrom(order: number[], idx: number): number[] {
  const at = order.indexOf(idx);
  return at < 0 ? [] : order.slice(at);
}

// The row asked for when the talk is opened, else the list's: the list's came before a practice added recordings or a
// ☆ was made, and the delete question counts both (spec talk-history 6, 9).
export function freshRow(row: TalkRow, got: TalkRow | null): TalkRow {
  return got ?? row;
}

// The record to practise, under the name the opened talk shows: it was fetched before any ✎, and the practice screen
// reads the name from it (spec talk-history 4, 9).
export function withName(rp: Roleplay, name: string | null): Roleplay {
  return name ? { ...rp, name } : rp;
}

// what I first said stands in for a talk that has no name yet (spec 2)
export function rowTitle(row: TalkRow): string {
  return row.title ?? `“${row.first}”`;
}

// 「12월 22일 오후 12:59 · 10번 말함」 (spec 2); `created` is the Mac's local time, read as written
export function rowWhen(row: Pick<TalkRow, "created" | "turns">): string {
  const [h, m] = row.created.slice(11, 16).split(":");
  const hour = Number(h);
  return `${dayKo(row.created)} ${hour < 12 ? "오전" : "오후"} ${hour % 12 || 12}:${m} · ${row.turns}번 말함`;
}

// The name to send, or null when 「저장」 is off (spec 4). Counted by character, as the Mac counts.
export function nameToSave(text: string): string | null {
  const name = text.trim();
  const size = [...name].length;
  return size >= 1 && size <= NAME_MAX ? name : null;
}

// How many saved sentences point at the talk now, for 「모아 둔 문장 M개는 남아요」: the phone's saved list as it is when
// the question opens, so a ☆ made on the opened talk counts too (the list's `saved` came before it). The phone's list
// leaves out entries whose sentence is gone, as the Mac's count does. No list on the phone yet: the list's value.
export function savedOnTalk(row: Pick<TalkRow, "id" | "saved">, items: SavedItem[] | null): number {
  return items ? items.filter((i) => i.rp_id === row.id).length : row.saved;
}

// the words of 「이 대화를 지울까요?」 (spec 6)
export function deleteNotice(row: Pick<TalkRow, "recordings" | "saved">): string {
  const gone = `맥에 남은 이 대화와 내 녹음 ${row.recordings}개가 지워져요. 되돌릴 수 없어요.`;
  return row.saved > 0 ? `${gone}\n이 대화에서 모아 둔 문장 ${row.saved}개는 남아요.` : gone;
}

// Why a delete did not happen (spec talk-history 6): "gone" when the Mac has no such talk any more (deleted already,
// so back to the list); its 409 while the talk still runs or is practised says to try again shortly; else the usual words.
export function deleteFailure(e: unknown): "gone" | string {
  if (!(e instanceof ApiError)) return messageFor("unknown");
  if (e.status === 404 || e.code === "not_found") return "gone";
  if (e.status === 409) return "맥이 아직 이 대화를 정리하고 있어요. 잠시 뒤에 다시 지워 주세요.";
  return messageFor(e.code, e.say);
}
