import {useCurrentFrame} from "remotion";
import {fade, rise} from "./timing";

/** Kinetic line: words slide up one after another. */
export const Words: React.FC<{text: string; at: number; step?: number; style?: React.CSSProperties}> = ({text, at, step = 4, style}) => {
  const frame = useCurrentFrame();
  return (
    <div style={{display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: "0.26em", ...style}}>
      {text.split(" ").map((word, i) => {
        const p = rise(frame, at + i * step, 14);
        return (
          <span key={i} style={{display: "inline-block", opacity: fade(frame, at + i * step, 6), transform: `translateY(${(1 - p) * 0.55}em)`}}>{word}</span>
        );
      })}
    </div>
  );
};
