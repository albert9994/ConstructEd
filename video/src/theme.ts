import {loadFont} from "@remotion/fonts";
import {staticFile} from "remotion";

export const color = {
  bg: "#070b12", surface: "#0f141c", raised: "#151c28", line: "rgba(148,163,184,.18)",
  text: "#e6ebf2", muted: "#93a1b8", amber: "#ffb000", cyan: "#38d6f5", emerald: "#2ee6a0", red: "#ff3b52",
};
export const sans = "BG Sans";
export const mono = "BG Mono";

for (const weight of ["400", "600", "700"]) {
  loadFont({family: sans, url: staticFile(`brand/ibm-plex-sans-latin-${weight}-normal.woff2`), weight});
}
for (const weight of ["500", "700"]) {
  loadFont({family: mono, url: staticFile(`brand/ibm-plex-mono-latin-${weight}-normal.woff2`), weight});
}
