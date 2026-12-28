import {AbsoluteFill, Sequence, useCurrentFrame} from "remotion";
import {Background, BrowserFrame, Clip, Logo} from "../components";
import {Crack} from "../glass";
import {color, mono, sans} from "../theme";
import {Scene, cue, fade, rise} from "../timing";
import {Words} from "../words";

const card: React.CSSProperties = {
  position: "absolute", boxSizing: "border-box", borderRadius: 22, background: color.surface,
  border: `1px solid ${color.line}`, boxShadow: "0 40px 90px rgba(0,0,0,.55)",
};

/** A window of time: fades in at `from`, out before `to`. */
const Beat: React.FC<{from: number; to: number; children: React.ReactNode}> = ({from, to, children}) => {
  const frame = useCurrentFrame();
  const opacity = fade(frame, from, 9) * (1 - fade(frame, to - 9, 9));
  if (opacity <= 0) return null;
  return <AbsoluteFill style={{opacity, transform: `scale(${1 + Math.max(0, frame - from) * 0.00012})`}}>{children}</AbsoluteFill>;
};

const Quiz: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const enter = rise(frame, 0);
  const pick = cue(scene, "multiple") + 8;
  const forget = cue(scene, "forget");
  const gone = fade(frame, forget - 4, 24);
  const options = ["Reply to everyone immediately", "Report it and verify the sender", "Ignore it and carry on", "Forward it to a friend"];
  return (
    <div style={{...card, left: 460, top: 160, width: 1000, padding: "50px 56px", transform: `translateY(${(1 - enter) * 50 + gone * 46}px) rotate(${gone * 2.2}deg)`, filter: `grayscale(${gone}) blur(${gone * 5}px)`, opacity: 1 - gone * 0.5}}>
      <div style={{font: `500 24px "${mono}"`, color: color.muted}}>Question 7 of 10</div>
      <div style={{font: `700 40px/1.3 "${sans}"`, color: color.text, margin: "14px 0 30px"}}>A suspicious email lands in your inbox. What do you do?</div>
      {options.map((text, i) => {
        const chosen = i === 1 && frame >= pick;
        return (
          <div key={text} style={{display: "flex", alignItems: "center", gap: 20, padding: "19px 24px", marginBottom: 14, borderRadius: 14, font: `400 29px "${sans}"`, color: color.text, border: `2px solid ${chosen ? color.emerald : color.line}`, background: chosen ? "rgba(46,230,160,.13)" : color.raised}}>
            <span style={{width: 28, height: 28, borderRadius: 14, border: `3px solid ${chosen ? color.emerald : "#4b566b"}`, background: chosen ? color.emerald : "transparent"}} />
            {text}
          </div>
        );
      })}
    </div>
  );
};

const Inbox: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const messages = [
    {who: "Drive · shared folder", when: "09:41", text: "Anyone with the link can now view “Capstone”", tone: color.amber, at: cue(scene, "real")},
    {who: "Sam · #capstone-team", when: "09:46", text: "Maya leaked our folder!! Tell Prof. Lin it was her.", tone: color.red, at: cue(scene, "inbox") - 4},
    {who: "Maya · #capstone-team", when: "09:47", text: "I never touched sharing. Check the audit log!", tone: color.cyan, at: cue(scene, "conflicting") - 2},
    {who: "Prof. Lin · direct message", when: "09:48", text: "I need one honest team response before 10:00.", tone: color.amber, at: cue(scene, "facts")},
  ];
  const clock = cue(scene, "ticking") - 20;
  const left = Math.max(0, 600 - Math.floor(Math.max(0, frame - clock) / 6));
  const time = `${String(Math.floor(left / 60)).padStart(2, "0")}:${String(left % 60).padStart(2, "0")}`;
  return (
    <>
      {messages.map((m, i) => {
        const p = rise(frame, m.at, 14);
        return (
          <div key={m.who} style={{...card, left: 150 + (i % 2) * 70, top: 130 + i * 192, width: 900, height: 164, padding: "26px 34px", borderLeft: `6px solid ${m.tone}`, opacity: fade(frame, m.at, 6), transform: `translateX(${(1 - p) * -130}px)`}}>
            <div style={{display: "flex", justifyContent: "space-between", font: `500 23px "${mono}"`, color: color.muted}}><span>{m.who}</span><span>{m.when}</span></div>
            <div style={{font: `600 31px "${sans}"`, color: color.text, marginTop: 20}}>{m.text}</div>
          </div>
        );
      })}
      <div style={{position: "absolute", right: 130, top: 330, width: 600, textAlign: "center", opacity: fade(frame, clock, 8)}}>
        <div style={{font: `700 190px/1 "${mono}"`, color: color.red, textShadow: `0 0 ${34 + 24 * Math.abs(Math.sin(frame / 9))}px rgba(255,59,82,.55)`}}>{time}</div>
        <div style={{font: `600 32px "${sans}"`, color: color.muted, marginTop: 18}}>until you present</div>
      </div>
    </>
  );
};

