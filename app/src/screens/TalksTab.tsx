// 「지난 대화」 tab of 「복습하기」: one card per free talk I said something in, newest first (spec
// docs/superpowers/specs/2026-12-22-talk-history-design.md 2). Each card has the talk's name on one line and, under it,
// when it started and how many times I spoke. Laid out like 「지난 상황」 (`PastTab`), and for the same reason the list
// is loaded by `ReviewScreen`, once while 「복습하기」 is open.
import type { Dispatch } from "react";
import { ScrollView, StyleSheet, Text } from "react-native";

import type { TalkRow } from "../api/types";
import type { Action } from "../flow/state";
import { rowTitle, rowWhen } from "../flow/talkHistory";
import { Button } from "../ui/Button";
import { ListCard } from "../ui/ListCard";
import { colors } from "../ui/theme";
import { ErrorText, styles as common, Waiting } from "./common";

type Props = { items: TalkRow[] | null; error: string | null; onRetry: () => void; dispatch: Dispatch<Action> };

export function TalksTab({ items, error, onRetry, dispatch }: Props) {
  return (
    <ScrollView contentContainerStyle={styles.scroll}>
      {items === null && !error && <Waiting who="ryan" text="지난 대화를 불러오고 있어요" />}
      {items?.length === 0 && <Text style={[common.sub, styles.empty]}>아직 한 자유 대화가 없어요</Text>}
      {!!items?.length && <Text style={styles.note}>최근에 한 것부터</Text>}
      {items?.map((row) => (
        <ListCard key={row.id} onPress={() => dispatch({ type: "openTalkRun", row })}>
          {/* a long name is cut with …, so every card is two lines high */}
          <Text style={styles.title} numberOfLines={1}>
            {rowTitle(row)}
          </Text>
          <Text style={styles.when}>{rowWhen(row)}</Text>
        </ListCard>
      ))}
      {error && (
        <>
          <ErrorText text={error} />
          <Button label="다시 시도" onPress={onRetry} />
        </>
      )}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  scroll: { paddingHorizontal: 16, paddingTop: 12, paddingBottom: 16 },
  note: { fontSize: 13, color: colors.weak, marginBottom: 6 },
  title: { fontSize: 17, fontWeight: "600", color: colors.text, lineHeight: 24 },
  when: { fontSize: 13, color: colors.weak, marginTop: 2 },
  empty: { marginTop: 24, textAlign: "center" },
});
