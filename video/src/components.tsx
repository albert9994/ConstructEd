import {AbsoluteFill, Freeze, Img, OffthreadVideo, staticFile, useCurrentFrame} from "remotion";
import {color, mono, sans} from "./theme";
import {fade, rise} from "./timing";

/** Obsidian, a slowly drifting grid and two soft lights. */
export const Background: React.FC<{glowA?: string; glowB?: string}> = ({glowA = color.cyan, glowB = color.amber}) => {
  const frame = useCurrentFrame();
  const drift = (frame * 0.35) % 72;
  const x = 22 + Math.sin(frame / 140) * 8;
  const y = 70 + Math.cos(frame / 170) * 8;
  return (
    <AbsoluteFill style={{background: color.bg}}>
      <AbsoluteFill style={{
        backgroundImage: "linear-gradient(rgba(148,163,184,.055) 1px, transparent 1px), linear-gradient(90deg, rgba(148,163,184,.055) 1px, transparent 1px)",
        backgroundSize: "72px 72px", backgroundPosition: `${drift}px ${drift}px`,
      }} />
      <AbsoluteFill style={{
        background: `radial-gradient(900px 640px at ${x}% ${y}%, ${glowA}22, transparent 70%), radial-gradient(820px 560px at ${100 - x}% ${100 - y}%, ${glowB}1c, transparent 70%)`,
      }} />
    </AbsoluteFill>
  );
};

/** A recorded clip that holds its last frame while the next scene dissolves in. */
export const Clip: React.FC<{name: string; frames: number; style?: React.CSSProperties}> = ({name, frames, style}) => {
  const frame = useCurrentFrame();
  return (
    <Freeze frame={Math.min(frame, frames - 2)}>
      <OffthreadVideo muted src={staticFile(`clips/clip_${name}.mp4`)} style={{display: "block", width: "100%", height: "100%", ...style}} />
    </Freeze>
  );
};

export const BAR = 44;

export const BrowserFrame: React.FC<{width: number; children: React.ReactNode; style?: React.CSSProperties}> = ({width, children, style}) => (
  <div style={{
    position: "absolute", width, height: (width * 9) / 16 + BAR, borderRadius: 16, overflow: "hidden",
    background: "#10151f", boxShadow: "0 44px 100px rgba(0,0,0,.66), 0 0 0 1px rgba(148,163,184,.24)", ...style,
  }}>
    <div style={{height: BAR, display: "flex", alignItems: "center", padding: "0 18px", gap: 9, background: "#141b27"}}>
      {["#ff5f57", "#febc2e", "#28c840"].map((c) => <span key={c} style={{width: 13, height: 13, borderRadius: 7, background: c}} />)}
      <div style={{
        margin: "0 auto", transform: "translateX(-33px)", font: `500 17px "${mono}"`, color: color.muted,
        background: "#0b1019", padding: "5px 26px", borderRadius: 8,
      }}>constructed.albert-bobic.club</div>
    </div>
    <div style={{position: "relative", width, height: (width * 9) / 16, overflow: "hidden"}}>{children}</div>
  </div>
);

/** Camera on a 16:9 recording: centre (cx, cy) in source pixels, enlarged by `scale`. */
export const Camera: React.FC<{width: number; scale: number; cx: number; cy: number; children: React.ReactNode}> = ({width, scale, cx, cy, children}) => {
  const k = width / 1920;
  const clamp = (v: number, size: number) => Math.max(size / (2 * scale), Math.min(size - size / (2 * scale), v));
  const x = clamp(cx, 1920);
  const y = clamp(cy, 1080);
  return (
    <div style={{
      width: 1920, height: 1080, transformOrigin: "0 0",
      transform: `scale(${k}) translate(${960 - x * scale}px, ${540 - y * scale}px) scale(${scale})`,
    }}>{children}</div>
  );
};

export const PhoneFrame: React.FC<{height: number; children: React.ReactNode; style?: React.CSSProperties}> = ({height, children, style}) => {
  const bezel = 13;
  const screenH = height - bezel * 2;
  const screenW = (screenH * 390) / 844;
  return (
    <div style={{
      position: "absolute", width: screenW + bezel * 2, height, borderRadius: 62, padding: bezel, boxSizing: "border-box",
      background: "linear-gradient(155deg, #3a4356, #141925 30%, #0c1018 70%, #2a3344)",
      boxShadow: "0 50px 100px rgba(0,0,0,.7), 0 0 0 1px rgba(148,163,184,.3)", ...style,
    }}>
      <div style={{width: screenW, height: screenH, borderRadius: 50, overflow: "hidden", background: "#000"}}>{children}</div>
    </div>
  );
};

export const Pill: React.FC<{at: number; children: React.ReactNode; tone?: string; style?: React.CSSProperties}> = ({at, children, tone = color.emerald, style}) => {
  const frame = useCurrentFrame();
  const p = rise(frame, at);
  return (
    <div style={{
      display: "inline-flex", alignItems: "center", gap: 12, padding: "11px 22px", borderRadius: 999,
      border: `1px solid ${tone}66`, background: `${tone}14`, color: color.text, font: `600 26px "${sans}"`,
      whiteSpace: "nowrap", opacity: fade(frame, at), transform: `translateY(${(1 - p) * 18}px)`, ...style,
    }}>
      <span style={{width: 10, height: 10, borderRadius: 5, background: tone, boxShadow: `0 0 14px ${tone}`}} />
      {children}
    </div>
  );
};

export const Logo: React.FC<{width: number; style?: React.CSSProperties}> = ({width, style}) => (
  <Img src={staticFile("brand/logo.png")} style={{width, height: (width * 396) / 474, ...style}} />
);

export const Captions: React.FC<{captions: {text: string; s: number; e: number}[]; time: number}> = ({captions, time}) => {
  const active = captions.find((c) => time >= c.s && time < c.e);
  if (!active) return null;
  return (
    <AbsoluteFill style={{justifyContent: "flex-end", alignItems: "center", paddingBottom: 30}}>
      <div style={{
        maxWidth: 1340, textAlign: "center", textWrap: "balance", font: `600 34px/1.35 "${sans}"`, color: "#fff",
        padding: "11px 28px", borderRadius: 18, background: "rgba(5,8,14,.82)", border: "1px solid rgba(255,255,255,.12)",
        backdropFilter: "blur(12px)", opacity: Math.min(1, (time - active.s) / 0.12),
      }}>{active.text}</div>
    </AbsoluteFill>
  );
};

export const ProgressBar: React.FC<{progress: number}> = ({progress}) => (
  <div style={{
    position: "absolute", left: 0, bottom: 0, height: 3, width: `${progress * 100}%`,
    background: `linear-gradient(90deg, ${color.cyan}, ${color.emerald})`, boxShadow: `0 0 10px ${color.cyan}99`,
  }} />
);
