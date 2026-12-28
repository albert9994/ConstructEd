import {AbsoluteFill, useCurrentFrame} from "remotion";
import {Background, BrowserFrame, Camera, Clip} from "../components";
import {color, mono} from "../theme";
import {Scene, rise, track} from "../timing";

// [second, scale, centre x, centre y] in the pixels of clip_crisis.mp4
const CAMERA = [
  [0, 1, 960, 540], [3.9, 1, 960, 540],
  [4.7, 1.45, 960, 520], [6.9, 1.45, 960, 520], // the group chat
  [7.6, 1, 960, 540], [7.9, 1, 960, 540],
  [8.5, 2.2, 200, 140], [9.2, 2.2, 200, 140], // the clock
  [10.0, 1.35, 1420, 620], [12.1, 1.35, 1420, 620], // the two decisions
  [12.9, 1.75, 1440, 340], [15.7, 1.75, 1440, 340], // unread → inspected → flagged
  [16.4, 1.55, 960, 530], [17.6, 1.55, 960, 530], // audit log
  [18.0, 1.2, 1100, 450], [18.6, 1.55, 960, 530], [19.5, 1.55, 960, 530], // rulebook
  [20.0, 1, 960, 540], [20.4, 1, 960, 540],
  [20.9, 1.45, 960, 500], [21.3, 1.45, 960, 500], // the locker
  [22.2, 1.55, 1400, 660], [24.7, 1.55, 1400, 660], // the email
  [25.4, 1, 960, 540], [27.8, 1, 960, 540],
  [30.5, 1.12, 960, 500], // the breach drill
];

export const Crisis: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const [scale, cx, cy] = track(frame, CAMERA);
  const drill = frame / 30 > 27.9;
  const pill = rise(frame, 8);
  return (
    <AbsoluteFill>
      <Background glowA={color.amber} glowB={color.red} />
      <div style={{
        position: "absolute", top: 17, left: 0, right: 0, display: "flex", justifyContent: "center",
        transform: `translateY(${(1 - pill) * -60}px)`,
      }}>
        <div style={{
          display: "flex", alignItems: "center", gap: 14, padding: "9px 24px", borderRadius: 999,
          font: `700 22px "${mono}"`, letterSpacing: 1.2, color: color.text,
          background: "rgba(255,59,82,.13)", border: `1px solid ${color.red}77`,
        }}>
          <span style={{width: 11, height: 11, borderRadius: 6, background: color.red, opacity: 0.45 + 0.55 * Math.abs(Math.sin(frame / 14))}} />
          LIVE INCIDENT · {drill ? "ZERO-HOUR BREACH" : "THE LEAKED CAPSTONE DECK"}
        </div>
      </div>
      <BrowserFrame width={1440} style={{left: 240, top: 78}}>
        <Camera width={1440} scale={scale} cx={cx} cy={cy}>
          <Clip name="crisis" frames={scene.frames} />
        </Camera>
      </BrowserFrame>
    </AbsoluteFill>
  );
};
