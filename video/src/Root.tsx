import {Composition} from "remotion";
import timeline from "./timeline.json";
import {Video} from "./Video";

export const Root: React.FC = () => (
  <Composition id="BreakglassDemo" component={Video} durationInFrames={timeline.frames} fps={timeline.fps}
    width={1920} height={1080} />
);
