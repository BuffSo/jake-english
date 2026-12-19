// How the 「말해 볼 문장」 box under Ryan's bubble looks (spec talk-say-it 3): on my turn its buttons are out; a past
// one shows the sentence only, with ★ when saved, until a tap opens it (as the roleplay's past lines). The reading
// notes open in the sentence's place (`notesView`, as the roleplay's 「내 대사」).
import type { ThreeLine } from "../api/types";
import { notesView, type NotesView } from "./notesView";

export type SayBoxLook = { buttons: boolean; notes: NotesView; starMark: boolean };

type State = { current: boolean; open: boolean; three: ThreeLine | "loading" | undefined; notesOpen: boolean; saved: boolean };

export function sayBoxLook({ current, open, three, notesOpen, saved }: State): SayBoxLook {
  const buttons = current || open;
  return {
    buttons,
    // notes not asked for yet (or failed and folded) keep the button: a tap asks; asked this moment, they are on the way
    notes: buttons ? notesView(three ?? "loading", notesOpen) : "closed",
    starMark: !buttons && saved,
  };
}
