// The free talk's bubbles (spec free-talk-design 2, talk-history 5): Ryan's line, the 「말해 볼 문장」 box under it and
// my turn, with their buttons and what a tap opens. Drawn by the live talk (`TalkScreen`) and by a past talk opened
// again from the list, so both look the same; each says when a 🔊 may play (`mayListen`) and when Sohee's Korean may
// play by itself (`mayAutoKo`).
//
// Subtitles (spec talk-subtitle-remember): a new Ryan bubble opens or hides its words as 「자막 보기」 / 「자막 접기」 was
// last chosen, hidden until one is made (`ui/subtitlePref.ts`, a file on the phone). The state goes in before the
// bubble is drawn (`withNewBubbles`); a tap flips that bubble and remembers it, the others stay (`tapSub`). While Ryan
// speaks the words stay hidden either way, so I listen first (free-talk-design 9).
//
// The bubbles are the roleplay's, copies of `RoleplayScreen`'s parts: its bubble styles and the bubble handlers
// `playFromBubble`, `toggleThree` (here `toggleNotes`), `toggleKo`, `toggleBubble`, `ryanBubble` and `myBubble`. They
// move into one place with the recording wiring (docs/todo 20261108_44_todo_roleplay_use_usemic.md).
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";

import { api } from "../api";
import type { Roleplay, SayLine, ThreeLine, TryRef } from "../api/types";
import type { SoundQueue } from "../audio/player";
import { tapPlay } from "../audio/tapPlay";
import { usePlayingTag } from "../audio/usePlayingTag";
import { createGates } from "../flow/gate";
import { koOpensOnTap, koView } from "../flow/interpret";
import { tapRow } from "../flow/review";
import { tapSub, withNewBubbles } from "../flow/subtitles";
import { replaySounds, type TalkBubble } from "../flow/talk";
import { InRowButton } from "../ui/InRowButton";
import { KoButton, KoLine } from "../ui/Interpret";
import { keepWords } from "../ui/keepWords";
import { Named } from "../ui/Named";
import { SayBox } from "../ui/SayBox";
import { SpeakingBars } from "../ui/SpeakingBars";
import { subtitlePref } from "../ui/subtitlePref";
import { ThreeLineView } from "../ui/ThreeLine";
import { koTag, useInterpret } from "../ui/useInterpret";
import { useSaved } from "../ui/useSaved";
import { colors } from "../ui/theme";
import { styles as common } from "./common";

type Of<K extends TalkBubble["kind"]> = Extract<TalkBubble, { kind: K }>;

// a 🔊 asked for from a bubble (spec play-button-feedback 2): Ryan's line again, his fixed `help` line, my recording
export const bubbleTag = (idx: number) => `bubble:${idx}`;
const recTag = (r: TryRef) => `rec:${r.rp_id}:${r.idx}:${r.n}`;
// the 🔊 of the 「말해 볼 문장」 box (spec talk-say-it 3), by the say line's idx
const sayTag = (idx: number) => `say:${idx}`;

type Options = {
  rp: Roleplay | null;
  sounds: SoundQueue;
  bubbles: TalkBubble[];
  // a 🔊 on a bubble may play now; also dims the buttons while false
  mayListen: () => boolean;
  // Sohee's Korean may play now: by herself (`auto`) or on a tap (`useInterpret`)
  mayAutoKo: (auto: boolean) => boolean;
  // false once the screen is left: what arrives late is dropped
  mounted: { current: boolean };
  // follow along from a line (spec talk-history 9): only the opened past talk passes it, the live talk has no 🎤
  practise?: (idx: number) => void;
};

