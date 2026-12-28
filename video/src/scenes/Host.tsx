import {AbsoluteFill, useCurrentFrame} from "remotion";
import {Background, BrowserFrame, Camera, Clip} from "../components";
import {color, mono, sans} from "../theme";
import {Scene, cue, fade, rise, track} from "../timing";

export const Host: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const shrink = cue(scene, "everything") / 30;
  // [second, left, top, width]
  const [left, top, width] = track(frame, [
    [0, 240, 100, 1440], [shrink - 0.2, 240, 100, 1440], [shrink + 0.8, 56, 200, 1140],
  ]);
  const [scale, cx, cy] = track(frame, [
    [0, 1, 960, 540], [6.3, 1, 960, 540],
    [7.0, 1.25, 960, 760], [8.2, 1.25, 960, 760], // where the room gets stuck
    [8.9, 1.25, 960, 420], [11.6, 1.25, 960, 420], // the walkie-talkie
    [12.4, 1, 960, 540], [31, 1.06, 960, 520],
  ]);
  const cards = [
    {title: "Self-Hosted Single Machine", detail: "One process, your own server", at: cue(scene, "self-hosted") - 4, tone: color.amber},
    {title: "FastAPI + SQLite WAL", detail: "Small stack, live sessions", at: cue(scene, "fastapi") + 6, tone: color.cyan},
    {title: "Zero External CDNs", detail: "Fonts, icons and scripts ship with the app", at: cue(scene, "zero") - 4, tone: color.emerald},
    {title: "101 Automated Tests", detail: "Plus browser checks on phone and desktop", at: cue(scene, "backed") + 4, tone: color.cyan},
  ];
  return (
    <AbsoluteFill>
      <Background glowA={color.cyan} glowB={color.amber} />
      <div style={{position: "absolute", left: 0, right: 0, top: 18, textAlign: "center", font: `700 40px "${sans}"`, letterSpacing: -0.6, color: color.text, opacity: fade(frame, 6)}}>
        Facilitator Control Room
      </div>
      <BrowserFrame width={width} style={{left, top}}>
        <Camera width={width} scale={scale} cx={cx} cy={cy}>
          <Clip name="host" frames={scene.frames} />
        </Camera>
      </BrowserFrame>
      {cards.map((card, i) => {
        const p = rise(frame, card.at);
        return (
          <div key={card.title} style={{
            position: "absolute", left: 1236, width: 628, top: 154 + i * 190, height: 166, boxSizing: "border-box",
            borderRadius: 20, padding: "0 34px", display: "flex", flexDirection: "column", justifyContent: "center",
            background: `linear-gradient(100deg, ${card.tone}18, ${color.surface} 60%)`, border: `1px solid ${card.tone}66`,
            boxShadow: "0 24px 50px rgba(0,0,0,.45)", opacity: fade(frame, card.at), transform: `translateX(${(1 - p) * 120}px)`,
          }}>
            <div style={{font: `700 33px "${mono}"`, color: color.text, letterSpacing: -0.6}}>{card.title}</div>
            <div style={{font: `400 25px "${sans}"`, color: color.muted, marginTop: 10}}>{card.detail}</div>
          </div>
        );
      })}
    </AbsoluteFill>
  );
};
