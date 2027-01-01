"""Phoneme recognition with wav2vec2 on the raw recording.

torch and transformers are optional (`requirements-phonetic.txt`) and imported on first
use. The model is read from the local cache only, so no turn starts a 1.3 GB download:
run `scripts/download_phonetic_assets.py` once.
"""

import io
import json
import logging
import struct
import threading
import wave
from collections.abc import Mapping, Sequence
from itertools import accumulate, groupby
from pathlib import Path
from time import perf_counter
from typing import Any, Protocol

from open_english_teacher.pronunciation.soft_choices import (
    DEFAULT_SOFT_CHOICE_RULES,
    SoftChoiceRule,
    attach_soft_choices,
    rule_token_groups,
)

MODEL_NAME = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"
MODEL_SAMPLE_RATE = 16000
BLANK_ID = 0
logger = logging.getLogger(__name__)


class PhonemeRecognizer(Protocol):
    def recognise(self, wav_bytes: bytes) -> list[str]:
        """Return the phoneme symbols heard in a 16-bit PCM WAV recording."""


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


def decode_ctc(
    ids: list[int],
    tokens: dict[int, str],
    *,
    best: Sequence[float] | None = None,
    candidates: Mapping[str, Sequence[float]] | None = None,
    rules: Sequence[SoftChoiceRule] = DEFAULT_SOFT_CHOICE_RULES,
) -> list[str]:
    """Greedy CTC decoding: merge repeated frames, then drop blanks and special tokens.

    `best` and `candidates` provide per-frame probabilities for the winning token and
    any configured `SoftChoiceRule` target phonemes. When a rule matches, the runner-up
    is attached as `"<winner>|<target>"`.
    """
    symbols: list[str] = []
    frame = 0
    for token_id, group in groupby(ids):
        start, frame = frame, frame + len(list(group))
        symbol = tokens[token_id]
        if token_id == BLANK_ID or symbol.startswith("<"):
            continue
        symbols.append(
            attach_soft_choices(
                symbol,
                best=best,
                candidates=candidates,
                start=start,
                end=frame,
                rules=rules,
            )
        )
    return symbols


class Wav2Vec2PhonemeRecognizer:
    """The Hugging Face phoneme model, loaded once on first use."""

    def __init__(self, *, rules: Sequence[SoftChoiceRule] = DEFAULT_SOFT_CHOICE_RULES) -> None:
        self.rules = tuple(rules)
        self._loaded: tuple[Any, Any, dict[int, str]] | None = None
        self._lock = threading.Lock()

    def _load(self) -> tuple[Any, Any, dict[int, str]]:
        with self._lock:
            if self._loaded is None:
                from huggingface_hub import hf_hub_download
                from transformers import AutoFeatureExtractor, Wav2Vec2ForCTC

                started = perf_counter()
                logger.info("Loading phonetic model %s...", MODEL_NAME)
                # The vocabulary is read directly: the tokenizer would need eSpeak installed.
                vocab_path = Path(hf_hub_download(MODEL_NAME, "vocab.json", local_files_only=True))
                vocab = json.loads(vocab_path.read_text(encoding="utf-8"))
                # Loaded by folder: given the Hub name, transformers contacts Hugging Face on
                # every start to look for a converted copy, even with local_files_only.
                model_dir = vocab_path.parent
                extractor = AutoFeatureExtractor.from_pretrained(model_dir, local_files_only=True)
                model = Wav2Vec2ForCTC.from_pretrained(model_dir, local_files_only=True)
                model.eval()
                tokens = {token_id: token for token, token_id in vocab.items()}
                self._loaded = (extractor, model, tokens)
                logger.info(
                    "Phonetic model %s ready in %.2fs",
                    MODEL_NAME,
                    perf_counter() - started,
                )
        return self._loaded

    def warmup(self) -> None:
        """Pre-load the phonetic model into memory."""
        self._load()

    def recognise(self, wav_bytes: bytes) -> list[str]:
        extractor, model, tokens = self._load()
        import torch

        inputs = extractor(
            read_wav(wav_bytes), sampling_rate=MODEL_SAMPLE_RATE, return_tensors="pt"
        )
        with torch.inference_mode():
            logits = model(**inputs).logits
        probabilities = logits[0].softmax(dim=-1)
        best, ids = probabilities.max(dim=-1)
        candidates = {
            phoneme: probabilities[:, token_ids].max(dim=-1).values.tolist()
            for phoneme, token_ids in rule_token_groups(tokens, self.rules).items()
        }
        return decode_ctc(
            ids.tolist(),
            tokens,
            best=best.tolist(),
            candidates=candidates,
            rules=self.rules,
        )