export function useTalkBubbles({ rp, sounds, bubbles, mayListen, mayAutoKo, mounted, practise }: Options) {
  const playingTag = usePlayingTag(sounds);
  const listenOk = mayListen();
  // past bubbles show only what was said; one opens its buttons on a tap, by line (spec 2, review-practice 8)
  const [openRow, setOpenRow] = useState<string | null>(null);
  const [threes, setThrees] = useState<Record<number, ThreeLine | "loading">>({});
  // which Ryan bubbles show their English words: a new bubble as last chosen (hidden at first), then per bubble. The
  // ref is set with the state, so the second tap of a double tap reads the first one's result (as `koOpenNow`).
  const [subOpen, setSubOpen] = useState<Record<number, boolean>>({});
  const subOpenNow = useRef(subOpen);
  function setSub(next: Record<number, boolean>) {
    subOpenNow.current = next;
    setSubOpen(next);
  }
  // a Ryan bubble takes the remembered choice before it is drawn, so it never shows the other state first
  useLayoutEffect(() => {
    const next = withNewBubbles(subOpenNow.current, bubbles, subtitlePref.on());
    if (next !== subOpenNow.current) setSub(next);
  }, [bubbles]);
  const [notesOpen, setNotesOpen] = useState<Record<number, boolean>>({});
  // one request for a line's three lines at a time: the second tap of a double tap reads the state from before the
  // first one's redraw (as Sohee's full sentence, `hintNotesGates`)
  const notesGates = useRef(createGates<number>()).current;
  const saved = useSaved();
  // which Ryan lines show Sohee's line; the ref is set at the tap, before the render, since a sound already made plays
  // at once (as on the roleplay screen)
  const [koOpen, setKoOpen] = useState<Record<number, boolean>>({});
  const koOpenNow = useRef(koOpen);
  const interp = useInterpret(rp?.id ?? "", sounds, mayAutoKo);

  // A 🔊 on a bubble: stops what plays and plays it, or stops it while it plays (spec play-button-feedback 3); only
  // when `mayListen` says so, so in the live talk never over Ryan or into a recording (`mayListenTalk`)
  function playFromBubble(srcs: ReturnType<typeof api.audioSource>[], tag: string) {
    if (!mayListen() || srcs.length === 0) return;
    tapPlay(sounds, tag, () => {
      sounds.clear();
      for (const src of srcs) sounds.enqueue(src, tag);
    });
  }
  // 「🔊 듣기」 plays a cut-off answer whole too (spec 2), and then the sentence he gave to say (spec talk-say-it 2)
  const playLine = (b: Of<"ryan">) => playFromBubble(replaySounds(b).map((k) => api.audioSource(k)), bubbleTag(b.idx));
  const playSay = (say: SayLine) => playFromBubble(say.parts.map((p) => api.audioSource(p.audio)), sayTag(say.idx));
  const playRec = (r: TryRef) => playFromBubble([api.recordingSource(r.rp_id, r.idx, r.n)], recTag(r));

  // 「읽는 법 보기」 of Ryan's line and of the sentence he gave to say (its own line, spec talk-say-it 2): made on the
  // Mac only when asked; a failure folds it again and the next tap asks again
  async function toggleNotes(idx: number) {
    if (notesOpen[idx]) return setNotesOpen((o) => ({ ...o, [idx]: false }));
    setNotesOpen((o) => ({ ...o, [idx]: true }));
    if (threes[idx] || !rp) return;
    const id = rp.id;
    await notesGates.run(idx, async () => {
      setThrees((t) => ({ ...t, [idx]: "loading" }));
      try {
        const three = await api.getThree(id, idx);
        setThrees((t) => ({ ...t, [idx]: three }));
      } catch {
        setThrees(({ [idx]: _, ...rest }) => rest);
        setNotesOpen((o) => ({ ...o, [idx]: false }));
      }
    });
  }

  const koViewAt = (idx: number) => koView(interp.entry(idx), koOpen[idx] === true);
  function setKo(next: Record<number, boolean>) {
    koOpenNow.current = next;
    setKoOpen(next);
  }
  // 「통역」: made on the Mac only when asked (spec 2); her voice plays only if the line is still open when it comes
  function toggleKo(idx: number) {
    const open = koOpensOnTap(koViewAt(idx));
    setKo({ ...koOpenNow.current, [idx]: open });
    if (open) interp.open(idx, undefined, () => mounted.current && koOpenNow.current[idx] === true);
  }
  const replayKo = (idx: number) => tapPlay(sounds, koTag(idx), () => interp.replay(idx, undefined, () => mounted.current));

  // one past bubble open at a time; the one closing and the one opening start plain (`tapRow`, as in the roleplay)
  function toggleBubble(idx: number) {
    const { open: next, close } = tapRow(openRow, String(idx));
    const shut = Object.fromEntries(close.map((i) => [i, false]));
    setNotesOpen((o) => ({ ...o, ...shut }));
    setKo({ ...koOpenNow.current, ...shut });
    setOpenRow(next);
  }

  // 「자막 보기」 / 「자막 접기」 on one bubble, remembered for the bubbles to come (the others on screen stay); the
  // reading notes fold with the words, and a past bubble's own row closing leaves its subtitles as they are
  function toggleSub(idx: number) {
    const { open, remember } = tapSub(subOpenNow.current, idx);
    setSub(open);
    void subtitlePref.set(remember);
  }

  // Ryan's English line, the sentences I did not hear when I cut in weak (spec 2). The line he says now (`isNow`) has
  // its buttons out; a past one opens them on a tap. The buttons are the roleplay's, in its order.
  function ryanBubble(b: Of<"ryan">, { isNow, speaking }: { isNow: boolean; speaking: boolean }) {
    // the buttons: out on his current line once he has finished, on a tap for a past one; none while he speaks
    const opened = !speaking && (isNow || openRow === String(b.idx));
    const subs = subOpen[b.idx] === true;
    const three = threes[b.idx];
    const body = (
      <>
        {subs && !speaking ? (
          <Text style={styles.ryanText}>
            {b.parts.length === 0
              ? b.text
              : b.parts.map((p, i) => (
                  <Text key={i} style={b.heard !== null && i >= b.heard ? styles.unheard : undefined}>
                    {i > 0 ? " " : ""}
                    {p.text}
                  </Text>
                ))}
          </Text>
        ) : (
          <HiddenWords moving={speaking} />
        )}
        {opened && subs && notesOpen[b.idx] && three === "loading" && (
          <Text style={common.sub}>{keepWords("세 줄을 만들고 있어요…")}</Text>
        )}
        {opened && subs && notesOpen[b.idx] && three && three !== "loading" && <ThreeLineView three={three} />}
        {opened && (
          <KoLine
            view={koViewAt(b.idx)}
            entry={interp.entry(b.idx)}
            onReplay={() => replayKo(b.idx)}
            playing={playingTag === koTag(b.idx)}
          />
        )}
        {opened && (
          <View style={styles.links}>
            <InRowButton
              label={isNow ? "다시 듣기" : "듣기"}
              playing={playingTag === bubbleTag(b.idx)}
              onPress={() => playLine(b)}
              dim={!listenOk}
              textStyle={styles.link}
            />
            <Pressable onPress={() => toggleSub(b.idx)} hitSlop={8}>
              <Text style={styles.link}>{subs ? "자막 접기" : "자막 보기 ›"}</Text>
            </Pressable>
            {subs && (
              <Pressable onPress={() => toggleNotes(b.idx)} hitSlop={8}>
                <Text style={styles.link}>{notesOpen[b.idx] ? "읽는 법 접기" : "읽는 법 보기 ›"}</Text>
              </Pressable>
            )}
            <KoButton view={koViewAt(b.idx)} onPress={() => toggleKo(b.idx)} />
            {practise && <InRowButton label="🎤 따라 말하기" onPress={() => practise(b.idx)} textStyle={styles.link} />}
          </View>
        )}
      </>
    );
    return (
      <Named key={b.idx} part="ryan">
        {isNow ? (
          <View style={[styles.bubble, styles.ryan]}>{body}</View>
        ) : (
          <Pressable onPress={() => toggleBubble(b.idx)} style={[styles.bubble, styles.ryan, opened && styles.ryanOpen]}>
            {body}
          </Pressable>
        )}
      </Named>
    );
  }

  // The sentence Ryan gave to say, under his bubble (spec talk-say-it 3): framed while his bubble is the last one (also
  // while I record), a past row once I have spoken. ☆ saves its own line, as a fixed sentence's.
  function sayBox(say: SayLine, current: boolean) {
    return (
      <SayBox
        say={say}
        current={current}
        open={openRow === String(say.idx)}
        onToggle={() => toggleBubble(say.idx)}
        three={threes[say.idx]}
        notesOpen={notesOpen[say.idx] === true}
        onNotes={() => void toggleNotes(say.idx)}
        playing={playingTag === sayTag(say.idx)}
        listenOk={listenOk}
        onListen={() => playSay(say)}
        onPractise={practise && (() => practise(say.idx))}
        star={{
          saved: saved.has(say.text),
          busy: saved.pending(say.text),
          onPress: () => rp && void saved.toggle(rp.id, say.idx, say.text),
        }}
      />
    );
  }

  // what was heard of my turn; opened, its recording (spec 2, three-line-listen 3). `below` goes under the bubble,
  // outside its Pressable (the live talk's 「↻ 다시 말하기」).
  function myBubble(b: Of<"me">, below?: ReactNode) {
    const opened = openRow === String(b.idx);
    return (
      <Named key={b.idx} part="mine">
        <Pressable onPress={() => toggleBubble(b.idx)} style={[styles.bubble, styles.user, opened && styles.userOpen]}>
          <Text style={styles.plainText}>{keepWords(b.text)}</Text>
          {opened && b.rec && (
            <View style={styles.links}>
              <InRowButton
                label="내 녹음"
                playing={playingTag === recTag(b.rec)}
                onPress={() => b.rec && playRec(b.rec)}
                dim={!listenOk}
                textStyle={styles.link}
              />
            </View>
          )}
        </Pressable>
        {below}
      </Named>
    );
  }

  return { ryanBubble, sayBox, myBubble, playFromBubble, toggleBubble, openRow, listenOk, playingTag, styles };
}

