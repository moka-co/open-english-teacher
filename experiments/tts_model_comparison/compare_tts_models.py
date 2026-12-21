"""Exploratory spike: compare British English TTS options (A: local, B: Edge TTS, C: OpenRouter).

    python experiments/tts_model_comparison/compare_tts_models.py

Generates 3 single words and 4 B2 practice sentences across:
- A1: Piper TTS local ONNX (`en_GB-alba-medium` and `en_GB-cori-high`)
- A2: Kokoro-82M local ONNX (`bf_emma`, `en-gb`)
- B:  Microsoft Edge TTS (`en-GB-SoniaNeural`, online free service)
- C:  OpenRouter (`openai/gpt-audio-mini`, cloud API via OPENROUTER_API_KEY)

Audio clips are saved side-by-side in `experiments/tts_model_comparison/samples/` (gitignored).
Local model weights are cached in `data/tts_experiment_models/` (gitignored).
"""

from __future__ import annotations

import base64
import json
import os
import sys
import wave
from collections.abc import Callable
from pathlib import Path
from time import perf_counter
from urllib.request import urlretrieve

import edge_tts
import httpx
import numpy as np
from dotenv import load_dotenv
from kokoro_onnx import Kokoro
from piper_tts import PiperVoice
from piper_tts.download_voices import download_voice

ROOT = Path(__file__).resolve().parents[2]
SAMPLES_DIR = Path(__file__).resolve().parent / "samples"
MODELS_DIR = ROOT / "data" / "tts_experiment_models"

KOKORO_MODEL_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/"
    "model-files-v1.0/kokoro-v1.0.onnx"
)
KOKORO_VOICES_URL = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"
)

TEST_ITEMS: list[tuple[str, str, str]] = [
    ("01_word_thought", "word", "thought"),
    ("02_word_comfortable", "word", "comfortable"),
    ("03_word_thoroughly", "word", "thoroughly"),
    ("04_easy_train", "sentence", "I usually catch the early train to work."),
    (
        "05_medium_weather",
        "sentence",
        "Although the weather was awful, we thoroughly enjoyed our weekend in Brighton.",
    ),
    (
        "06_medium_schedule",
        "sentence",
        "Could you check the schedule to see whether the museum opens on Thursday afternoons?",
    ),
    (
        "07_hard_pronunciation",
        "sentence",
        (
            "Many tourists find British pronunciation surprisingly difficult "
            "when words are spoken quickly."
        ),
    ),
]


def write_pcm16_wav(path: Path, pcm_bytes: bytes, *, sample_rate: int) -> None:
    """Write 16-bit signed mono PCM bytes into a standard WAV container."""
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm_bytes)


def write_float_wav(path: Path, samples: np.ndarray, *, sample_rate: int) -> None:
    """Convert float32 [-1, 1] mono samples to 16-bit PCM WAV."""
    clipped = np.clip(samples, -1.0, 1.0)
    pcm16 = (clipped * 32767.0).astype(np.int16).tobytes()
    write_pcm16_wav(path, pcm16, sample_rate=sample_rate)


