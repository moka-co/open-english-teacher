"""A quick local transcript of a recording, shown while the tutor prepares its reply.

faster-whisper is optional (`requirements-phonetic.txt`) and imported on first use. The
model is read from the local cache only: run `scripts/download_phonetic_assets.py` once.
"""

import logging
import threading
from collections.abc import Callable
from time import perf_counter
from typing import Any, Protocol

from open_english_teacher.pronunciation.recognizer import read_wav

WHISPER_MODEL = "small"
logger = logging.getLogger(__name__)


class SpokenTranscriber(Protocol):
    def transcribe(self, wav_bytes: bytes) -> str:
        """Return what was said, or "" if there is no speech."""


def _load_whisper() -> Any:
    from faster_whisper import WhisperModel

    return WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8", local_files_only=True)


class WhisperSpokenTranscriber:
    """Transcribes on this computer, in whatever language was spoken."""

    def __init__(self, load_model: Callable[[], Any] = _load_whisper) -> None:
        self._load_model = load_model
        self._model: Any = None
        self._lock = threading.Lock()

    def _ensure_model(self) -> Any:
        if self._model is None:
            started = perf_counter()
            logger.info("Loading Whisper '%s' transcription model...", WHISPER_MODEL)
            self._model = self._load_model()
            logger.info(
                "Whisper '%s' transcription model ready in %.2fs",
                WHISPER_MODEL,
                perf_counter() - started,
            )
        return self._model

    def warmup(self) -> None:
        """Pre-load Whisper into memory."""
        with self._lock:
            self._ensure_model()

    def transcribe(self, wav_bytes: bytes) -> str:
        # Decoded here: faster-whisper's own decoder fails with recent versions of PyAV.
        import numpy as np

        samples = np.array(read_wav(wav_bytes), dtype=np.float32)
        with self._lock:
            model = self._ensure_model()
            segments, _ = model.transcribe(samples)
            # Segments are produced lazily, so read them while holding the lock.
            return " ".join(segment.text.strip() for segment in segments).strip()
