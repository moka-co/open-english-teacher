"""Manually try the phonetic model on AI-generated British speech.

    python experiments/try_phonetic_model.py                    # built-in contrast pairs
    python experiments/try_phonetic_model.py think "I think so"  # your own text, one clip each

Needs: pip install torch "transformers>=4.48,<6" edge-tts, plus ffmpeg on PATH.
The first run downloads the model (about 1.3 GB). The voice is an online service, so the
text is sent to Microsoft. Clips are kept in data/try_phonetic/ so you can listen to them.
"""

import json
import subprocess
import sys
from itertools import groupby
from pathlib import Path

import edge_tts
import numpy as np
import torch
from huggingface_hub import hf_hub_download
from transformers import AutoFeatureExtractor, Wav2Vec2ForCTC

MODEL = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"
VOICE = "en-GB-SoniaNeural"
PAIRS = ["think", "sink", "ship", "sheep", "three", "tree", "high", "hah"]
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "try_phonetic"


def speak(text: str, path: Path) -> np.ndarray:
    """Save the text as British speech and return it as 16 kHz mono samples."""
    edge_tts.Communicate(text, VOICE).save_sync(str(path))
    command = ["ffmpeg", "-v", "error", "-i", str(path), "-f", "f32le", "-ac", "1", "-ar", "16000"]
    raw = subprocess.run([*command, "-"], stdout=subprocess.PIPE, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles may not print IPA
    extractor = AutoFeatureExtractor.from_pretrained(MODEL)
    model = Wav2Vec2ForCTC.from_pretrained(MODEL).eval()
    # Read the vocabulary directly: the model's tokenizer would require eSpeak.
    vocab = json.loads(Path(hf_hub_download(MODEL, "vocab.json")).read_text(encoding="utf-8"))
    symbols = {token_id: symbol for symbol, token_id in vocab.items()}

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for number, text in enumerate(sys.argv[1:] or PAIRS, start=1):
        samples = speak(text, OUT_DIR / f"{number:02d}.mp3")
        inputs = extractor(samples, sampling_rate=16000, return_tensors="pt")
        with torch.inference_mode():
            ids = model(**inputs).logits.argmax(dim=-1)[0].tolist()
        # Greedy CTC decoding: merge repeats, then drop special tokens (<pad> is the blank).
        heard = [symbols[i] for i, _ in groupby(ids) if not symbols[i].startswith("<")]
        print(f"{number:02d}  {text:<12} -> {' '.join(heard)}")


if __name__ == "__main__":
    main()