// the bubble with its words hidden: the bars and a gray note (spec free-talk-design 9)
export function HiddenWords({ moving }: { moving: boolean }) {
  return (
    <View style={styles.hidden}>
      <SpeakingBars moving={moving} />
      <Text style={[styles.hint, { marginTop: 0 }]}>{keepWords(moving ? "라이언이 말하는 중" : "자막 숨김")}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  hidden: { flexDirection: "row", alignItems: "center", gap: 10, minHeight: 28 },
  bubble: { borderRadius: 14, padding: 12, marginVertical: 5, maxWidth: "92%" },
  ryan: { backgroundColor: colors.ryan, alignSelf: "flex-start" },
  user: { backgroundColor: colors.user, alignSelf: "flex-end" },
  ryanOpen: { backgroundColor: "#E9ECEF" },
  userOpen: { backgroundColor: "#D0EBFF" },
  ryanText: { fontSize: 20, color: colors.text, lineHeight: 28 },
  // the sentences of a cut-off answer I did not hear (spec 2)
  unheard: { color: colors.weak },
  plainText: { fontSize: 17, color: colors.text, lineHeight: 25 },
  hint: { fontSize: 13, color: colors.weak, marginTop: 4 },
  links: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", rowGap: 12, columnGap: 16, marginTop: 8 },
  link: { fontSize: 15, color: colors.primary, fontWeight: "600" },
});
