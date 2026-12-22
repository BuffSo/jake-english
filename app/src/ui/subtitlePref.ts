// The free talk's remembered subtitle choice (spec talk-subtitle-remember 6), in a small file in the app's document
// folder: the cache folder can be emptied by the phone. Removing the app removes it, though Android's backup
// (`allowBackup`, on by default) may bring it back with a reinstall; clearing the app's data starts it hidden again.
// `App.tsx` loads it once at start; `useTalkBubbles` reads it when a Ryan bubble appears and sets it on a tap.
import { File, Paths } from "expo-file-system";

import { createSubtitlePref, SUBTITLE_FILE } from "../flow/subtitles";

const file = () => new File(Paths.document, SUBTITLE_FILE);

export const subtitlePref = createSubtitlePref({
  read: async () => {
    const f = file();
    return f.exists ? await f.text() : null;
  },
  write: (text) => file().write(text),
});
