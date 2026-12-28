# Breakglass demo video

Renders `out/Breakglass_Demo.mp4` (1920x1080, 30 fps, H.264 + AAC) from the narrator's recordings and
clips filmed on the live app. No synthetic voice is used.

## Needs

- Node 18+, Python 3.11+, ffmpeg with the `rubberband` filter
- Linux with Xvfb, only for filming the clips
- The recordings in `../voice/` (not in git)
- Two offline speech recognisers, used to pick takes and time the captions. Unpack both into `video/models/`
  from <https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models>:
  `sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2` and `sherpa-onnx-whisper-small.en.tar.bz2`

```bash
cd video
npm install
pip install -r requirements.txt && playwright install chromium
```

## Run

```bash
npm run audio     # choose takes, master the voice, write src/timeline.json
npm run capture   # film the five clips on the live site
npm run render    # out/Breakglass_Demo.mp4
python3 scripts/make_thumbnail.py   # ../docs/devpost_thumbnail.png
```

If Remotion cannot download its own browser, set `REMOTION_BROWSER` to a Chrome Headless Shell binary.

## Using a different take

`src/takes_report.json` lists every take with its score. To override the automatic choice:

```bash
npm run audio -- --pick "evaluator=Kindergarten No. 22 7.m4a"
npm run capture && npm run render
```

Sections: `hook`, `join`, `crisis`, `evaluator`, `host`, `outro`. Film the clips again after changing a
take, because clicks and scrolls are timed to the words. Fixes for words the recogniser got wrong in the
captions go in `scripts/caption_overrides.json`.

## Before filming again

`npm run capture` uses the public demo room: it creates a few demo players and sends one walkie-talkie
message that everyone in that room sees for ten minutes.
