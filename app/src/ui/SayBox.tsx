// The 「말해 볼 문장」 box under Ryan's bubble in the free talk (spec talk-say-it 3): the sentence he gave me to say, on my
// side. On my turn it looks like the roleplay's 「내 대사」 (my blue, a blue border) with its buttons out: 🔊 (his English
// model), 「읽는 법 보기」 (the three lines in the sentence's place) and ☆; in a past talk opened again also 🎤. Once I
// have spoken it stays in the talk smaller and without the border, and a tap opens its buttons (`sayBoxLook`). No
// interpretation: the meaning is what I asked.
import { Pressable, StyleSheet, Text, View } from "react-native";

import type { SayLine, ThreeLine } from "../api/types";
import { Chunked } from "./Chunked";
import { InRowButton } from "./InRowButton";
import { keepWords } from "./keepWords";
import { sayBoxLook } from "./sayBoxLook";
import { StarButton, StarMark } from "./Star";
import { colors } from "./theme";
import { ThreeLineView } from "./ThreeLine";

type Props = {
  say: SayLine;
  current: boolean; // the box of my turn now: framed, its buttons out
  open: boolean; // a past box a tap opened
  onToggle: () => void;
  three: ThreeLine | "loading" | undefined;
  notesOpen: boolean;
  onNotes: () => void;
  playing: boolean;
  listenOk: boolean; // a 🔊 may play now (my turn); the button only dims otherwise
  onListen: () => void;
  star: { saved: boolean; busy?: boolean; onPress: () => void };
  onPractise?: () => void; // 🎤: follow along from this sentence (spec talk-history 9); none in the live talk
};

export function SayBox({ say, current, open, onToggle, three, notesOpen, onNotes, playing, listenOk, onListen, star, onPractise }: Props) {
  const look = sayBoxLook({ current, open, three, notesOpen, saved: star.saved });
  const body = (
    <>
      <Text style={styles.label}>{keepWords("말해 볼 문장")}</Text>
      {look.notes === "open" && three && three !== "loading" ? (
        <ThreeLineView three={three} bare chunk={say.chunk} text={say.text} />
      ) : (
        <Text style={current ? styles.nowText : styles.pastText}>
          <Chunked text={say.text} chunk={say.chunk} />
          {look.starMark && <Text> </Text>}
          {look.starMark && <StarMark />}
        </Text>
      )}
      {look.notes === "loading" && <Text style={styles.sub}>{keepWords("세 줄을 만들고 있어요…")}</Text>}
      {look.buttons && (
        <View style={styles.links}>
          <InRowButton label="듣기" playing={playing} onPress={onListen} dim={!listenOk} textStyle={styles.link} />
          <Pressable onPress={onNotes} hitSlop={8}>
            <Text style={styles.link}>{look.notes === "closed" ? "읽는 법 보기 ›" : "읽는 법 접기"}</Text>
          </Pressable>
          <StarButton saved={star.saved} onPress={star.onPress} busy={star.busy} />
          {onPractise && <InRowButton label="🎤" onPress={onPractise} textStyle={styles.link} />}
        </View>
      )}
    </>
  );
  return current ? (
    <View style={[styles.bubble, styles.now]}>{body}</View>
  ) : (
    <Pressable onPress={onToggle} style={[styles.bubble, styles.past, open && styles.pastOpen]}>
      {body}
    </Pressable>
  );
}

// the roleplay's bubble, `now` and my past bubble (`user`, `userOpen`), with their text sizes (spec talk-say-it 3)
const styles = StyleSheet.create({
  bubble: { borderRadius: 14, padding: 12, marginVertical: 5, maxWidth: "92%" },
  now: { backgroundColor: colors.user, alignSelf: "flex-end", borderWidth: 2, borderColor: colors.primary },
  past: { backgroundColor: colors.user, alignSelf: "flex-end" },
  pastOpen: { backgroundColor: "#D0EBFF" },
  label: { fontSize: 13, color: colors.primary, fontWeight: "700", marginBottom: 2 },
  nowText: { fontSize: 22, color: colors.text, lineHeight: 30 },
  pastText: { fontSize: 17, color: colors.text, lineHeight: 25 },
  sub: { fontSize: 15, color: colors.sub, marginTop: 4 },
  links: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", rowGap: 12, columnGap: 16, marginTop: 8 },
  link: { fontSize: 15, color: colors.primary, fontWeight: "600" },
});
