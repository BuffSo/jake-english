// The new-version band at the top of the first screen (spec app-auto-update 「띠」, draft A). Only HomeScreen draws
// it, so it never covers a practice. The words and when it shows come from `bandFor` (update/logic.ts).
import { Pressable, StyleSheet, Text, View } from "react-native";

import { updater, useUpdatePhase } from "../update";
import { type Band, bandFor } from "../update/logic";
import { colors } from "./theme";

const LABEL: Record<NonNullable<Band["action"]>, string> = { download: "받기", install: "설치", retry: "다시 시도" };

function act(action: NonNullable<Band["action"]>) {
  if (action === "install") void updater.install();
  else void updater.download(); // 「받기」 and 「다시 시도」
}

export function UpdateBand() {
  const band = bandFor(useUpdatePhase());
  if (!band) return null;
  const { action } = band;
  return (
    <View style={styles.band}>
      <View style={styles.words}>
        <Text style={styles.title}>{band.title}</Text>
        {band.sub !== "" && <Text style={styles.sub}>{band.sub}</Text>}
      </View>
      {action && (
        <Pressable onPress={() => act(action)} style={styles.button} accessibilityRole="button" hitSlop={6}>
          <Text style={styles.buttonText}>{LABEL[action]}</Text>
        </Pressable>
      )}
      {band.closable && (
        <Pressable
          onPress={() => void updater.later()}
          style={styles.close}
          accessibilityRole="button"
          accessibilityLabel="닫기"
          hitSlop={10}
        >
          <Text style={styles.closeText}>✕</Text>
        </Pressable>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  band: {
    flexDirection: "row",
    alignItems: "center",
    backgroundColor: colors.user,
    borderColor: colors.voiceLine,
    borderWidth: 1,
    borderRadius: 12,
    paddingVertical: 9,
    paddingHorizontal: 11,
    marginBottom: 10,
  },
  words: { flex: 1, marginRight: 8 },
  title: { fontSize: 14, fontWeight: "700", color: colors.text, lineHeight: 19 },
  sub: { fontSize: 12, color: colors.sub, lineHeight: 16, marginTop: 1 },
  button: { backgroundColor: colors.primary, borderRadius: 8, paddingVertical: 6, paddingHorizontal: 11 },
  buttonText: { color: colors.onColor, fontSize: 14, fontWeight: "700" },
  close: { marginLeft: 6, paddingHorizontal: 3 },
  closeText: { color: colors.weak, fontSize: 18 },
});
