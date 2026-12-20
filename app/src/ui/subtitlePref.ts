// The free talk's remembered subtitle choice (spec talk-subtitle-remember 6), in a small file in the app's document
// folder: the cache folder can be emptied by the phone. Removing the app removes it, and the talk starts hidden again.
// `App.tsx` loads it once at start; `TalkScreen` reads it when a Ryan bubble appears and sets it on a tap.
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
