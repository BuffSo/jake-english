import { setAudioModeAsync } from "expo-audio";
import { StatusBar } from "expo-status-bar";
import { useEffect, useMemo, useReducer, useState } from "react";
import { AppState, StyleSheet, Text } from "react-native";
import { SafeAreaProvider, SafeAreaView } from "react-native-safe-area-context";

import type { Home } from "./src/api/types";
import { prepareCues } from "./src/audio/cues";
import { SoundQueue } from "./src/audio/player";
import { CONFIGURED } from "./src/config";
import { initial, reduce } from "./src/flow/state";
import { EndScreen } from "./src/screens/EndScreen";
import { HomeScreen } from "./src/screens/HomeScreen";
import { ReviewScreen } from "./src/screens/ReviewScreen";
import { RoleplayScreen } from "./src/screens/RoleplayScreen";
import { SituationScreen } from "./src/screens/SituationScreen";
import { TalkHistoryScreen } from "./src/screens/TalkHistoryScreen";
import { TalkScreen } from "./src/screens/TalkScreen";
import { laterPictures } from "./src/ui/faces";
import { Preload } from "./src/ui/Preload";
import { subtitlePref } from "./src/ui/subtitlePref";
import { ThinkingFaces } from "./src/ui/ThinkingFace";
import { colors } from "./src/ui/theme";
import { updater } from "./src/update";
import { SavedProvider } from "./src/ui/useSaved";

export default function App() {
  const [state, dispatch] = useReducer(reduce, initial);
  const [home, setHome] = useState<Home | null>(null);
  const sounds = useMemo(() => new SoundQueue(), []);
  // the queue goes with this root: the phone can close it and open a new one in the same process (todo 20261108_42).
  // The app does not run under StrictMode: its mount, cleanup, mount in development would close the only queue.
  useEffect(() => () => sounds.close(), [sounds]);

  useEffect(() => {
    setAudioModeAsync({ playsInSilentMode: true, allowsRecording: true }).catch(() => {});
    // the start, end and cancel cues, made once so a tap does not wait for them (spec record-feedback 1)
    prepareCues();
    // the free talk's remembered subtitle choice (spec talk-subtitle-remember); Ryan's first bubble waits for the Mac,
    // so it is read by then, and a bubble that comes sooner is hidden
    void subtitlePref.load();
  }, []);

  // a newer app version on the Mac (spec app-auto-update): asked at every start, and on coming back to the front
  // after 30 minutes. Not in a development build, which the Mac's release would replace.
  useEffect(() => {
    if (__DEV__) return;
    void updater.check();
    const sub = AppState.addEventListener("change", (s) => {
      if (s === "active") updater.onActive();
    });
    return () => sub.remove();
  }, []);

  let screen;
  if (!CONFIGURED) {
    screen = <Text style={styles.msg}>서버 설정이 없어요. app/.env를 채우고 다시 빌드해 주세요.</Text>;
  } else if (state.screen === "home" || (state.screen === "situation" && !home)) {
    screen = (
      <HomeScreen
        sounds={sounds}
        home={home}
        setHome={setHome}
        onRoleplay={() => dispatch({ type: "chooseRoleplay" })}
        onTalk={() => dispatch({ type: "openTalk" })}
        onReview={() => dispatch({ type: "openReview" })}
      />
    );
  } else if (state.screen === "situation" && home) {
    screen = (
      <SituationScreen
        sounds={sounds}
        home={home}
        start={state.situationFrom}
        onCreated={(roleplay, jake, from) => dispatch({ type: "created", roleplay, jake, from })}
        onResume={(resume) => dispatch({ type: "resumed", resume })}
        onBack={() => dispatch({ type: "home" })}
      />
    );
  } else if (state.screen === "past" || state.screen === "talks" || state.screen === "saved") {
    // the three tabs of 「복습하기」: one screen, so switching tabs keeps it (spec review-screens 2, talk-history 1)
    screen = <ReviewScreen tab={state.screen} dispatch={dispatch} />;
  } else if (state.screen === "talkView" && state.talk) {
    // a past free talk opened from 「지난 대화」, keyed by talk so its bubbles and name start afresh (spec talk-history 5)
    screen = <TalkHistoryScreen key={state.talk.id} row={state.talk} sounds={sounds} dispatch={dispatch} />;
  } else if (state.screen === "talk") {
    // the free talk keeps its own flow (`flow/talk.ts`); back, 「끝」 and a talk with nothing said go home
    // Sohee's faces for her chance come from /home, as the thinking faces do (none from an older server)
    screen = <TalkScreen sounds={sounds} sohee={home?.images.sohee} onHome={() => dispatch({ type: "home" })} />;
  } else if (state.screen === "roleplay") {
    // keyed by roleplay: saved practice moves between roleplays, and the screen's notes, Sohee's lines and the
    // models it has played are kept by line number (spec review-practice 7)
    screen = <RoleplayScreen key={state.roleplay?.id} state={state} dispatch={dispatch} sounds={sounds} />;
  } else {
    screen = <EndScreen state={state} dispatch={dispatch} sounds={sounds} />;
  }

  // Android draws the app edge to edge, under the status bar and the phone's bottom bar. Every screen sits inside
  // this one frame, which keeps clear of both, so no screen pads for the bars itself. The screens used to pad only
  // the top, and the three-button bar covered half of 「처음으로」 at the bottom (2026-11-06, phone).
  return (
    <SafeAreaProvider>
      <SafeAreaView style={styles.root}>
        <StatusBar style="dark" />
        {/* the roleplay and end screens get no `home`, but their waits show Ryan's thinking face */}
        <SavedProvider>
          <ThinkingFaces.Provider value={home?.images.thinking ?? null}>{screen}</ThinkingFaces.Provider>
        </SavedProvider>
        {home && <Preload paths={laterPictures(home.images)} />}
      </SafeAreaView>
    </SafeAreaProvider>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.bg },
  msg: { margin: 24, fontSize: 18, color: colors.text },
});
