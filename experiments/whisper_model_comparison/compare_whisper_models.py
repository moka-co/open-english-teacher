"""Compare the speed and the text of Whisper models on the same recordings.

    python experiments/whisper_model_comparison/compare_whisper_models.py
    python experiments/whisper_model_comparison/compare_whisper_models.py --models tiny base small
    python experiments/whisper_model_comparison/compare_whisper_models.py clip1.wav clip2.wav

Without files it uses the latest 6 recordings in data/audio/. Needs
requirements-phonetic.txt. A model that is not in the cache yet is downloaded.
"""

import argparse
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    import numpy as np
    from faster_whisper import WhisperModel

    from open_english_teacher.pronunciation.recognizer import MODEL_SAMPLE_RATE, read_wav

    parser = argparse.ArgumentParser(description="Compare Whisper models on WAV recordings.")
    parser.add_argument("files", nargs="*", type=Path, help="16-bit PCM WAV files")
    parser.add_argument("--models", nargs="+", default=["base", "small"])
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")

    files = args.files or sorted((ROOT / "data" / "audio").glob("*.wav"))[-6:]
    if not files:
        parser.error("no recordings found: record a voice message or pass WAV files")
    # Decoded and configured as in voice/transcription.py, so the times are comparable.
    clips = [np.array(read_wav(path.read_bytes()), dtype=np.float32) for path in files]

    for name in args.models:
        start = perf_counter()
        model = WhisperModel(name, device="cpu", compute_type="int8")
        print(f"\n== {name} (loaded in {perf_counter() - start:.1f}s)", flush=True)
        times = []
        for path, clip in zip(files, clips, strict=True):
            start = perf_counter()
            segments, info = model.transcribe(clip)
            text = " ".join(segment.text.strip() for segment in segments)
            times.append(perf_counter() - start)
            seconds = len(clip) / MODEL_SAMPLE_RATE
            print(
                f"{path.name}  {seconds:4.1f}s audio  {times[-1]:4.1f}s  [{info.language}] {text}"
            )
        print(f"average: {sum(times) / len(times):.1f}s per recording")


if __name__ == "__main__":
    main()
