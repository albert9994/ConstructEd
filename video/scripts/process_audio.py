"""Voice pipeline: judge the takes, master the chosen ones, build the timeline and the music bed.

    python video/scripts/process_audio.py                      # pick the best takes automatically
    python video/scripts/process_audio.py --pick "evaluator=Kindergarten No. 22 7.m4a"
    python video/scripts/process_audio.py --tempo 1.12         # optional speed-up, same pitch

Writes video/public/audio/*, video/src/timeline.json and video/src/takes_report.json.
Only the real recordings are used. Nothing is synthesised.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import asr  # noqa: E402

VIDEO = Path(__file__).resolve().parent.parent
REPO = VIDEO.parent
AUDIO_OUT = VIDEO / "public" / "audio"
SR = 48000
FPS = 30
PAUSE = 0.40          # breathing room between scenes
LEAD = 0.60           # picture before the first word
OUTRO_HOLD = 4.2      # the QR code stays up after the last word
MAX_TOTAL = 179.0     # if tighter silences can get under three minutes, use them; never speed up on our own
OLD_NAME = re.compile(r"construct\s?ed\b(?!\.| dot)", re.I)  # the product was renamed; the address was not
SECTIONS = ["hook", "join", "crisis", "evaluator", "host", "outro"]


# ---------- the script ----------
def read_script() -> list[dict]:
    text = (REPO / "docs" / "VIDEO_SCRIPT.md").read_text()
    # the script predates the rename: judge and caption against the current name
    text = text.replace("ConstructEd:", "Breakglass:").replace("Try ConstructEd", "Try Breakglass")
    blocks = re.findall(r"^### `\[(\d+):(\d+)[^\]]*\]`\s*\n+(.+?)(?=\n\s*\n|\n---|\Z)", text, re.M | re.S)
    if len(blocks) != 6:
        raise SystemExit(f"Expected 6 timed sections in docs/VIDEO_SCRIPT.md, found {len(blocks)}.")
    starts = [int(m) * 60 + int(s) for m, s, _ in blocks] + [130]
    return [
        {"name": SECTIONS[i], "text": body.strip(), "target": starts[i + 1] - starts[i]}
        for i, (_, _, body) in enumerate(blocks)
    ]


NUMBERS = {"10": "ten", "101": "one hundred and one", "5": "five", "4": "four"}


def norm(text: str) -> list[str]:
    text = text.lower().replace("construct ed", "constructed").replace("break glass", "breakglass").replace("’", "'")
    text = re.sub(r"[-—–./]", " ", text)
    out: list[str] = []
    for token in re.findall(r"[a-z0-9']+", text):
        out.extend(NUMBERS.get(token, token).split())
    return out


def word_error_rate(reference: list[str], heard: list[str]) -> float:
    previous = list(range(len(heard) + 1))
    for i, ref in enumerate(reference, 1):
        row = [i]
        for j, hyp in enumerate(heard, 1):
            row.append(min(previous[j] + 1, row[j - 1] + 1, previous[j - 1] + (ref != hyp)))
        previous = row
    return previous[-1] / max(1, len(reference))


# ---------- signal measurements ----------
def volume(path: Path) -> tuple[float, float]:
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True, check=True).stderr
    mean = float(re.search(r"mean_volume: (-?[\d.]+)", log).group(1))
    peak = float(re.search(r"max_volume: (-?[\d.]+)", log).group(1))
    return mean, peak


def levels(samples: np.ndarray, rate: int = SR, hop: float = 0.01) -> np.ndarray:
    size = int(rate * hop)
    frames = samples[: len(samples) // size * size].reshape(-1, size)
    return 10 * np.log10(np.mean(frames.astype(np.float64) ** 2, axis=1) + 1e-12)


def threshold_for(db: np.ndarray) -> tuple[float, float, float]:
    floor, speech = np.percentile(db, 5), np.percentile(db, 90)
    return min(floor + 12, speech - 18), float(floor), float(speech)


def silent_runs(db: np.ndarray, threshold: float, minimum: float, hop: float = 0.01) -> list[tuple[float, float]]:
    runs, start = [], None
    for i, value in enumerate(np.append(db, 0.0)):
        if value < threshold and start is None:
            start = i
        elif value >= threshold and start is not None:
            if (i - start) * hop >= minimum:
                runs.append((start * hop, i * hop))
            start = None
    return runs


# ---------- judging takes ----------
def collect_takes(folder: Path) -> tuple[list[Path], list[str]]:
    """Unique, readable recordings. Accidental "name (2)" copies of the same audio are dropped."""
    def natural(path: Path):
        return [int(p) if p.isdigit() else p.lower() for p in re.split(r"(\d+)", path.stem)]

    files = sorted((p for p in folder.iterdir() if p.suffix.lower() in {".m4a", ".wav", ".mp3", ".ogg", ".aac"}),
                   key=lambda p: (p.stem.endswith("(2)"), natural(p)))
    seen: dict[str, str] = {}
    takes, notes = [], []
    for path in files:
        try:
            digest = hashlib.sha1(asr.decode(path).tobytes()).hexdigest()
        except subprocess.CalledProcessError:
            notes.append(f"{path.name}: unreadable (damaged or incomplete file), skipped")
            continue
        if digest in seen:
            notes.append(f"{path.name}: same audio as {seen[digest]}, skipped")
            continue
        seen[digest] = path.name
        takes.append(path)
    return takes, notes


def judge(path: Path, script: list[dict]) -> dict:
    heard = [w["w"] for w in asr.words(path)]
    transcripts = [" ".join(heard)]
    other = asr.second_opinion(path)
    if other:
        transcripts.append(other)
    heard_norm = [norm(t) for t in transcripts]
    section = max(script, key=lambda s: difflib.SequenceMatcher(None, norm(s["text"]), heard_norm[0], autojunk=False).ratio())
    wer = float(np.mean([word_error_rate(norm(section["text"]), h) for h in heard_norm]))

    samples = asr.decode(path, SR)
    db = levels(samples)
    threshold, floor, speech = threshold_for(db)
    mean, peak = volume(path)
    duration = len(samples) / SR
    spoken = [w for w in asr.words(path)]
    first, last = spoken[0]["s"], spoken[-1]["e"]
    pauses = [b - a for a, b in silent_runs(db, threshold, 0.8) if a > first and b < last]
    fillers = sum(1 for i, w in enumerate(heard_norm[0])
                  if w in {"um", "uh", "erm"} or (i and w == heard_norm[0][i - 1]))

    old_name = any(re.search(r"\btry construct|we buil[dt] construct", " ".join(h)) for h in heard_norm)
    penalties = {
        "says the old product name": 30.0 if old_name else 0.0,
        "words differ from script": 200 * wer,
        "clipping": 25.0 if peak > -0.5 else 0.0,
        "noise": max(0.0, 35 - (speech - floor)) * 0.5,
        "dead pauses": 3.0 * sum(pauses),
        "stumbles": 3.0 * fillers,
        "length vs target": 0.25 * abs((last - first) - section["target"]),
    }
    return {
        "file": path.name, "section": section["name"], "score": round(100 - sum(penalties.values()), 1),
        "wer": round(wer, 3), "duration": round(duration, 2), "target": section["target"],
        "mean_db": mean, "max_db": peak, "snr_db": round(speech - floor, 1),
        "long_pauses_s": round(sum(pauses), 2), "stumbles": fillers,
        "penalties": {k: round(v, 1) for k, v in penalties.items()}, "transcripts": transcripts,
    }


# ---------- editing ----------
def quietest(samples: np.ndarray, start: float, end: float) -> int:
    """Sample index of the quietest 10 ms between two times."""
    a, b = max(0, int(start * SR)), min(len(samples), int(end * SR))
    size = SR // 100
    best = min(range(a, max(a + 1, b - size), size // 4), key=lambda i: float(np.abs(samples[i:i + size]).mean()))
    return best + size // 2


def join(left: np.ndarray, right: np.ndarray, fade: float = 0.015) -> np.ndarray:
    n = min(int(fade * SR), len(left), len(right))
    if n == 0:
        return np.concatenate([left, right])
    ramp = np.linspace(0, 1, n, dtype=np.float32)
    middle = left[-n:] * np.cos(ramp * np.pi / 2) + right[:n] * np.sin(ramp * np.pi / 2)
    return np.concatenate([left[:-n], middle, right[n:]])


def tidy(samples: np.ndarray, longest: float = 0.52) -> np.ndarray:
    """Trim the ends (keeping breath) and shorten only long silences between words."""
    db = levels(samples)
    threshold, _, _ = threshold_for(db)
    loud = np.flatnonzero(db >= threshold)
    start = max(0, int((loud[0] * 0.01 - 0.15) * SR))
    end = min(len(samples), int(((loud[-1] + 1) * 0.01 + 0.22) * SR))
    samples = samples[start:end]
    db = levels(samples)
    for a, b in reversed(silent_runs(db, threshold, longest)):
        if a < 0.1 or b > len(samples) / SR - 0.1:
            continue
        excess = (b - a) - (longest - 0.08)
        middle = (a + b) / 2
        samples = join(samples[: int((middle - excess / 2) * SR)], samples[int((middle + excess / 2) * SR):])
    return samples


def write_wav(path: Path, samples: np.ndarray, channels: int = 1) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", str(channels), "-i", "-",
                    "-c:a", "pcm_s16le", str(path)], input=samples.astype(np.float32).tobytes(), check=True)


def master(samples: np.ndarray, out: Path, tempo: float) -> dict:
    """High-pass, gentle denoise and compression, tempo, two-pass loudness, micro fades."""
    _, floor, _ = threshold_for(levels(samples))
    chain = ["highpass=f=80"]
    if floor > -62:
        chain.append("afftdn=nf=-25:nr=8")
    chain.append("acompressor=threshold=-22dB:ratio=2.5:attack=10:release=160:makeup=1.5")
    if abs(tempo - 1) > 0.005:
        chain.append(f"rubberband=tempo={tempo:.4f}:formant=preserved:pitchq=quality")
    with tempfile.TemporaryDirectory() as tmp:
        raw, processed = Path(tmp) / "raw.wav", Path(tmp) / "processed.wav"
        write_wav(raw, samples)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", ",".join(chain), "-ar", str(SR),
                        str(processed)], check=True)
        target = "loudnorm=I=-16:TP=-1.5:LRA=11"
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(processed), "-af", target + ":print_format=json",
                              "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
        m = json.loads(log[log.rindex("{"):])
        length = len(asr.decode(processed, SR)) / SR
        second = (f"{target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
                  f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(processed), "-af",
                        f"{second},aresample={SR},afade=t=in:d=0.03,afade=t=out:st={length - 0.03:.3f}:d=0.03",
                        "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out)], check=True)
    return {"chain": ",".join(chain), "denoised": floor > -62}


# ---------- captions ----------
def caption_text(section: dict, take: str) -> str:
    """Script text, corrected where the chosen take says something else."""
    text = section["text"]
    overrides = json.loads((VIDEO / "scripts" / "caption_overrides.json").read_text())
    for old, new in overrides.get(take, []):
        if old not in text:
            raise SystemExit(f"caption override for {take!r} no longer matches the script: {old!r}")
        text = text.replace(old, new)
    text = text.replace("*", "").replace("“", '"').replace("”", '"')
    text = text.replace("constructed, dot, albert dash bobic, dot club", "constructed.albert-bobic.club")
    if OLD_NAME.search(text):
        raise SystemExit("The captions still name the old product.")
    return text


def timed_captions(text: str, words: list[dict], duration: float) -> tuple[list[dict], list[dict]]:
    display = text.replace("—", "— ").split()
    keys, owner = [], []
    for i, token in enumerate(display):
        for piece in norm(token) or [""]:
            keys.append(piece)
            owner.append(i)
    heard_keys, heard_owner = [], []
    for i, word in enumerate(words):
        for piece in norm(word["w"]):
            heard_keys.append(piece)
            heard_owner.append(i)
    times: list[list[float] | None] = [None] * len(display)
    for a, b, n in difflib.SequenceMatcher(None, keys, heard_keys, autojunk=False).get_matching_blocks():
        for k in range(n):
            i, w = owner[a + k], words[heard_owner[b + k]]
            times[i] = [w["s"], w["e"]] if times[i] is None else [min(times[i][0], w["s"]), max(times[i][1], w["e"])]
    for i in range(len(display)):  # fill the words the recogniser heard differently
        if times[i] is None:
            j = i
            while j < len(display) and times[j] is None:
                j += 1
            left = times[i - 1][1] if i else 0.05
            right = times[j][0] if j < len(display) else duration - 0.1
            step = max(0.05, right - left) / (j - i)
            for k in range(i, j):
                times[k] = [left + step * (k - i), left + step * (k - i + 1)]
    timed = [{"w": display[i], "s": round(times[i][0], 3), "e": round(times[i][1], 3)} for i in range(len(display))]

    # phrases end at punctuation; merge short ones, split long ones
    phrases, current = [], []
    for word in timed:
        if word["w"].startswith("constructed.") and current:  # the address gets a caption of its own
            phrases.append(current)
            current = []
        current.append(word)
        if re.search(r"[.?!:,—]\"?$", word["w"]):
            phrases.append(current)
            current = []
    if current:
        phrases.append(current)
    length = lambda group: len(" ".join(w["w"] for w in group))  # noqa: E731
    merged: list[list[dict]] = []
    for phrase in phrases:
        if (merged and not phrase[0]["w"].startswith("constructed.")
                and not re.search(r"[.?!]\"?$", merged[-1][-1]["w"]) and length(merged[-1] + phrase) <= 72):
            merged[-1] = merged[-1] + phrase
        else:
            merged.append(phrase)
    chunks: list[list[dict]] = []
    for phrase in merged:
        while length(phrase) > 72:
            half, cut = length(phrase) / 2, 1
            while length(phrase[:cut]) < half:
                cut += 1
            chunks.append(phrase[:cut])
            phrase = phrase[cut:]
        chunks.append(phrase)
    captions = []
    for i, chunk in enumerate(chunks):
        start = max(0.0, chunk[0]["s"] - 0.08)
        end = chunks[i + 1][0]["s"] - 0.08 if i + 1 < len(chunks) else min(duration + 0.25, chunk[-1]["e"] + 0.6)
        captions.append({"text": " ".join(w["w"] for w in chunk), "s": round(start, 3), "e": round(end, 3)})
    return captions, timed


# ---------- music bed ----------
def music_bed(total: float, path: Path, voice_lufs: float = -16.0) -> None:
    """A quiet synthesised pad with a soft pulse. Generated here, so there is nothing to license."""
    rng = np.random.default_rng(7)
    t = np.arange(int(total * SR)) / SR
    chords = [(110.00, 164.81, 220.00, 261.63), (87.31, 130.81, 174.61, 261.63),
              (98.00, 146.83, 196.00, 246.94), (82.41, 123.47, 164.81, 246.94)]
    bar = 12.0
    out = np.zeros((2, len(t)), dtype=np.float64)
    for k in range(int(total // bar) + 1):
        a, b = int(max(0, k * bar - 1.5) * SR), int(min(total, (k + 1) * bar + 1.5) * SR)
        if a >= b:
            continue
        seg = t[a:b]
        window = np.clip((seg - (k * bar - 1.5)) / 3, 0, 1) * np.clip(((k + 1) * bar + 1.5 - seg) / 3, 0, 1)
        for f in chords[k % 4]:
            for channel, detune in ((0, 0.997), (1, 1.003)):
                phase = rng.uniform(0, 2 * np.pi)
                tone = sum(np.sin(2 * np.pi * f * detune * h * seg + phase * h) / h ** 2.2 for h in (1, 2, 3))
                out[channel, a:b] += tone * window * (110 / f) ** 0.5
    out *= 0.75 + 0.25 * np.sin(2 * np.pi * t / 8.0)          # slow breathing
    beat = 60 / 72
    since = np.mod(t, beat)
    pulse = np.sin(2 * np.pi * 55 * since) * np.exp(-since * 18) * (np.floor(t / beat) % 2 == 0)
    out += pulse * 1.6
    fade = np.clip(t / 2.5, 0, 1) * np.clip((total - t) / 3.5, 0, 1)
    out = (out / np.abs(out).max() * 0.3 * fade).astype(np.float32)
    with tempfile.TemporaryDirectory() as tmp:
        raw = Path(tmp) / "bed.wav"
        write_wav(raw, out.T.reshape(-1), channels=2)
        log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", "ebur128", "-f", "null", "-"],
                             capture_output=True, text=True, check=True).stderr
        loudness = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])
        gain = (voice_lufs - 27.0) - loudness
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"volume={gain:.2f}dB",
                        "-ar", str(SR), "-b:a", "160k", str(path)], check=True)


# ---------- main ----------
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--voice-dir", type=Path, default=REPO / "voice")
    parser.add_argument("--pick", action="append", default=[], metavar="SECTION=FILE")
    parser.add_argument("--tempo", type=float, default=1.0, help="1.0 keeps the natural speed")
    args = parser.parse_args()
    AUDIO_OUT.mkdir(parents=True, exist_ok=True)

    script = read_script()
    takes, notes = collect_takes(args.voice_dir)
    judged = [judge(path, script) for path in takes]
    forced = dict(item.split("=", 1) for item in args.pick)
    chosen = {}
    for section in script:
        options = sorted((j for j in judged if j["section"] == section["name"]), key=lambda j: -j["score"])
        if section["name"] in forced:
            options = [j for j in judged if j["file"] == forced[section["name"]]]
        if not options:
            raise SystemExit(f"No recording found for section {section['name']!r}.")
        chosen[section["name"]] = options[0]

    overhead = LEAD + PAUSE * 5 + OUTRO_HOLD
    tempo = args.tempo
    for longest in (0.52, 0.46, 0.40, 0.34):
        edited = {s["name"]: tidy(asr.decode(args.voice_dir / chosen[s["name"]]["file"], SR), longest)
                  for s in script}
        speech = sum(len(x) for x in edited.values()) / SR
        if speech / tempo + overhead <= MAX_TOTAL:
            break
    else:  # out of reach: keep the natural pauses
        longest = 0.52
        edited = {s["name"]: tidy(asr.decode(args.voice_dir / chosen[s["name"]]["file"], SR), longest)
                  for s in script}
        speech = sum(len(x) for x in edited.values()) / SR

    scenes, cursor = [], 0
    for index, section in enumerate(script):
        name = section["name"]
        out = AUDIO_OUT / f"{index + 1:02d}_{name}.wav"
        info = master(edited[name], out, tempo)
        duration = len(asr.decode(out, SR)) / SR
        words = asr.words(out)
        captions, timed = timed_captions(caption_text(section, chosen[name]["file"]), words, duration)
        lead = LEAD if index == 0 else PAUSE / 2
        tail = OUTRO_HOLD if index == 5 else PAUSE / 2
        frames = round((lead + duration + tail) * FPS)
        mean, peak = volume(out)
        if peak >= -0.5:
            raise SystemExit(f"{out.name}: peak {peak} dB is too close to clipping.")
        holes = [r for r in silent_runs(levels(asr.decode(out, SR)), -50, 0.8) if 0.3 < r[0] and r[1] < duration - 0.3]
        if holes:
            raise SystemExit(f"{out.name}: unexpected silence at {holes}")
        scenes.append({
            "id": name, "audio": f"audio/{out.name}", "from": cursor, "frames": frames,
            "audioFrom": round(lead * FPS), "audioFrames": round(duration * FPS), "captions": captions, "words": timed,
        })
        cursor += frames
        chosen[name].update(mastered_s=round(duration, 2), mastered_mean_db=mean, mastered_max_db=peak,
                            filters=info["chain"],
                            final_transcript=" ".join(w["w"] for w in words))

    total = cursor / FPS
    music_bed(total, AUDIO_OUT / "bg_pad.mp3")

    # one premixed track: voice segments on their frames, over the bed
    mix = np.zeros((int(total * SR) + SR, 2), dtype=np.float32)

    def stereo(path: Path) -> np.ndarray:
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                             capture_output=True, check=True).stdout
        return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2)

    bed = stereo(AUDIO_OUT / "bg_pad.mp3")[: len(mix)]
    mix[: len(bed)] += bed
    for scene in scenes:
        voice = stereo(VIDEO / "public" / scene["audio"])
        start = round((scene["from"] + scene["audioFrom"]) / FPS * SR)
        mix[start:start + len(voice)] += voice
    mix = mix[: int(round(total * SR))]
    write_wav(AUDIO_OUT / "mix.wav", mix.reshape(-1), channels=2)
    mean, peak = volume(AUDIO_OUT / "mix.wav")
    if peak >= -0.5:
        raise SystemExit(f"mix peak {peak} dB is too close to clipping.")

    timeline = {"fps": FPS, "frames": cursor, "tempo": round(tempo, 4), "mix": "audio/mix.wav", "scenes": scenes}
    (VIDEO / "src" / "timeline.json").write_text(json.dumps(timeline, indent=1, ensure_ascii=False))
    report = {"tempo": round(tempo, 4), "speech_before_tempo_s": round(speech, 2), "total_s": round(total, 2),
              "longest_silence_kept_s": longest,
              "mix_mean_db": mean, "mix_max_db": peak, "skipped": notes, "takes": judged,
              "chosen": {k: v["file"] for k, v in chosen.items()}, "details": chosen}
    (VIDEO / "src" / "takes_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))

    print("\n".join(notes))
    for j in judged:
        mark = "*" if chosen[j["section"]]["file"] == j["file"] else " "
        print(f"{mark} {j['section']:9} {j['score']:6} wer={j['wer']:.3f} {j['duration']:5}s snr={j['snr_db']} "
              f"pauses={j['long_pauses_s']} {j['file']}")
    for scene in scenes:
        c = chosen[scene["id"]]
        print(f"- {scene['id']}: {c['mastered_s']}s peak {c['mastered_max_db']}\n  {c['final_transcript']}")
    print(f"tempo {tempo:.3f} | silence cap {longest} | speech {speech:.1f}s | total {total:.1f}s | mix mean {mean} max {peak} dB")


if __name__ == "__main__":
    main()
