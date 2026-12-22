// Ryan on the first screen: the still picture, and over it the video in which he says the greeting (spec
// home-ryan-video). The picture is always drawn. The video is transparent until its first frame, so its loading leaves
// no hole, and is taken away when it is over. When to show it and when to give up is `flow/ryanClip`; this ties it to
// the player.
import { useEventListener } from "expo";
import { useVideoPlayer, VideoView } from "expo-video";
import { useEffect, useImperativeHandle, useState, type Ref } from "react";
import { AppState, Image, StyleSheet, type StyleProp, type ViewStyle } from "react-native";

import { api } from "../api";
import { createRyanClip, type ClipPhase } from "../flow/ryanClip";
import { RyanFrame } from "./RyanFace";

// leave: stop Ryan at once, before the next screen opens
export type RyanClipHandle = { leave: () => void };

type VideoProps = {
  video: string; // `/home`'s address
  onFallback: () => void; // the video did not come: say the same words as sounds
  ref?: Ref<RyanClipHandle>;
};
type Props = Omit<VideoProps, "video"> & {
  still: string;
  video?: string; // none: the picture alone, and the screen plays the sounds itself
  label: string;
  style?: StyleProp<ViewStyle>;
};

export function RyanClip({ still, video, label, style, onFallback, ref }: Props) {
  // The video that is over. Its player goes with it: one left behind held the screen on after a broken video, and could
  // be started again from outside the app (its media session, a headset's play button).
  const [over, setOver] = useState<string>();
  return (
    <RyanFrame label={label} style={style}>
      <Image source={api.imageSource(still)} style={StyleSheet.absoluteFill} resizeMode="cover" />
      {/* key: one player and one run of the states per video */}
      {video && video !== over && (
        <Talking key={video} video={video} onFallback={onFallback} onOver={() => setOver(video)} ref={ref} />
      )}
    </RyanFrame>
  );
}

function Talking({ video, onFallback, onOver, ref }: VideoProps & { onOver: () => void }) {
  const [phase, setPhase] = useState<ClipPhase>("waiting");
  const player = useVideoPlayer(api.videoSource(video), (p) => {
    p.loop = false;
    p.audioMixingMode = "mixWithOthers"; // like Ryan's sounds: another app's music goes on
    p.keepScreenOnWhilePlaying = false; // on by default, from before the first play; the videos are a few seconds long
  });
  const [clip] = useState(() =>
    createRyanClip({
      play: () => player.play(),
      stop: () => player.pause(),
      fallback: onFallback,
      onPhase: (p) => (p === "still" ? onOver() : setPhase(p)),
    }),
  );

  useEventListener(player, "playToEnd", clip.ended);
  useEventListener(player, "statusChange", ({ status }) => {
    if (status === "error") clip.failed();
  });
  useEffect(() => {
    // Going to the back is leaving: back again, he does not go on by himself. The Mac's answer can also come when the
    // app is already there.
    const sub = AppState.addEventListener("change", (s) => {
      if (s !== "active") clip.leave();
    });
    if (AppState.currentState === "background") clip.leave();
    else clip.start();
    return () => {
      sub.remove();
      clip.dispose(); // `useVideoPlayer` lets the player go, its sound with it
    };
  }, [clip]);
  useImperativeHandle(ref, () => ({ leave: clip.leave }), [clip]);

  return (
    <VideoView
      player={player}
      style={[StyleSheet.absoluteFill, { opacity: phase === "talking" ? 1 : 0 }]}
      surfaceType="textureView" // the default surface ignores the opacity and the round corners
      contentFit="cover"
      nativeControls={false}
      fullscreenOptions={{ enable: false }}
      allowsPictureInPicture={false}
      pointerEvents="none"
      onFirstFrameRender={clip.firstFrame}
    />
  );
}