def ensure_file(url: str, target: Path) -> None:
    """Download a file once if it is not already on disk."""
    if target.is_file() and target.stat().st_size > 0:
        return
    print(f"Downloading {target.name} ...", flush=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    urlretrieve(url, target)


def make_piper_runner(voice_name: str) -> tuple[float, float, Callable[[str, Path], Path]]:
    """Download (if needed) and load a local Piper ONNX British voice."""
    piper_dir = MODELS_DIR / "piper"
    piper_dir.mkdir(parents=True, exist_ok=True)
    onnx_path = piper_dir / f"{voice_name}.onnx"
    if not onnx_path.is_file():
        print(f"Downloading Piper voice {voice_name} ...", flush=True)
        download_voice(voice_name, piper_dir)

    size_mb = onnx_path.stat().st_size / (1024 * 1024)
    start = perf_counter()
    voice = PiperVoice.load(onnx_path)
    load_s = perf_counter() - start

    def synthesize(text: str, base_path: Path) -> Path:
        out_path = base_path.with_suffix(".wav")
        with wave.open(str(out_path), "wb") as wav_file:
            voice.synthesize_wav(text, wav_file)
        return out_path

    return size_mb, load_s, synthesize


def make_kokoro_runner(
    voice_name: str = "bf_emma",
) -> tuple[float, float, Callable[[str, Path], Path]]:
    """Download (if needed) and load local Kokoro-82M ONNX with British English voice."""
    kokoro_dir = MODELS_DIR / "kokoro"
    model_path = kokoro_dir / "kokoro-v1.0.onnx"
    voices_path = kokoro_dir / "voices-v1.0.bin"
    ensure_file(KOKORO_MODEL_URL, model_path)
    ensure_file(KOKORO_VOICES_URL, voices_path)

    size_mb = (model_path.stat().st_size + voices_path.stat().st_size) / (1024 * 1024)
    start = perf_counter()
    kokoro = Kokoro(str(model_path), str(voices_path))
    load_s = perf_counter() - start

    def synthesize(text: str, base_path: Path) -> Path:
        out_path = base_path.with_suffix(".wav")
        samples, sample_rate = kokoro.create(text, voice=voice_name, speed=1.0, lang="en-gb")
        write_float_wav(out_path, samples, sample_rate=sample_rate)
        return out_path

    return size_mb, load_s, synthesize


def make_edge_runner(
    voice_name: str = "en-GB-SoniaNeural",
) -> tuple[float, float, Callable[[str, Path], Path]]:
    """Online Microsoft Edge neural British voice (no local model weights)."""

    def synthesize(text: str, base_path: Path) -> Path:
        out_path = base_path.with_suffix(".mp3")
        edge_tts.Communicate(text, voice_name).save_sync(str(out_path))
        return out_path

    return 0.0, 0.0, synthesize


def make_openrouter_runner(
    api_key: str,
    model_name: str = "openai/gpt-audio-mini",
    voice_name: str = "alloy",
) -> tuple[float, float, Callable[[str, Path], Path]]:
    """Cloud OpenRouter audio-output model prompted for British RP."""
    system_prompt = (
        "You are a British English pronunciation demonstrator for Cambridge B2 First students. "
        "Pronounce ONLY the exact English word or sentence sent by the user, clearly and naturally "
        "in British Received Pronunciation (Standard Southern British English). "
        "Do not add greetings, explanations, or extra words."
    )

    def synthesize(text: str, base_path: Path) -> Path:
        out_path = base_path.with_suffix(".wav")
        last_err: Exception | None = None
        for _attempt in range(1, 3):
            pcm_chunks: list[bytes] = []
            deadline = perf_counter() + 20.0
            try:
                with httpx.stream(
                    "POST",
                    "https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                        "Connection": "close",
                        "X-Title": "Open English Teacher TTS Spike",
                    },
                    json={
                        "model": model_name,
                        "modalities": ["text", "audio"],
                        "audio": {"voice": voice_name, "format": "pcm16"},
                        "stream": True,
                        "temperature": 0.2,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": f"Read aloud verbatim: {text}"},
                        ],
                    },
                    timeout=httpx.Timeout(10.0, read=10.0),
                ) as response:
                    response.raise_for_status()
                    for raw_line in response.iter_lines():
                        if perf_counter() > deadline:
                            raise TimeoutError("OpenRouter audio stream exceeded 20s deadline")
                        line = raw_line.strip()
                        if not line.startswith("data: "):
                            continue
                        payload_text = line[6:].strip()
                        if payload_text == "[DONE]":
                            break
                        chunk = json.loads(payload_text)
                        choices = chunk.get("choices") or []
                        if not choices:
                            continue
                        audio_delta = (choices[0].get("delta") or {}).get("audio") or {}
                        b64_data = audio_delta.get("data")
                        if b64_data:
                            pcm_chunks.append(base64.b64decode(b64_data))
                if pcm_chunks:
                    write_pcm16_wav(out_path, b"".join(pcm_chunks), sample_rate=24000)
                    return out_path
                last_err = RuntimeError(f"OpenRouter returned no audio chunks for: {text!r}")
            except Exception as exc:
                last_err = exc
        assert last_err is not None
        raise last_err

    return 0.0, 0.0, synthesize


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()

    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    builders: list[
        tuple[str, str, Callable[[], tuple[float, float, Callable[[str, Path], Path]]]]
    ] = [
        (
            "A1_piper_alba",
            "A1: Piper local (en_GB-alba-medium)",
            lambda: make_piper_runner("en_GB-alba-medium"),
        ),
        (
            "A1_piper_cori",
            "A1: Piper local (en_GB-cori-high)",
            lambda: make_piper_runner("en_GB-cori-high"),
        ),
        (
            "A2_kokoro_emma",
            "A2: Kokoro-82M local (bf_emma, en-gb)",
            lambda: make_kokoro_runner("bf_emma"),
        ),
        ("B_edge_sonia", "B: Edge TTS online (en-GB-SoniaNeural)", make_edge_runner),
    ]
    if api_key:
        builders.append(
            (
                "C_openrouter_gpt_audio_mini",
                "C: OpenRouter cloud (openai/gpt-audio-mini)",
                lambda: make_openrouter_runner(api_key),
            )
        )
    else:
        print("WARNING: OPENROUTER_API_KEY missing in .env; skipping option C.", flush=True)

    summary_rows: list[dict[str, object]] = []

    for slug, label, build in builders:
        print(f"\n== {label} ==", flush=True)
        size_mb, load_s, synthesize = build()
        print(f"Model disk size: {size_mb:.1f} MB | Load time: {load_s:.2f}s", flush=True)

        word_times: list[float] = []
        sentence_times: list[float] = []
        clip_records: list[dict[str, object]] = []

        for item_slug, kind, text in TEST_ITEMS:
            target_base = SAMPLES_DIR / f"{item_slug}__{slug}"
            start = perf_counter()
            saved_path = synthesize(text, target_base)
            elapsed = perf_counter() - start

            if kind == "word":
                word_times.append(elapsed)
            else:
                sentence_times.append(elapsed)

            kb = saved_path.stat().st_size / 1024
            print(f"  {saved_path.name:<54} {elapsed:5.2f}s  ({kb:6.1f} kB)", flush=True)
            clip_records.append(
                {
                    "item": item_slug,
                    "kind": kind,
                    "text": text,
                    "file": saved_path.name,
                    "seconds": round(elapsed, 3),
                    "size_kb": round(kb, 1),
                }
            )

        all_times = [float(r["seconds"]) for r in clip_records]
        row = {
            "slug": slug,
            "label": label,
            "model_size_mb": round(size_mb, 1),
            "load_seconds": round(load_s, 2),
            "first_clip_seconds": round(all_times[0], 2),
            "avg_word_seconds": round(sum(word_times) / len(word_times), 2),
            "avg_sentence_seconds": round(sum(sentence_times) / len(sentence_times), 2),
            "avg_overall_seconds": round(sum(all_times) / len(all_times), 2),
            "clips": clip_records,
        }
        summary_rows.append(row)

    results_path = MODELS_DIR / "results.json"
    results_path.write_text(json.dumps(summary_rows, indent=2), encoding="utf-8")
    print(f"\nSaved detailed timing JSON to {results_path}", flush=True)
    print(f"Saved audio clips to {SAMPLES_DIR}", flush=True)


if __name__ == "__main__":
    main()
