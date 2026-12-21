"""Phoneme recognition with wav2vec2 on the raw recording.

torch and transformers are optional (`requirements-phonetic.txt`) and imported on first
use. The model is read from the local cache only, so no turn starts a 1.3 GB download:
run `scripts/download_phonetic_assets.py` once.
"""

import io
import json
import struct
import threading
import wave
from itertools import accumulate, groupby
from pathlib import Path
from typing import Any, Protocol

MODEL_NAME = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"
MODEL_SAMPLE_RATE = 16000
BLANK_ID = 0


class PhonemeRecognizer(Protocol):
    def recognise(self, wav_bytes: bytes) -> list[str]:
        """Return the phoneme symbols heard in a 16-bit PCM WAV recording."""
        ...


def resample(samples: list[float], source_rate: int, target_rate: int) -> list[float]:
    """Resample by averaging the source samples that each target sample covers."""
    if source_rate == target_rate:
        return samples
    ratio = source_rate / target_rate
    totals = [0.0, *accumulate(samples)]
    result: list[float] = []
    for index in range(int(len(samples) / ratio)):
        start = int(index * ratio)
        end = min(len(samples), max(start + 1, int((index + 1) * ratio)))
        result.append((totals[end] - totals[start]) / (end - start))
    return result


def read_wav(wav_bytes: bytes) -> list[float]:
    """Decode 16-bit PCM WAV to mono samples in [-1, 1] at the model's sample rate."""
    with wave.open(io.BytesIO(wav_bytes), "rb") as wf:
        channels, rate = wf.getnchannels(), wf.getframerate()
        raw = wf.readframes(wf.getnframes())
    values = struct.unpack(f"<{len(raw) // 2}h", raw)
    full_scale = 32768 * channels
    mono = [sum(values[i : i + channels]) / full_scale for i in range(0, len(values), channels)]
    return resample(mono, rate, MODEL_SAMPLE_RATE)


def decode_ctc(ids: list[int], tokens: dict[int, str]) -> list[str]:
    """Greedy CTC decoding: merge repeated frames, then drop blanks and special tokens."""
    merged = [token_id for token_id, _ in groupby(ids)]
    return [
        tokens[token_id]
        for token_id in merged
        if token_id != BLANK_ID and not tokens[token_id].startswith("<")
    ]


class Wav2Vec2PhonemeRecognizer:
    """The Hugging Face phoneme model, loaded once on first use."""

    def __init__(self, model_name: str = MODEL_NAME) -> None:
        self.model_name = model_name
        self._loaded: tuple[Any, Any, dict[int, str]] | None = None
        self._lock = threading.Lock()

    def _load(self) -> tuple[Any, Any, dict[int, str]]:
        with self._lock:
            if self._loaded is None:
                from huggingface_hub import hf_hub_download
                from transformers import AutoFeatureExtractor, Wav2Vec2ForCTC

                extractor = AutoFeatureExtractor.from_pretrained(
                    self.model_name, local_files_only=True
                )
                model = Wav2Vec2ForCTC.from_pretrained(self.model_name, local_files_only=True)
                model.eval()
                # The vocabulary is read directly: the tokenizer would need eSpeak installed.
                vocab_path = hf_hub_download(self.model_name, "vocab.json", local_files_only=True)
                vocab = json.loads(Path(vocab_path).read_text(encoding="utf-8"))
                tokens = {token_id: token for token, token_id in vocab.items()}
                self._loaded = (extractor, model, tokens)
        return self._loaded

    def recognise(self, wav_bytes: bytes) -> list[str]:
        extractor, model, tokens = self._load()
        import torch

        inputs = extractor(
            read_wav(wav_bytes), sampling_rate=MODEL_SAMPLE_RATE, return_tensors="pt"
        )
        with torch.inference_mode():
            logits = model(**inputs).logits
        return decode_ctc(logits.argmax(dim=-1)[0].tolist(), tokens)
