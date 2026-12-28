import {Easing, interpolate, spring} from "remotion";
import timeline from "./timeline.json";

export type Scene = (typeof timeline.scenes)[number];
export const FPS = timeline.fps;
export const OVERLAP = 15; // frames of cross-dissolve between scenes

const clean = (s: string) => s.toLowerCase().replace(/[^a-z0-9]/g, "");

/** Frame (inside the scene) on which the narrator says `word`. */
export const cue = (scene: Scene, word: string, occurrence = 1): number => {
  const hits = scene.words.filter((w) => clean(w.w).startsWith(clean(word)));
  if (!hits[occurrence - 1]) {
    throw new Error(`cue "${word}" #${occurrence} not found in scene ${scene.id}`);
  }
  return Math.round(scene.audioFrom + hits[occurrence - 1].s * FPS);
};

export const sec = (s: number) => Math.round(s * FPS);

/** 0→1 spring that starts at `from`. */
export const rise = (frame: number, from: number, damping = 18) =>
  spring({frame: frame - from, fps: FPS, config: {damping, mass: 0.8}});

export const fade = (frame: number, from: number, length = 10) =>
  interpolate(frame, [from, from + length], [0, 1], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});

/** Eased path through keyframes of [second, ...values]. */
export const track = (frame: number, keys: number[][]): number[] => {
  const t = frame / FPS;
  if (t <= keys[0][0]) return keys[0].slice(1);
  for (let i = 1; i < keys.length; i++) {
    if (t <= keys[i][0]) {
      const p = interpolate(t, [keys[i - 1][0], keys[i][0]], [0, 1], {easing: Easing.inOut(Easing.cubic)});
      return keys[i].slice(1).map((v, k) => keys[i - 1][k + 1] + (v - keys[i - 1][k + 1]) * p);
    }
  }
  return keys[keys.length - 1].slice(1);
};
