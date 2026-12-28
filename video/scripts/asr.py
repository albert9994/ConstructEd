"""Local speech recognition with word timestamps (sherpa-onnx), with an on-disk cache.

Two independent models are used when present: Parakeet TDT (word timestamps) and
Whisper small.en (second opinion for judging takes). Models are not committed; see
video/README.md for the download links. Put them in video/models/ or point
BREAKGLASS_ASR_DIR at the folder that holds them.
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np

VIDEO = Path(__file__).resolve().parent.parent
MODELS = Path(os.environ.get("BREAKGLASS_ASR_DIR", VIDEO / "models"))
CACHE = Path(__file__).resolve().parent / "transcripts_cache.json"
SR = 16000

_cache: dict = json.loads(CACHE.read_text()) if CACHE.exists() else {}
_models: dict = {}


def decode(path: str | Path, rate: int = SR) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"],
        check=True, capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def _find(pattern: str) -> str | None:
    hits = sorted(glob.glob(str(MODELS / pattern)))
    return hits[0].rstrip("/") + "/" if hits else None


def _parakeet():
    if "parakeet" not in _models:
        import sherpa_onnx

        root = _find("*parakeet*/")
        if root is None:
            raise SystemExit(f"Parakeet model not found under {MODELS}. See video/README.md.")
        _models["parakeet"] = sherpa_onnx.OfflineRecognizer.from_transducer(
            encoder=root + "encoder.int8.onnx", decoder=root + "decoder.int8.onnx",
            joiner=root + "joiner.int8.onnx", tokens=root + "tokens.txt",
            num_threads=2, model_type="nemo_transducer",
        )
    return _models["parakeet"]


def _whisper():
    if "whisper" not in _models:
        import sherpa_onnx

        root = _find("*whisper*/")
        _models["whisper"] = None if root is None else sherpa_onnx.OfflineRecognizer.from_whisper(
            encoder=root + "small.en-encoder.int8.onnx", decoder=root + "small.en-decoder.int8.onnx",
            tokens=root + "small.en-tokens.txt", num_threads=2, language="en", task="transcribe",
            tail_paddings=800,
        )
    return _models["whisper"]


def _key(path: Path) -> str:
    return hashlib.sha1(decode(path).tobytes()).hexdigest()[:16]


def _store(key: str, field: str, value) -> None:
    _cache.setdefault(key, {})[field] = value
    CACHE.write_text(json.dumps(_cache, indent=0, sort_keys=True))


def words(path: str | Path) -> list[dict]:
    """[{w, s, e}] with times in seconds."""
    path = Path(path)
    key = _key(path)
    if "words" not in _cache.get(key, {}):
        stream = _parakeet().create_stream()
        stream.accept_waveform(SR, decode(path))
        _parakeet().decode_stream(stream)
        out: list[dict] = []
        for token, ts in zip(stream.result.tokens, stream.result.timestamps):
            piece = token.strip(" \u2581")
            if token.startswith((" ", "\u2581")) or not out:
                out.append({"w": piece, "s": round(ts, 3), "e": round(ts + 0.08, 3)})
            else:
                out[-1]["w"] += piece
                out[-1]["e"] = round(ts + 0.08, 3)
        _store(key, "words", out)
    return _cache[key]["words"]


def second_opinion(path: str | Path) -> str | None:
    """Whisper transcript, or None when the model is not installed and nothing is cached."""
    path = Path(path)
    key = _key(path)
    if "whisper" not in _cache.get(key, {}):
        model = _whisper()
        if model is None:
            return None
        samples, texts = decode(path), []
        while len(samples):
            if len(samples) > 27 * SR:  # Whisper has a 30 s window: cut at the quietest point
                starts = range(15 * SR, 27 * SR, SR // 10)
                cut = min(starts, key=lambda i: np.abs(samples[i:i + 3 * SR // 10]).mean()) + SR // 7
            else:
                cut = len(samples)
            stream = model.create_stream()
            stream.accept_waveform(SR, samples[:cut])
            model.decode_stream(stream)
            texts.append(stream.result.text.strip())
            samples = samples[cut:]
        _store(key, "whisper", " ".join(texts))
    return _cache[key]["whisper"]
