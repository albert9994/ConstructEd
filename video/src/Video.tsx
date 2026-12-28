import {AbsoluteFill, Audio, Sequence, interpolate, staticFile, useCurrentFrame} from "remotion";
import {Captions, ProgressBar} from "./components";
import {Crisis} from "./scenes/Crisis";
import {Evaluator} from "./scenes/Evaluator";
import {Hook} from "./scenes/Hook";
import {Host} from "./scenes/Host";
import {Join} from "./scenes/Join";
import {Outro} from "./scenes/Outro";
import {color} from "./theme";
import timeline from "./timeline.json";
import {FPS, OVERLAP, Scene, rise} from "./timing";

const scenes: Record<string, React.FC<{scene: Scene}>> = {
  hook: Hook, join: Join, crisis: Crisis, evaluator: Evaluator, host: Host, outro: Outro,
};

/** The incoming scene dissolves over the outgoing one with a slight slide and settle. */
const Enter: React.FC<{first: boolean; children: React.ReactNode}> = ({first, children}) => {
  const frame = useCurrentFrame();
  const p = first ? 1 : rise(frame, 0, 200);
  const opacity = first ? 1 : interpolate(frame, [0, OVERLAP], [0, 1], {extrapolateRight: "clamp"});
  return (
    <AbsoluteFill style={{opacity, transform: `translateY(${(1 - p) * 26}px) scale(${1.025 - 0.025 * p})`}}>
      {children}
    </AbsoluteFill>
  );
};

export const Video: React.FC = () => {
  const frame = useCurrentFrame();
  const current = [...timeline.scenes].reverse().find((s) => frame >= s.from) ?? timeline.scenes[0];
  return (
    <AbsoluteFill style={{background: color.bg}}>
      <Audio src={staticFile("audio/mix.wav")} />
      {timeline.scenes.map((scene, i) => {
        const Component = scenes[scene.id];
        const tail = i === timeline.scenes.length - 1 ? 0 : OVERLAP;
        return (
          <Sequence key={scene.id} name={scene.id} from={scene.from} durationInFrames={scene.frames + tail}>
            <Enter first={i === 0}><Component scene={scene} /></Enter>
          </Sequence>
        );
      })}
      <Captions captions={current.captions} time={(frame - current.from - current.audioFrom) / FPS} />
      <ProgressBar progress={(frame + 1) / timeline.frames} />
    </AbsoluteFill>
  );
};
