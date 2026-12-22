// 「자유 대화」 (spec free-talk-design 2, 6): Ryan asks a first question, I answer with 「🎤 말하기」, he answers from his
// first sentence on, and 「대화 끝내기」 shows the fixes one at a time (`TalkFixScreen`, spec 7). `talkReduce` decides
// what shows; this opens the talk, plays the sounds, records (`useMic`) and sends.
//
// Cutting Ryan off (spec 2): his sounds play under `talk:<key>`, and the keys whose sound has started are kept, so the
// tap that cuts him says how many of his sentences I heard (`heardCount`). The reducer's `turn` grows with every
// recording and with 「대화 끝내기」, and the stream's events are checked against it through `now` (`isCurrent`): the
// answer to an older turn, its sounds and its 「sounds ended」 are dropped before a sound is queued.
//
// 「↻ 다시 말하기」 (spec talk-resay 1, 2, 4): under my last bubble, until I record again, end, or ask Sohee for a hint on
// Ryan's reply to it (`redoTarget`). It shares `mic.start` with 「🎤 말하기」: `redoAt` says which was pressed, and
// `beforeStart` drops that turn (`dropper`, the `redo` action) and stops Ryan's sound. The next upload and the end wait
// for the drop request (`dropper.settle`).
//
// 「말해 볼 문장」 (spec talk-say-it 3): the sentence Ryan gave to say shows in `SayBox` under his bubble, framed on my
// turn and smaller once past. Its 🔊 is his English model, its three lines come as his line's do, its ☆ is the saved
// store's toggle as on the fixes screen; 「다시 듣기」 on his bubble plays his reply then the sentence (`replaySounds`).
//
// Ryan's bubbles, the say box and mine, with their subtitles, reading notes and 「통역」, are drawn by `useTalkBubbles`
// (`talkBubbles.tsx`), shared with a past talk opened again (spec talk-history 5); Sohee's chance, 「↻ 다시 말하기」, the
// mic and Ryan's `help` line stay here. The frame and the controls are copies of `RoleplayScreen`'s (feedback, hint,
// micHint, count); they move into one place with the recording wiring (docs/todo
// 20261108_44_todo_roleplay_use_usemic.md).
import { Fragment, useEffect, useReducer, useRef, useState, type ComponentRef } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";

import { api } from "../api";
import type { Home, TalkEvent, ThreeLine } from "../api/types";
import type { SoundQueue } from "../audio/player";
import { tapPlay } from "../audio/tapPlay";
import { useMic } from "../audio/useMic";
import { createGate, createGates, tapHold, tapThenHold } from "../flow/gate";
import {
  canAskFull,
  canAskHint,
  createSoheeChance,
  hintSoundTag,
  lastReply,
  soheeFullTag,
  soheeTag,
  type Chances,
  type SoheeChance,
} from "../flow/soheeChance";
import {
  canEnd,
  canSpeak,
  cutOf,
  englishTurns,
  heardCount,
  isCurrent,
  lineSounds,
  mayListenTalk,
  micHint,
  redoTarget,
  ryanSpeaking,
  talkInitial,
  talkMessageIsError,
  talkReduce,
  turnNo,
  type TalkAction,
  type TalkBubble,
  type TalkState,
} from "../flow/talk";
import { createDropper } from "../flow/talkDrop";
import { BackButton, useBackKey } from "../ui/BackButton";
import { Button } from "../ui/Button";
import { keepWords } from "../ui/keepWords";
import { Named } from "../ui/Named";
import { PlayLabel } from "../ui/PlayIcon";
import { SoheeChanceButton } from "../ui/SoheeChanceButton";
import { SoheeHint } from "../ui/SoheeHint";
import { SoonEnds, StopButton } from "../ui/StopButton";
import { colors, top } from "../ui/theme";
import { ErrorText, messageOf, styles as common, Waiting } from "./common";
import { bubbleTag, HiddenWords, useTalkBubbles } from "./talkBubbles";
import { TalkFixScreen } from "./TalkFixScreen";

// sohee: her face and whisper face from /home (`images.sohee`); absent on an older server, then her words alone
type Props = { sounds: SoundQueue; sohee?: Home["images"]["sohee"]; onHome: () => void };
type Of<K extends TalkBubble["kind"]> = Extract<TalkBubble, { kind: K }>;

