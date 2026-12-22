// A past free talk opened again from 「지난 대화」 (spec docs/superpowers/specs/2026-12-22-talk-history-design.md 4, 5,
// 6). The talk as it was on screen, read from the Mac's record: Ryan's bubbles, the 「말해 볼 문장」 boxes and mine are
// the live talk's (`useTalkBubbles`), with nothing to say into it (no mic for talking, the talk's own recording mic;
// no 「대화 끝내기」, 「↻ 다시 말하기」 or Sohee's chance). Under them, the sentences Ryan corrected at the end. At the
// top the name with 「✎」 to rename it, and 「지우기」, which deletes the talk on the Mac after the phone's own question.
// Each of Ryan's lines, the sentences to say and the fixes have a 🎤 that follows along from there to the end;
// 「🎤 처음부터 따라 말하기」 does all of them (spec 9).
import { Fragment, useEffect, useMemo, useRef, useState, type Dispatch } from "react";
import { Alert, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";

import { api } from "../api";
import type { Roleplay, ScriptLine, TalkRow } from "../api/types";
import type { SoundQueue } from "../audio/player";
import { createGate, createGates } from "../flow/gate";
import type { Action } from "../flow/state";
import type { TalkBubble } from "../flow/talk";
import {
  deleteFailure,
  deleteNotice,
  freshRow,
  historyBubbles,
  historyFixes,
  nameToSave,
  orderFrom,
  practiceOrder,
  rowTitle,
  rowWhen,
  savedOnTalk,
  withName,
} from "../flow/talkHistory";
import { BackButton, useBackKey } from "../ui/BackButton";
import { Button } from "../ui/Button";
import { Chunked } from "../ui/Chunked";
import { InRowButton } from "../ui/InRowButton";
import { keepWords } from "../ui/keepWords";
import { StarButton } from "../ui/Star";
import { useSaved } from "../ui/useSaved";
import { colors, top } from "../ui/theme";
import { ErrorText, messageOf, styles as common, Waiting } from "./common";
import { useTalkBubbles } from "./talkBubbles";

type Props = { row: TalkRow; sounds: SoundQueue; dispatch: Dispatch<Action> };

// the 🔊 of a corrected sentence, by its line (spec play-button-feedback 2)
const fixTag = (idx: number) => `fix:${idx}`;
const NO_BUBBLES: TalkBubble[] = [];

export function TalkHistoryScreen({ row, sounds, dispatch }: Props) {
  const saved = useSaved();
  // false once the screen is left: the record, a rename or a delete arriving late does nothing
  const mounted = useRef(true);
  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  const [rp, setRp] = useState<Roleplay | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  // the row of now, for the title, the date line and the delete question; without it the list's, with no error shown
  const [got, setGot] = useState<TalkRow | null>(null);
  const shown = freshRow(row, got);
  // opening asks the Mac for the record and the row only, never Claude (spec 5); again on each return from a practice
  async function load() {
    setLoadError(null);
    void api.talk(row.id).then(
      (t) => {
        if (mounted.current) setGot(t);
      },
      () => {},
    );
    try {
      const record = await api.getRoleplay(row.id);
      if (mounted.current) setRp(record);
    } catch (e) {
      if (mounted.current) setLoadError(messageOf(e));
    }
  }
  useEffect(() => {
    void load();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // made once per record: `useTalkBubbles` gives each new Ryan bubble its subtitle state when the list changes
  const bubbleList = useMemo(() => (rp ? historyBubbles(rp) : NO_BUBBLES), [rp]);
  const fixes = useMemo(() => (rp ? historyFixes(rp) : []), [rp]);
  const order = useMemo(() => practiceOrder(bubbleList, fixes), [bubbleList, fixes]);
  // to the roleplay's practice screen; a second tap is ignored there (`practiseTalk` is only taken from this screen)
  function practise(lines: number[]) {
    // not while a delete is on its way: leaving would drop its answer, and a deleted talk has no line to practise
    if (!rp || deleteGate.busy) return;
    sounds.clear();
    dispatch({ type: "practiseTalk", roleplay: withName(rp, name), order: lines, row: { ...shown, title: name } });
  }
  const practiseFrom = (idx: number) => practise(orderFrom(order, idx));
  // nothing is live here, so a 🔊 may play whenever the screen is open; Sohee by herself only with nothing playing
  const { ryanBubble, sayBox, myBubble, playFromBubble, listenOk, playingTag, styles: bubbleStyles } = useTalkBubbles({
    rp,
    sounds,
    bubbles: bubbleList,
    mayListen: () => mounted.current,
    mayAutoKo: (auto) => mounted.current && (!auto || !sounds.isPlaying()),
    mounted,
    practise: practiseFrom,
  });

  const back = () => {
    sounds.clear();
    dispatch({ type: "back" });
  };
  useBackKey(back);

  // 「✎」 (spec 4): the title becomes a field with the name in it; 「저장」 is off while `nameToSave` says no
  // a name saved here stays over the row's, also one that arrives after the save
  const [renamed, setRenamed] = useState<string | null>(null);
  const name = renamed ?? shown.title;
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [renameError, setRenameError] = useState<string | null>(null);
  const [renaming, setRenaming] = useState(false);
  const renameGate = useRef(createGate()).current;
  const toSave = nameToSave(draft);
  function startEdit() {
    setDraft(name ?? "");
    setRenameError(null);
    setEditing(true);
  }
  function save() {
    const title = nameToSave(draft);
    if (title === null) return;
    // a double tap on 「저장」 sends the name once (the gate, not `renaming`, which is the last render's value)
    void renameGate.run(async () => {
      setRenaming(true);
      setRenameError(null);
      try {
        const answer = await api.renameTalk(row.id, title);
        if (!mounted.current) return;
        setRenamed(answer.title);
        setEditing(false);
      } catch (e) {
        if (mounted.current) setRenameError(messageOf(e));
      } finally {
        if (mounted.current) setRenaming(false);
      }
    });
  }

  // 「지우기」 (spec 6): the phone's question, then one DELETE however often it is tapped; done, back to the list
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const deleteGate = useRef(createGate()).current;
  function askDelete() {
    if (deleteGate.busy) return;
    const notice = deleteNotice({ recordings: shown.recordings, saved: savedOnTalk(shown, saved.items()) });
    Alert.alert("이 대화를 지울까요?", notice, [
      { text: "취소", style: "cancel" },
      {
        text: "지우기",
        style: "destructive",
        onPress: () =>
          void deleteGate.run(async () => {
            setDeleting(true);
            setDeleteError(null);
            try {
              await api.deleteTalk(row.id);
              if (!mounted.current) return;
              sounds.clear();
              dispatch({ type: "talkDeleted" });
            } catch (e) {
              if (!mounted.current) return;
              const failure = deleteFailure(e);
              // deleted already: the same as done
              if (failure === "gone") {
                sounds.clear();
                dispatch({ type: "talkDeleted" });
                return;
              }
              // the talk stays as it was, the error above it
              setDeleteError(failure);
              setDeleting(false);
            }
          }),
      },
    ]);
  }

  // 「듣기」 of a fix whose sound the Mac could not make (spec 5): asked again on the tap, played, and kept in the record
  // so the next tap plays at once. The sound is the Mac's voice, but if the line has no reading notes yet the Mac also
  // makes them with Claude (rare, small cost)
  const [soundErrors, setSoundErrors] = useState<Record<number, string | null>>({});
  const soundGates = useRef(createGates<number>()).current;
  // the lines being asked for, to dim their 「듣기」 (the gate does not redraw)
  const [fetching, setFetching] = useState<ReadonlySet<number>>(new Set());
  function listenFix(line: ScriptLine) {
    const tag = fixTag(line.idx);
    const play = (audio: string) => playFromBubble([api.audioSource(audio)], tag);
    if (line.audio) return play(line.audio);
    if (!rp) return;
    const id = rp.id;
    void soundGates.run(line.idx, async () => {
      setSoundErrors((e) => ({ ...e, [line.idx]: null }));
      setFetching((f) => new Set(f).add(line.idx));
      try {
        const { audio } = await api.getLine(id, line.idx);
        if (!mounted.current) return;
        // the Mac answers with the line without its sound when the voice failed, not with an error
        if (!audio) throw new Error("no sound");
        setRp((r) => r && { ...r, lines: r.lines.map((l) => (l.idx === line.idx ? { ...l, audio } : l)) });
        play(audio);
      } catch (e) {
        if (mounted.current) setSoundErrors((errors) => ({ ...errors, [line.idx]: messageOf(e) }));
      } finally {
        if (mounted.current) setFetching((f) => new Set([...f].filter((idx) => idx !== line.idx)));
      }
    });
  }

  // 「라이언이 고쳐 준 문장」 (spec 5): what I said struck through, the fix with its chunk painted, 🔊, ☆ and 🎤; no Korean
  // explanation, the sentence is what is looked at again
  function fixBox(line: ScriptLine) {
    const tag = fixTag(line.idx);
    return (
      <View key={line.idx} style={styles.fix}>
        {line.fix && <Text style={styles.said}>{line.fix.said}</Text>}
        <Text style={styles.fixText}>
          <Chunked text={line.text} chunk={line.chunk} />
        </Text>
        <View style={bubbleStyles.links}>
          <InRowButton
            label="듣기"
            playing={playingTag === tag}
            onPress={() => listenFix(line)}
            dim={!listenOk || fetching.has(line.idx)}
            textStyle={bubbleStyles.link}
          />
          <StarButton
            saved={saved.has(line.text)}
            busy={saved.pending(line.text)}
            onPress={() => rp && void saved.toggle(rp.id, line.idx, line.text)}
          />
          <InRowButton label="🎤" onPress={() => practiseFrom(line.idx)} textStyle={bubbleStyles.link} />
        </View>
        {soundErrors[line.idx] && <ErrorText text={soundErrors[line.idx]!} />}
      </View>
    );
  }

  return (
    <View style={styles.wrap}>
      <View style={styles.header}>
        <View style={styles.topRow}>
          <BackButton onPress={back} />
          <Pressable
            accessibilityRole="button"
            onPress={askDelete}
            hitSlop={12}
            style={({ pressed }) => [styles.deleteButton, (pressed || deleting) && styles.dim]}
          >
            <Text style={styles.deleteLabel}>지우기</Text>
          </Pressable>
        </View>
        {editing ? (
          <>
            <TextInput
              value={draft}
              onChangeText={setDraft}
              autoFocus
              returnKeyType="done"
              onSubmitEditing={save}
              style={styles.input}
            />
            {renameError && <ErrorText text={renameError} />}
            <View style={styles.pair}>
              <Button label="취소" kind="secondary" small onPress={() => setEditing(false)} disabled={renaming} />
              <Button label="저장" small onPress={save} disabled={toSave === null || renaming} />
            </View>
          </>
        ) : (
          <View style={styles.titleRow}>
            <Text style={[common.title, styles.titleText]}>{keepWords(name ?? rowTitle(shown))}</Text>
            <Pressable accessibilityRole="button" accessibilityLabel="이름 고치기" onPress={startEdit} hitSlop={10}>
              <Text style={styles.edit}>✎</Text>
            </Pressable>
          </View>
        )}
        <Text style={styles.when}>{rowWhen(shown)}</Text>
        {deleteError && <ErrorText text={deleteError} />}
      </View>
      <ScrollView contentContainerStyle={styles.scroll}>
        {!rp && !loadError && <Waiting who="ryan" text="지난번 대화를 찾고 있어요" />}
        {loadError && (
          <>
            <ErrorText text={loadError} />
            <Button label="다시 시도" onPress={() => void load()} />
          </>
        )}
        {/* the live talk's bubbles, all of them past ones: each opens its buttons on a tap */}
        {bubbleList.map((b) =>
          b.kind === "ryan" ? (
            <Fragment key={b.idx}>
              {ryanBubble(b, { isNow: false, speaking: false })}
              {b.say && sayBox(b.say, false)}
            </Fragment>
          ) : b.kind === "me" ? (
            myBubble(b)
          ) : null,
        )}
        {fixes.length > 0 && (
          <>
            <Text style={styles.label}>{keepWords("라이언이 고쳐 준 문장")}</Text>
            {fixes.map(fixBox)}
          </>
        )}
        {rp && order.length > 0 && (
          <View style={styles.all}>
            <Button label="🎤 처음부터 따라 말하기" onPress={() => practise(order)} />
          </View>
        )}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { flex: 1, backgroundColor: colors.bg, paddingTop: top },
  header: { paddingHorizontal: 16, paddingBottom: 8, borderBottomWidth: 1, borderBottomColor: "#E9ECEF" },
  topRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "center" },
  // as tall as 「‹ 뒤로」 beside it
  deleteButton: { paddingVertical: 6, paddingLeft: 12 },
  deleteLabel: { fontSize: 17, color: colors.danger, fontWeight: "600" },
  dim: { opacity: 0.5 },
  titleRow: { flexDirection: "row", alignItems: "center", gap: 8, marginTop: 4 },
  titleText: { flexShrink: 1 },
  edit: { fontSize: 20, color: colors.primary },
  input: {
    marginTop: 4,
    fontSize: 20,
    color: colors.text,
    borderWidth: 2,
    borderColor: colors.primary,
    borderRadius: 10,
    paddingHorizontal: 10,
    paddingVertical: 6,
  },
  pair: { flexDirection: "row", gap: 8, marginTop: 8 },
  when: { fontSize: 13, color: colors.weak, marginTop: 4 },
  scroll: { padding: 16, paddingBottom: 32 },
  label: { fontSize: 14, color: colors.sub, fontWeight: "600", marginTop: 18, marginBottom: 2, marginHorizontal: 4 },
  all: { marginTop: 18 },
  // the yellow of 「대화 돌아보기」's boxes (`TalkFixScreen`)
  fix: { backgroundColor: colors.feedback, borderRadius: 14, padding: 12, marginVertical: 4 },
  said: { fontSize: 15, color: colors.weak, textDecorationLine: "line-through", lineHeight: 22 },
  fixText: { fontSize: 20, color: colors.text, lineHeight: 28, marginTop: 2 },
});
