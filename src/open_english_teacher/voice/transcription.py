"""A quick local transcript of a recording, shown while the tutor prepares its reply.

faster-whisper is optional (`requirements-phonetic.txt`) and imported on first use. The
model is read from the local cache only: run `scripts/download_phonetic_assets.py` once.
"""

import threading
from collections.abc import Callable
from typing import Any, Protocol

from open_english_teacher.pronunciation.recognizer import read_wav

WHISPER_MODEL = "small"


class SpokenTranscriber(Protocol):
    def transcribe(self, wav_bytes: bytes) -> str:
        """Return what was said, or "" if there is no speech."""
        ...


def _load_whisper() -> Any:
    from faster_whisper import WhisperModel

    return WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8", local_files_only=True)


class WhisperSpokenTranscriber:
    """Transcribes on this computer, in whatever language was spoken."""

    def __init__(self, load_model: Callable[[], Any] = _load_whisper) -> None:
        self._load_model = load_model
        self._model: Any = None
        self._lock = threading.Lock()

    def transcribe(self, wav_bytes: bytes) -> str:
        # Decoded here: faster-whisper's own decoder fails with recent versions of PyAV.
        import numpy as np

        samples = np.array(read_wav(wav_bytes), dtype=np.float32)
        with self._lock:
            if self._model is None:
                self._model = self._load_model()
            segments, _ = self._model.transcribe(samples)
            # Segments are produced lazily, so read them while holding the lock.
            return " ".join(segment.text.strip() for segment in segments).strip()
