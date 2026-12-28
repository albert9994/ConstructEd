import {AbsoluteFill, useCurrentFrame} from "remotion";
import {BAR, Background, Clip, Pill} from "../components";
import {color, mono, sans} from "../theme";
import {Scene, cue, fade, rise, track} from "../timing";

const LAYERS = [
  {name: "Structure", detail: "Length, greeting, sign-off, verifiable timestamps", score: "4 / 4", tone: color.cyan, word: "structure"},
  {name: "Key concepts", detail: "Word stems (Snowball) and aliases", score: "16 / 16", tone: color.emerald, word: "key"},
  {name: "Tone traps", detail: "Blame and brush-off phrases cost points", score: "−6", tone: color.amber, word: "tone"},
];

/** The app window: it shows the whole page, then only the debrief panel, then the score. */
const Window: React.FC<{scene: Scene; split: number; end: number}> = ({scene, split, end}) => {
  const frame = useCurrentFrame();
  const t = (s: number) => s; // keyframes are in seconds
  // [second, left, top, width, height, source centre x, source centre y, pixels per source pixel]
  const [left, top, w, h, cx, cy, k] = track(frame, [
    [t(0), 240, 122, 1440, 810, 960, 540, 0.75],
    [split - 0.9, 240, 122, 1440, 810, 960, 540, 0.75],
    [split + 0.1, 996, 150, 864, 786, 1413, 612, 1.09],
    [end - 0.4, 996, 150, 864, 786, 1413, 612, 1.09],
    [end + 0.9, 260, 150, 1400, 786, 1413, 660, 1.8],
  ]);
  return (
    <div style={{
      position: "absolute", left, top: top - BAR, width: w, height: h + BAR, borderRadius: 16, overflow: "hidden",
      background: "#10151f", boxShadow: "0 44px 100px rgba(0,0,0,.66), 0 0 0 1px rgba(148,163,184,.24)",
    }}>
      <div style={{height: BAR, display: "flex", alignItems: "center", padding: "0 18px", gap: 9, background: "#141b27"}}>
        {["#ff5f57", "#febc2e", "#28c840"].map((c) => <span key={c} style={{width: 13, height: 13, borderRadius: 7, background: c}} />)}
        <span style={{marginLeft: 16, font: `500 17px "${mono}"`, color: color.muted}}>constructed.albert-bobic.club</span>
      </div>
      <div style={{position: "relative", width: w, height: h, overflow: "hidden"}}>
        <div style={{position: "absolute", width: 1920, height: 1080, transformOrigin: "0 0", transform: `translate(${w / 2 - cx * k}px, ${h / 2 - cy * k}px) scale(${k})`}}>
          <Clip name="debrief" frames={scene.frames} />
        </div>
      </div>
    </div>
  );
};

export const Evaluator: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const split = cue(scene, "millisecond") / 30;
  const same = cue(scene, "same") - 6;
  const end = same / 30;
  const panel = fade(frame, split * 30 - 6, 14) * (1 - fade(frame, same - 6, 14));
  const ms = cue(scene, "millisecond");
  return (
    <AbsoluteFill>
      <Background glowA={color.cyan} glowB={color.emerald} />
      <div style={{position: "absolute", left: 60, right: 60, top: 26, display: "flex", alignItems: "center", gap: 16}}>
        <span style={{font: `700 42px "${sans}"`, letterSpacing: -0.8, color: color.text, marginRight: "auto"}}>3-Layer Deterministic Evaluator</span>
        <Pill at={ms} tone={color.cyan} style={{fontFamily: mono}}>~0.3 ms median</Pill>
        <Pill at={cue(scene, "runtime") - 6} style={{fontFamily: mono}}>$0 AI grading cost</Pill>
        <Pill at={cue(scene, "three")} tone={color.amber} style={{fontFamily: mono, scale: String(1 + 0.08 * Math.sin(Math.PI * fade(frame, same, 24)))}}>100% deterministic</Pill>
      </div>
      <Window scene={scene} split={split} end={end} />
      <div style={{position: "absolute", left: 60, top: 150, width: 880, height: 786, opacity: panel}}>
        {LAYERS.map((layer, i) => {
          const at = cue(scene, layer.word) - 4;
          const next = i < 2 ? cue(scene, LAYERS[i + 1].word) - 4 : same;
          const lit = fade(frame, at, 9);
          const focus = lit * (1 - 0.55 * fade(frame, next, 9));
          const enter = rise(frame, split * 30 + i * 5);
          const link = fade(frame, next - 14, 14);
          return (
            <div key={layer.name} style={{position: "absolute", left: 0, right: 0, top: i * 270, transform: `translateX(${(1 - enter) * -90}px)`}}>
              <div style={{
                height: 206, borderRadius: 22, padding: "0 38px", display: "flex", alignItems: "center", gap: 32,
                background: `linear-gradient(90deg, ${layer.tone}${focus > 0.6 ? "22" : "0c"}, ${color.surface})`,
                border: `2px solid ${lit > 0.5 ? layer.tone : "rgba(148,163,184,.2)"}`,
                boxShadow: `0 0 ${60 * focus}px ${layer.tone}55, 0 24px 50px rgba(0,0,0,.4)`,
                transform: `scale(${1 + 0.025 * focus})`,
              }}>
                <div style={{
                  width: 84, height: 84, borderRadius: 20, display: "grid", placeItems: "center", flex: "none",
                  font: `700 38px "${mono}"`, color: lit > 0.5 ? "#05080e" : color.muted,
                  background: lit > 0.5 ? layer.tone : color.raised,
                }}>{i + 1}</div>
                <div style={{flex: 1}}>
                  <div style={{font: `700 40px "${sans}"`, color: color.text}}>Layer {i + 1}: {layer.name}</div>
                  <div style={{font: `400 27px/1.35 "${sans}"`, color: color.muted, marginTop: 8}}>{layer.detail}</div>
                </div>
                <div style={{font: `700 36px "${mono}"`, color: layer.tone, opacity: fade(frame, at + 12), whiteSpace: "nowrap"}}>{layer.score}</div>
              </div>
              {i < 2 && (
                <svg width="120" height="64" style={{position: "absolute", left: 20, top: 206}}>
                  <line x1="60" y1="2" x2="60" y2="62" stroke="rgba(148,163,184,.25)" strokeWidth="4" />
                  <line x1="60" y1="2" x2="60" y2={2 + 60 * link} stroke={layer.tone} strokeWidth="4" />
                  {link > 0 && link < 1 && <circle cx="60" cy={2 + 60 * link} r="7" fill={layer.tone} />}
                </svg>
              )}
            </div>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
