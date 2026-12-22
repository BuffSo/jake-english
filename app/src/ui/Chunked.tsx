// A sentence with its key chunk painted, to put inside a parent `Text` (spec key-chunk 4). Only the background is
// painted; the parent's color and weight stay. No chunk, or one not found: the text as it is.
import { StyleSheet, Text } from "react-native";

import { chunkPieces } from "./chunkText";
import { colors } from "./theme";

export function Chunked({
  text,
  chunk,
}: {
  text: string;
  chunk: string | null | undefined;
}) {
  return (
    <>
      {chunkPieces(text, chunk).map((p, i) =>
        p.chunk ? (
          <Text key={i} style={styles.chunk}>
            {p.text}
          </Text>
        ) : (
          p.text
        ),
      )}
    </>
  );
}

const styles = StyleSheet.create({
  chunk: { backgroundColor: colors.chunk },
});
