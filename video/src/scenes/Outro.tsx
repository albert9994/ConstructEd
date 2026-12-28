import QRCode from "qrcode";
import {AbsoluteFill, useCurrentFrame} from "remotion";
import {Background, Logo} from "../components";
import {Crack} from "../glass";
import {color, mono, sans} from "../theme";
import {Scene, cue, fade, rise} from "../timing";
import {Words} from "../words";

export const LIVE_URL = "https://constructed.albert-bobic.club";

/** Generated here, from the address itself: dark modules on white with the standard quiet zone. */
const QR: React.FC<{size: number}> = ({size}) => {
  const {modules} = QRCode.create(LIVE_URL, {errorCorrectionLevel: "M"});
  const n = modules.size;
  let path = "";
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) {
      if (modules.data[y * n + x]) path += `M${x + 4} ${y + 4}h1v1h-1z`;
    }
  }
  return (
    <svg width={size} height={size} viewBox={`0 0 ${n + 8} ${n + 8}`} shapeRendering="crispEdges">
      <rect width={n + 8} height={n + 8} fill="#fff" />
      <path d={path} fill="#05080e" />
    </svg>
  );
};

export const Outro: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const card = cue(scene, "try") - 8;
  const first = 1 - fade(frame, card - 8, 10);
  const p = rise(frame, card, 16);
  const q = rise(frame, card + 8, 16);
  return (
    <AbsoluteFill>
      <Background glowA={color.amber} glowB={color.cyan} />
      {first > 0 && (
        <AbsoluteFill style={{justifyContent: "center", padding: "0 150px 90px", opacity: first, textAlign: "center"}}>
          <Words text="Don’t just quiz people." at={cue(scene, "don't")} style={{font: `700 92px/1.2 "${sans}"`, letterSpacing: -2, color: color.muted}} />
          <Words text="Let them practice the moment that counts." at={cue(scene, "let")} style={{font: `700 104px/1.18 "${sans}"`, letterSpacing: -2.6, color: color.text, marginTop: 34}} />
        </AbsoluteFill>
      )}
      {frame >= card && (
        <>
          <div style={{position: "absolute", left: 110, top: 74, width: 1080, opacity: fade(frame, card), transform: `translateY(${(1 - p) * 46}px)`}}>
            <Logo width={290} />
            <div style={{font: `700 128px/1.1 "${sans}"`, letterSpacing: -4, color: color.text, marginTop: 10}}>Breakglass</div>
            <div style={{font: `600 48px "${sans}"`, color: color.amber, marginTop: 6}}>In case of emergency, break glass.</div>
            <div style={{display: "inline-block", marginTop: 46, padding: "22px 36px", borderRadius: 18, font: `700 46px "${mono}"`, letterSpacing: -1, color: color.text, background: "rgba(56,214,245,.11)", border: `2px solid ${color.cyan}`, boxShadow: `0 0 46px rgba(56,214,245,.28)`}}>
              constructed.albert-bobic.club
            </div>
            <div style={{font: `400 32px "${sans}"`, color: color.muted, marginTop: 46}}>Built by Albert Bobic &amp; Diana Nache</div>
          </div>
          <div style={{position: "absolute", right: 130, top: 170, padding: 26, borderRadius: 30, background: "#fff", textAlign: "center", boxShadow: "0 50px 110px rgba(0,0,0,.65)", opacity: fade(frame, card + 8), transform: `scale(${0.82 + 0.18 * q})`}}>
            <QR size={520} />
            <div style={{font: `700 38px "${sans}"`, color: "#070b12", marginTop: 8}}>Scan to play</div>
          </div>
          <Crack at={card + 2} x={255} y={195} reach={520} />
        </>
      )}
    </AbsoluteFill>
  );
};