const RawPrompt: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const runs = [
    {score: 17, at: cue(scene, "prompt"), note: "“Good ownership.”"},
    {score: 11, at: cue(scene, "scores"), note: "“Too defensive?”"},
    {score: 15, at: cue(scene, "drift"), note: "“Mostly fine.”"},
  ];
  const doubt = cue(scene, "proof");
  return (
    <>
      <div style={{...card, left: 130, top: 190, width: 820, height: 640, padding: "44px 50px"}}>
        <div style={{font: `500 24px "${mono}"`, color: color.muted}}>One written answer, pasted into a raw AI prompt</div>
        <div style={{font: `400 34px/1.65 "${mono}"`, color: color.text, marginTop: 36}}>
          Dear Prof. Lin, the audit log shows only our practice rubric was visible. Access was revoked at 09:44 and Final_Deck_v4 is ready. Kind regards, Capstone Team
        </div>
        <div style={{position: "absolute", left: 50, bottom: 40, font: `600 28px "${sans}"`, color: color.amber}}>“Grade this out of 20.”</div>
      </div>
      {runs.map((run, i) => {
        const p = rise(frame, run.at - 3, 13);
        return (
          <div key={i} style={{...card, left: 1030, top: 190 + i * 182, width: 760, height: 160, padding: "0 44px", display: "flex", alignItems: "center", gap: 36, opacity: fade(frame, run.at - 3, 6), transform: `translateX(${(1 - p) * 120}px)`}}>
            <span style={{font: `500 26px "${mono}"`, color: color.muted, width: 110}}>Run {i + 1}</span>
            <span style={{font: `700 70px "${mono}"`, color: i === 1 ? color.red : color.amber, width: 190}}>{run.score}<span style={{fontSize: 32, color: color.muted}}>/20</span></span>
            <span style={{font: `400 30px "${sans}"`, color: color.text}}>{run.note}</span>
          </div>
        );
      })}
      <div style={{position: "absolute", left: 1030, top: 748, width: 760, font: `600 34px "${sans}"`, color: color.red, opacity: fade(frame, doubt - 6)}}>Same answer. Which score is true?</div>
      <div style={{position: "absolute", left: 1030, top: 802, font: `400 20px "${sans}"`, color: color.muted, opacity: fade(frame, doubt - 6)}}>Illustrative scores</div>
    </>
  );
};

const Reveal: React.FC<{scene: Scene}> = ({scene}) => {
  const frame = useCurrentFrame();
  const hit = cue(scene, "breakglass") - 3;
  const preview = cue(scene, "crisis") - 6;
  const logo = rise(frame, hit + 1, 11);
  const up = rise(frame, preview, 200);
  const mix = (a: number, b: number) => a + (b - a) * up;
  const rise3d = rise(frame, preview + 4, 22);
  const logoWidth = mix(430, 224);
  const start = cue(scene, "so") - 4;
  const pane = rise(frame, start, 20);
  const broken = fade(frame, hit, 10);
  const sealed = 1 - fade(frame, hit, 3);
  return (
    <>
      <Crack at={hit} x={960} y={300} />
      {/* the emergency box: the logo waits behind the glass until the narrator names it */}
      {broken < 1 && (
        <div style={{
          position: "absolute", left: 610, top: 100, width: 700, height: 520, borderRadius: 34, opacity: pane * (1 - broken),
          transform: `scale(${0.92 + 0.08 * pane + 0.16 * broken})`, border: `3px solid ${color.red}aa`,
          background: "linear-gradient(128deg, rgba(207,239,255,.13), rgba(207,239,255,.03) 34%, rgba(207,239,255,.10) 36%, rgba(207,239,255,.02) 62%, rgba(207,239,255,.08))",
          boxShadow: `0 0 ${50 + 40 * Math.abs(Math.sin(frame / 8))}px rgba(255,59,82,.34), inset 0 0 60px rgba(207,239,255,.08)`,
        }}>
          <div style={{position: "absolute", bottom: 30, left: 0, right: 0, textAlign: "center", font: `700 30px "${mono}"`, letterSpacing: 5, color: color.red}}>EMERGENCY</div>
        </div>
      )}
      <div style={{position: "absolute", left: 960 - logoWidth / 2, top: mix(150, 18), opacity: fade(frame, start + 4, 8) * (1 - 0.5 * sealed), filter: `blur(${3 * sealed}px)`, transform: `scale(${frame < hit ? 0.82 : 0.82 + 0.18 * logo})`}}>
        <div style={{position: "absolute", inset: -120, background: "radial-gradient(closest-side, rgba(255,176,0,.30), transparent)"}} />
        <Logo width={logoWidth} style={{position: "relative"}} />
      </div>
      <div style={{position: "absolute", left: 0, right: 0, top: mix(520, 222), transform: `scale(${mix(1, 0.56)})`, transformOrigin: "50% 0", font: `700 104px/1.16 "${sans}"`, letterSpacing: -2.6, color: color.text}}>
        <Words text="In case of emergency," at={hit + 10} />
        <Words text="break glass." at={hit + 28} step={7} style={{color: color.amber, textShadow: "0 0 44px rgba(255,176,0,.4)"}} />
      </div>
      <Sequence from={preview} layout="none">
        <div style={{position: "absolute", left: 0, top: 0, width: 1920, height: 1080, perspective: 2200}}>
          <BrowserFrame width={880} style={{left: 520, top: 380, transformOrigin: "50% 100%", transform: `translateY(${(1 - rise3d) * 760}px) rotateX(${(1 - rise3d) * 24 + 4}deg)`}}>
            <Clip name="crisis" frames={100} />
          </BrowserFrame>
        </div>
      </Sequence>
    </>
  );
};

export const Hook: React.FC<{scene: Scene}> = ({scene}) => {
  const real = cue(scene, "real") - 8;
  const hand = cue(scene, "hand") - 8;
  const so = cue(scene, "so") - 4;
  const frame = useCurrentFrame();
  return (
    <AbsoluteFill>
      <Background glowA={frame < real ? color.cyan : frame < so ? color.red : color.amber} glowB={color.amber} />
      <Beat from={-9} to={real + 6}><Quiz scene={scene} /></Beat>
      <Beat from={real} to={hand + 6}><Inbox scene={scene} /></Beat>
      <Beat from={hand} to={so + 6}><RawPrompt scene={scene} /></Beat>
      {frame >= so && <Reveal scene={scene} />}
    </AbsoluteFill>
  );
};
