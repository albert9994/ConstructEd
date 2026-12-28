import {AbsoluteFill, interpolate, random, useCurrentFrame} from "remotion";

/** Cracks spreading from (x, y), then a short white flash: the glass breaking. */
export const Crack: React.FC<{at: number; x: number; y: number; reach?: number}> = ({at, x, y, reach = 1100}) => {
  const frame = useCurrentFrame();
  if (frame < at) return null;
  const grow = interpolate(frame, [at, at + 9], [0, 1], {extrapolateRight: "clamp"});
  const linger = interpolate(frame, [at + 12, at + 62], [0.85, 0], {extrapolateLeft: "clamp", extrapolateRight: "clamp"});
  const flash = interpolate(frame, [at, at + 2, at + 14], [0, 0.55, 0], {extrapolateRight: "clamp"});
  const rays = Array.from({length: 17}, (_, i) => {
    const angle = (i / 17) * Math.PI * 2 + random(`a${i}`) * 0.3;
    const points = [0, 0.14, 0.34, 0.62, 1].map((step, k) => {
      const a = angle + (random(`j${i}-${k}`) - 0.5) * 0.2;
      const r = step * reach * (0.65 + random(`l${i}`) * 0.5);
      return [x + Math.cos(a) * r, y + Math.sin(a) * r];
    });
    return points;
  });
  const path = (points: number[][]) => points.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" ");
  return (
    <AbsoluteFill>
      <svg width="1920" height="1080" style={{opacity: linger}}>
        {rays.map((points, i) => (
          <path key={i} d={path(points)} fill="none" stroke="#cfefff" strokeWidth={i % 3 ? 1.4 : 2.6} pathLength={1} strokeDasharray="1 1" strokeDashoffset={1 - grow} />
        ))}
        {[1, 2].map((ring) => (
          <path key={ring} d={path([...rays.map((r) => r[ring]), rays[0][ring]])} fill="none" stroke="#cfefff" strokeWidth={1.2} opacity={grow * 0.8} />
        ))}
      </svg>
      <AbsoluteFill style={{background: `radial-gradient(900px 700px at ${x}px ${y}px, #fff, transparent 75%)`, opacity: flash}} />
    </AbsoluteFill>
  );
};
