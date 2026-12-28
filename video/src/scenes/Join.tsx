import {AbsoluteFill, useCurrentFrame} from "remotion";
import {Background, BrowserFrame, Clip, PhoneFrame, Pill} from "../components";
import {color, sans} from "../theme";
import {Scene, cue, rise} from "../timing";

export const Join: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const laptop = rise(frame, 4, 200);
  const phone = rise(frame, cue(scene, "scan") - 30, 16);
  return (
    <AbsoluteFill>
      <Background glowA={color.emerald} glowB={color.cyan} />
      <div style={{position: "absolute", left: 60, top: 30, display: "flex", alignItems: "center", gap: 26}}>
        <span style={{font: `700 44px "${sans}"`, color: color.text, letterSpacing: -0.8, marginRight: 14}}>Join in seconds</span>
        <Pill at={cue(scene, "emails")}>No email</Pill>
        <Pill at={cue(scene, "passwords")}>No password</Pill>
        <Pill at={cue(scene, "instant")} tone={color.amber}>1-Click Demo</Pill>
      </div>
      <BrowserFrame width={1330} style={{left: 60, top: 124, transform: `translateY(${(1 - laptop) * 60}px)`}}>
        <Clip name="landing" frames={scene.frames} />
      </BrowserFrame>
      <PhoneFrame height={848} style={{right: 62, top: 92, transform: `translateX(${(1 - phone) * 560}px) rotate(${(1 - phone) * 5}deg)`}}>
        <Clip name="mobile" frames={scene.frames} />
      </PhoneFrame>
    </AbsoluteFill>
  );
};
