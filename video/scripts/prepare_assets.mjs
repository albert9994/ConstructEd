// Copies the app's own logo and fonts next to the other assets and checks that the media exists.
import {cpSync, existsSync, mkdirSync, readdirSync} from "node:fs";
import {dirname, join} from "node:path";
import {fileURLToPath} from "node:url";

const video = join(dirname(fileURLToPath(import.meta.url)), "..");
const app = join(video, "..");
const brand = join(video, "public", "brand");
mkdirSync(brand, {recursive: true});
cpSync(join(app, "static", "img", "breakglass-logo.png"), join(brand, "logo.png"));
for (const font of readdirSync(join(app, "static", "fonts")).filter((f) => f.endsWith(".woff2"))) {
  cpSync(join(app, "static", "fonts", font), join(brand, font));
}

const needed = [
  ["public/audio/mix.wav", "npm run audio"],
  ...["landing", "mobile", "crisis", "debrief", "host"].map((c) => [`public/clips/clip_${c}.mp4`, "npm run capture"]),
];
const missing = needed.filter(([file]) => !existsSync(join(video, file)));
if (missing.length) {
  console.error(missing.map(([file, fix]) => `missing ${file} (run: ${fix})`).join("\n"));
  process.exit(1);
}