// Ryan's sounds in the talk: the keys whose sound has started are the sentences I heard (spec 2)
const TALK = "talk:";
const talkTag = (key: string) => TALK + key;

export function TalkScreen({ sounds, sohee, onHome }: Props) {
  const [s, dispatch] = useReducer(talkReduce, talkInitial);
  // The talk with every action so far, drawn or not: a tap that lands before the redraw (the second tap of a double
  // tap, 「대화 끝내기」 and 「🎤 말하기」 together) reads where the talk is now (REVIEW.md 「앱 화면」).
  const now = useRef<TalkState>(talkInitial);
  function act(a: TalkAction) {
    now.current = talkReduce(now.current, a);
    dispatch(a);
  }
  const rp = s.roleplay;
  // false once I leave (back, or ending a talk with nothing said) and on unmount: what arrives late is dropped
  const mounted = useRef(true);
  // Ryan's sound keys whose sound has started since the last cut (`heardCount`)
  const started = useRef<Set<string>>(new Set());
  // one opening and one end at a time: a double tap on 「대화 끝내기」 asks Claude for the fixes once (spec Review Focus 2)
  const openGate = useRef(createGate()).current;
  const endGate = useRef(createGate()).current;
  const scroll = useRef<ComponentRef<typeof ScrollView>>(null);
  // the bubbles' 🔊 and Sohee's line play only on my turn, Sohee by herself only with nothing playing (`mayListenTalk`)
  const bubbles = useTalkBubbles({
    rp,
    sounds,
    bubbles: s.bubbles,
    mayListen: () => mounted.current && mayListenTalk(now.current),
    mayAutoKo: (auto) => mounted.current && mayListenTalk(now.current) && (!auto || !sounds.isPlaying()),
    mounted,
  });
  const { ryanBubble, sayBox, playFromBubble, listenOk, playingTag, styles: bubbleStyles } = bubbles;
  // 「소희 찬스」 (spec free-talk-design 9): the requests and when her voice plays are in `flow/soheeChance.ts`
  const [chances, setChances] = useState<Chances>({});
  // the chances now, set with the state: a tap on 「↻ 다시 말하기」 before the redraw sees a hint just asked for
  const chancesNow = useRef<Chances>({});
  const asked = (idx: number) => chancesNow.current[idx] !== undefined;
  // which button started the recording: the redone turn's idx, or null for 「🎤 말하기」 (read once in `beforeStart`)
  // every caller writes it right before `mic.start()`, so a tap the gate refused never leaks into the next one
  const redoAt = useRef<number | null>(null);
  // the drop requests, settled before the next upload and before the end (spec talk-resay 3)
  const dropper = useRef(createDropper((idx) => api.dropTurn(now.current.roleplay?.id ?? "", idx))).current;
  // older Sohee bubbles a tap opened; the one on Ryan's latest reply is always open
  const [soheeOpen, setSoheeOpen] = useState<Record<number, boolean>>({});
  const [hintThrees, setHintThrees] = useState<Record<number, ThreeLine | "loading">>({});
  const [hintNotesOpen, setHintNotesOpen] = useState<Record<number, boolean>>({});
  // one request for the full sentence's notes per line at a time (REVIEW.md 「앱 화면」): the second tap of a double
  // tap reads the state from before the first one's redraw
  const hintNotesGates = useRef(createGates<number>()).current;
  const chanceRef = useRef<SoheeChance | null>(null);
  if (chanceRef.current === null) {
    const talkId = () => now.current.roleplay?.id ?? "";
    chanceRef.current = createSoheeChance({
      getHint: (idx) => api.getHint(talkId(), idx),
      getHintAudio: (idx) => api.getHintAudio(talkId(), idx),
      showFull: (idx) => api.showFull(talkId(), idx),
      getHintSound: (idx, n) => api.getHintSound(talkId(), idx, n),
      talk: () => now.current,
      playing: () => sounds.isPlaying(),
      // tagged with her line, so its 🔊 bounces while she speaks; nothing after I left (`mounted`, before unmount)
      play: (audio, tag) => {
        if (!mounted.current) return;
        sounds.clear();
        sounds.enqueue(api.audioSource(audio), tag);
      },
      onChange: (c) => {
        chancesNow.current = c;
        setChances(c);
      },
    });
  }
  const chance = chanceRef.current;
  useEffect(() => {
    chance.start();
    return () => chance.stop();
  }, [chance]);

  const mic = useMic({
    canStart: () =>
      mounted.current &&
      (redoAt.current === null ? canSpeak(now.current) : redoTarget(now.current, asked) === redoAt.current),
    // 「🎤 말하기」 while Ryan speaks cuts him off: his sound stops at once and how much I heard goes with the turn.
    // 「↻ 다시 말하기」 drops my last turn (the request goes once, here); Ryan's sound stops with no count, since the
    // dropped turn's reply needs none and his earlier line keeps its own cut.
    beforeStart: () => {
      const idx = redoAt.current;
      redoAt.current = null;
      if (idx === null) return act({ type: "recordStart", heard: cutRyan() });
      sounds.clear();
      started.current = new Set();
      dropper.drop(idx);
      act({ type: "redo", idx });
    },
    onCancelled: () => act({ type: "recordCancel" }),
    onNoSpeech: () => act({ type: "noSpeech" }),
    onFailed: () => act({ type: "micFailed" }),
    onStopped: () => act({ type: "recordStop" }),
    send,
  });

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(
    () =>
      sounds.subscribeTag(({ tag }) => {
        if (tag?.startsWith(TALK)) started.current.add(tag.slice(TALK.length));
      }),
    [sounds],
  );

  useEffect(() => openTalk(), []); // eslint-disable-line react-hooks/exhaustive-deps

  // Ryan's turn ends when his sounds have played and all of his answer is in (`done`). `done` may come after the last
  // sound ended: `onIdle` then calls at once (the reducer drops an early `ryanDone`). A cut-off answer's call finds a
  // newer turn and does nothing; `sounds.clear()` at the cut drops it too.
  useEffect(() => {
    if (s.phase !== "ryan" || !s.done) return;
    const turn = s.turn;
    sounds.onIdle(() => {
      if (mounted.current && isCurrent(now.current, turn)) act({ type: "ryanDone" });
    });
  }, [s.phase, s.done, s.turn, sounds]); // eslint-disable-line react-hooks/exhaustive-deps

  // what was said, Ryan's text and a message come in at the bottom. Always a moment later: on Android a scroll run
  // with the views that appear in the same commit stops above them (PR #20 review).
  const toEnd = () => setTimeout(() => scroll.current?.scrollToEnd({ animated: true }), 50);
  // Sohee's bubble on Ryan's latest reply comes in at the bottom too, and grows with her hint and step 2
  const latest = lastReply(s);
  const latestStep = latest === null ? undefined : chances[latest]?.step;
  useEffect(() => {
    toEnd();
  }, [s.bubbles.length, s.phase, s.pending, s.message, latestStep]);

  // Ryan asks his first question at once: its sound was made on the Mac ahead (spec 2)
  function openTalk() {
    void openGate.run(async () => {
      try {
        const talk = await api.createTalk();
        if (!mounted.current) return;
        const first = talk.lines[0];
        if (!first) throw new Error("a talk without its first question");
        for (const k of lineSounds(first)) sounds.enqueue(api.audioSource(k), talkTag(k));
        act({ type: "opened", roleplay: talk });
      } catch (e) {
        if (mounted.current) act({ type: "openFailed", message: messageOf(e) });
      }
    });
  }

  // Stops Ryan for a recording or the end, saying how many sentences of his answer I heard: only while he says it
  // (spec 2). What starts from here on belongs to his next answer.
  function cutRyan(): number | null {
    const t = now.current;
    const last = t.bubbles[t.bubbles.length - 1];
    const heard = t.phase === "ryan" && last?.kind === "ryan" ? heardCount(last.parts, started.current) : null;
    sounds.clear();
    started.current = new Set();
    return heard;
  }

  // Sends my turn and plays Ryan's answer as it streams in, from his first sentence (spec 2, 4). Only the turn on
  // screen plays: a turn I cut off, ended or left behind (`isCurrent`, `live`, back) is dropped here, before its sound
  // is queued, and by the reducer.
  async function send(uri: string, live: () => boolean) {
    const t = now.current;
    const id = t.roleplay?.id;
    const turn = t.turn; // this recording's: `recordStart` grew it
    const current = () => live() && mounted.current && isCurrent(now.current, turn);
    if (!id || !current()) return;
    const onEvent = (e: TalkEvent) => {
      if (!current()) return;
      if (e.type === "audio") sounds.enqueue(api.audioSource(e.key), talkTag(e.key));
      // Ryan's English voice plays; the words on screen are the app's Korean (`talkErrorText`)
      if (e.type === "error" && e.say?.audio) sounds.enqueue(api.audioSource(e.say.audio));
      act({ type: "event", turn, e });
    };
    try {
      await dropper.settle(); // a drop that did not reach the Mac goes once more; if it fails, this turn is not sent
      if (!current()) return; // settling can take a while: I may have left, redone again or ended meanwhile
      // a cut made before a cancelled recording is still on Ryan's line (`cutOf`)
      await api.talkTurn(id, uri, cutOf(t), onEvent);
    } catch (e) {
      if (current()) act({ type: "failed", turn, message: messageOf(e) });
    }
  }

  // 「대화 끝내기」 (spec 6): Ryan stops for good and the Mac picks the fixes. `endStart` moves past the turn as
  // 「🎤 말하기」 does, so the later sentences of a reply I ended in are dropped in `send` while the fixes are made; how
  // many I heard goes with the end. With no English turn there is nothing to fix, so home at once. Not after 「취소」
  // for a moment: this button is drawn where 「취소」 was, and the second tap of its double tap must not end the talk
  // (spec record-cancel-skip 5).
  const endTalk = () => {
    if (tapHold.on) return;
    void endGate.run(async () => {
      const t = now.current;
      if (!mounted.current || !canEnd(t)) return;
      if (englishTurns(t) === 0) {
        mounted.current = false;
        sounds.clear();
        onHome();
        return;
      }
      act({ type: "endStart", heard: cutRyan() });
      await askEnd();
    });
  };

  // The cut kept on Ryan's last line goes with it, also one made before a cancelled recording (as with a turn)
  async function askEnd() {
    const t = now.current;
    const id = t.roleplay?.id;
    if (!id) return;
    try {
      await dropper.settle();
      if (!mounted.current) return;
      const end = await api.endTalk(id, cutOf(t));
      if (mounted.current) act({ type: "ended", end });
    } catch (e) {
      if (mounted.current) act({ type: "endFailed", message: messageOf(e) });
    }
  }

  // 「다시 시도」: the opening or the end again. The redraw puts 「🎤 말하기」 there, so taps are held a moment (as in the
  // roleplay); a second tap finds the talk no longer in error.
  const retry = () =>
    tapThenHold(tapHold, () => {
      const t = now.current;
      if (t.phase !== "error") return;
      act({ type: "retry" });
      if (t.errorFrom === "opening") openTalk();
      else if (t.errorFrom === "ending") void endGate.run(askEnd);
    });

  // Back (the button and the phone's key): home without asking and without fixes (spec 2). Ryan stops, a recording in
  // progress is deleted unsent, and what arrives late is dropped (`mounted`, `useMic`).
  async function leave() {
    if (!mounted.current) return;
    mounted.current = false;
    sounds.clear();
    try {
      await mic.leave();
    } finally {
      onHome();
    }
  }
  const goBack = () => void leave();
  useBackKey(goBack);

  // Ryan's fixed `help` line again, as a bubble's 🔊
  const playHelp = (b: Of<"help">) => b.audio && playFromBubble([api.audioSource(b.audio)], bubbleTag(b.idx));

  // A tap on Sohee's Korean: her voice again, under the rule of a bubble's 🔊 (my turn only, stopping what plays)
  function replaySohee(idx: number, which: "hint" | "full") {
    if (!mounted.current || !mayListenTalk(now.current)) return;
    tapPlay(sounds, which === "hint" ? soheeTag(idx) : soheeFullTag(idx), () => void chance.replay(idx, which));
  }
  // Ryan's English model of an opener or of the full sentence, made on the Mac when first asked: a tap while it plays
  // stops it, as any bubble 🔊 (the second tap of a double tap does nothing, `playTap`)
  function playHintSound(idx: number, n: number) {
    const tag = hintSoundTag(idx, n);
    if (!mounted.current || !mayListenTalk(now.current)) return;
    if (sounds.nowTag().tag === tag) return tapPlay(sounds, tag, () => {});
    void chance.ryanSound(idx, n).then((audio) => {
      if (audio) playFromBubble([api.audioSource(audio)], tag);
    });
  }
  // the full sentence's 「읽는 법 보기」: made on the Mac only when asked, as Ryan's; a failure folds it again
  async function toggleHintNotes(idx: number) {
    if (hintNotesOpen[idx]) return setHintNotesOpen((o) => ({ ...o, [idx]: false }));
    setHintNotesOpen((o) => ({ ...o, [idx]: true }));
    if (hintThrees[idx] || !rp) return;
    const id = rp.id;
    await hintNotesGates.run(idx, async () => {
      setHintThrees((t) => ({ ...t, [idx]: "loading" }));
      try {
        const three = await api.getHintThree(id, idx);
        setHintThrees((t) => ({ ...t, [idx]: three }));
      } catch {
        setHintThrees(({ [idx]: _, ...rest }) => rest);
        setHintNotesOpen((o) => ({ ...o, [idx]: false }));
      }
    });
  }

  // Sohee's bubble right under Ryan's line it belongs to: open while it is his latest reply (also while I record and
  // wait), folded once he has a newer one, opened again on a tap. A failure on an older line keeps nothing to show.
  function soheeBubble(idx: number) {
    const c = chances[idx];
    const isLatest = idx === latest;
    if (!c || (!isLatest && c.step === "failed")) return null;
    return (
      <SoheeHint
        chance={c}
        open={isLatest || soheeOpen[idx] === true}
        latest={isLatest}
        faces={sohee}
        canFull={canAskFull(s, c)}
        listenOk={listenOk}
        playingTag={playingTag}
        three={hintThrees[idx]}
        notesOpen={hintNotesOpen[idx] === true}
        onToggle={() => setSoheeOpen((o) => ({ ...o, [idx]: !o[idx] }))}
        onReplay={(which) => replaySohee(idx, which)}
        onSound={(n) => playHintSound(idx, n)}
        onFull={() => void chance.askFull(idx)}
        onNotes={() => void toggleHintNotes(idx)}
      />
    );
  }

  // my turn's bubble, and right under the words it redoes, where the thumb reaches, 「↻ 다시 말하기」 (spec talk-resay 1)
  const myBubble = (b: Of<"me">) =>
    bubbles.myBubble(
      b,
      b.idx === redoTarget(s, asked) && (
        <View style={styles.redoRow}>
          <Button
            small
            kind="secondary"
            label="↻ 다시 말하기"
            onPress={() => {
              redoAt.current = b.idx;
              mic.start();
            }}
          />
        </View>
      ),
    );

  // Ryan's fixed English line asking for English after Korean said with 「🎤 말하기」 (spec 3): the yellow box, his
  // voice again on a tap
  function helpBubble(b: Of<"help">) {
    return (
      <Named key={b.idx} part="feedback">
        <Pressable onPress={() => playHelp(b)} style={[bubbleStyles.bubble, styles.feedback]}>
          <Text style={bubbleStyles.plainText}>{keepWords(b.text)}</Text>
          {b.audio && <PlayLabel on={playingTag === bubbleTag(b.idx)} label="눌러서 다시 듣기" style={bubbleStyles.hint} />}
        </Pressable>
      </Named>
    );
  }

  // her face on the 「소희 찬스 N번 썼어요」 line, as on her button; none from an older server
  if (s.phase === "fixes" && rp && s.end)
    return <TalkFixScreen rp={rp} end={s.end} sounds={sounds} soheeFace={sohee?.face} onHome={onHome} />;

  const last = s.bubbles[s.bubbles.length - 1];
  const nowIdx = last?.kind === "ryan" ? last.idx : null;
  const hint = micHint(s);

  return (
    <View style={styles.wrap}>
      <View style={styles.header}>
        <BackButton onPress={goBack} />
        <View style={styles.titleRow}>
          <Text style={[common.title, styles.titleText]}>{keepWords("자유 대화")}</Text>
          {rp && <Text style={styles.count}>{keepWords(`${turnNo(s)}번째`)}</Text>}
        </View>
      </View>
      <ScrollView ref={scroll} contentContainerStyle={styles.scroll}>
        {/* who says each bubble, like a messenger: Ryan left in gray, me right in blue (as in the roleplay) */}
        {s.bubbles.map((b) =>
          b.kind === "ryan" ? (
            <Fragment key={b.idx}>
              {ryanBubble(b, { isNow: b.idx === nowIdx, speaking: b.idx === nowIdx && ryanSpeaking(s, b.idx) })}
              {soheeBubble(b.idx)}
              {b.say && sayBox(b.say, b.idx === nowIdx)}
            </Fragment>
          ) : b.kind === "me" ? (
            myBubble(b)
          ) : (
            helpBubble(b)
          ),
        )}
        {s.phase === "opening" && <Waiting who="ryan" text={keepWords("준비하고 있어요")} onShow={toEnd} />}
        {s.phase === "waiting" && s.pending === "" && (
          <Waiting who="ryan" text={keepWords("라이언이 듣고 있어요")} onShow={toEnd} />
        )}
        {/* Ryan's answer as it is written, before it is his line: the moving bars only, no words and no buttons */}
        {s.pending !== "" && (
          <Named part="ryan">
            <View style={[bubbleStyles.bubble, bubbleStyles.ryan]}>
              <HiddenWords moving />
            </View>
          </Named>
        )}
        {s.phase === "ending" && <Waiting who="ryan" text={keepWords("라이언이 대화를 돌아보고 있어요")} onShow={toEnd} />}
        {s.message &&
          (talkMessageIsError(s) ? <ErrorText text={s.message} /> : <Text style={styles.notice}>{keepWords(s.message)}</Text>)}
      </ScrollView>

      {/* the less important button on the left, the main one filling the rest (spec button-colors 1, record-cancel-skip 4) */}
      <View style={styles.controls}>
        {s.phase === "recording" ? (
          <>
            {/* near the 55 s stop, that recording ends soon (spec record-feedback 2) */}
            <SoonEnds since={mic.liveSince} />
            <View style={styles.pair}>
              <Button label="취소" onPress={mic.cancel} kind="secondary" />
              {/* 「● 말하기 끝」: blue, a blinking red dot and the voice line once the mic is on (spec record-feedback 2) */}
              <StopButton live={mic.liveSince !== null} onLevel={mic.onLevel} onPress={mic.stop} />
            </View>
          </>
        ) : s.phase === "error" ? (
          <Button label="다시 시도" onPress={retry} />
        ) : (
          <>
            {/* 「소희 찬스」 above the row, on the left: the hint for Ryan's latest reply, once (spec 9). Gray while he
                speaks, while she thinks, once used on his line and when he gave a sentence to say (spec talk-say-it
                3); a failed one can be asked again. */}
            <SoheeChanceButton face={sohee?.face} on={canAskHint(s, chances)} onPress={() => void chance.ask()} />
            {/* my first turn says to tap 🎤 first (spec 2, record-feedback 3); a turn with Ryan's sentence, to say it */}
            {hint && <Text style={styles.micHint}>{keepWords(hint)}</Text>}
            <View style={styles.pair}>
              <Button label="대화 끝내기" onPress={endTalk} kind="secondary" disabled={!canEnd(s)} />
              <Button
                label="🎤 말하기"
                onPress={() => {
                  redoAt.current = null;
                  mic.start();
                }}
                disabled={!canSpeak(s)}
                grow
              />
            </View>
          </>
        )}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: colors.bg, paddingTop: top },
  header: { paddingHorizontal: 16, paddingBottom: 8, borderBottomWidth: 1, borderBottomColor: "#E9ECEF" },
  titleRow: { flexDirection: "row", alignItems: "center", gap: 8 },
  titleText: { flexShrink: 1 },
  // 「N번째」 in my blue, where the roleplay has 「내 대사 2/3」 (spec 2)
  count: { fontSize: 14, fontWeight: "700", color: colors.primary, backgroundColor: colors.user, borderRadius: 10, paddingHorizontal: 8, paddingVertical: 2 },
  scroll: { padding: 16, paddingBottom: 32 },
  // Ryan's fixed `help` line in the yellow box; the bubble itself is `useTalkBubbles`'s
  feedback: { backgroundColor: colors.feedback, alignSelf: "flex-start" },
  notice: { fontSize: 16, color: colors.sub, marginTop: 8 },
  redoRow: { alignSelf: "flex-end", marginBottom: 4 },
  micHint: { textAlign: "center", color: colors.primary, fontSize: 15, fontWeight: "600", marginBottom: 2 },
  controls: { padding: 12, borderTopWidth: 1, borderTopColor: "#E9ECEF" },
  pair: { flexDirection: "row", gap: 8 },
});
