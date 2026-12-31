"""British English TTS synthesizer and normalized permanent disk cache."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import threading
from collections.abc import Iterable
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import perf_counter
from typing import Literal, Protocol

logger = logging.getLogger(__name__)

DEFAULT_TTS_VOICE = "en-GB-SoniaNeural"
MAX_PRONUNCIATION_TEXT_LENGTH = 300

_QUOTE_PAIRS = ('""', "''", "“”", "‘’")
_EDGE_PUNCTUATION = '.,!?;:"“”‘’()[]—–-…'
_NON_SLUG_CHARS = re.compile(r"[^a-z0-9]+")


class InvalidPronunciationTextError(ValueError):
    """Raised when requested pronunciation text is empty, non-alphabetic, or too long."""


class SpeechSynthesisError(RuntimeError):
    """Raised when TTS synthesis fails or produces empty audio."""


class SpeechSynthesizer(Protocol):
    """Protocol for synthesizing British English speech bytes from text."""

    def synthesize(self, text: str) -> bytes:
        """Return MP3 audio bytes for the given English word or phrase."""


class EdgeTtsSynthesizer:
    """Online British neural TTS via Microsoft Edge's Read Aloud service (`edge-tts`)."""

    async def _synthesize_async(self, text: str) -> bytes:
        import edge_tts

        stream = edge_tts.Communicate(text, DEFAULT_TTS_VOICE).stream()
        return b"".join([chunk["data"] async for chunk in stream if chunk["type"] == "audio"])

    def synthesize(self, text: str) -> bytes:
        """Synthesize MP3 bytes using `edge-tts`, raising SpeechSynthesisError on failure."""
        try:
            audio_bytes = asyncio.run(self._synthesize_async(text))
        except Exception as exc:
            raise SpeechSynthesisError(f"Failed to synthesize pronunciation audio: {exc}") from exc
        if not audio_bytes:
            raise SpeechSynthesisError("Pronunciation synthesizer returned empty audio.")
        return audio_bytes


def normalize_pronunciation_text(raw_text: str) -> tuple[Literal["word", "phrase"], str]:
    """Normalize text for cache reuse and classify as a single word or multi-word phrase."""
    cleaned = raw_text.strip()
    while len(cleaned) >= 2 and cleaned[0] + cleaned[-1] in _QUOTE_PAIRS:
        cleaned = cleaned[1:-1].strip()
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        raise InvalidPronunciationTextError("Provide an English word or phrase to pronounce.")
    if len(cleaned) > MAX_PRONUNCIATION_TEXT_LENGTH:
        raise InvalidPronunciationTextError(
            f"Text is too long (maximum {MAX_PRONUNCIATION_TEXT_LENGTH} characters)."
        )
    if not any(ch.isalpha() for ch in cleaned):
        raise InvalidPronunciationTextError("Text must contain at least one English letter.")

    word_candidate = cleaned.strip(_EDGE_PUNCTUATION)
    if " " not in word_candidate:
        return "word", word_candidate.lower()
    return "phrase", cleaned.lower()


class PronunciationAudioCache:
    """Permanent atomic MP3 cache under `<data_dir>/tts/{words,phrases}/`."""

    def __init__(self, data_dir: Path | str, synthesizer: SpeechSynthesizer | None = None) -> None:
        self.data_dir = Path(data_dir)
        self.synthesizer = synthesizer
        self._locks_guard = threading.Lock()
        self._path_locks: dict[Path, threading.Lock] = {}
        self._executor: ThreadPoolExecutor | None = None

    def _resolve_target(self, raw_text: str) -> tuple[Path, Literal["word", "phrase"], str]:
        kind, normalized = normalize_pronunciation_text(raw_text)
        digest_length = 8 if kind == "word" else 12
        digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()[:digest_length]
        ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
        slug = _NON_SLUG_CHARS.sub("_", ascii_text).strip("_")[:32] or "clip"
        mp3_path = self.data_dir / "tts" / f"{kind}s" / f"{slug}_{digest}.mp3"
        return mp3_path, kind, normalized

    def _lock_for(self, mp3_path: Path) -> threading.Lock:
        with self._locks_guard:
            return self._path_locks.setdefault(mp3_path, threading.Lock())

    def _get_executor(self) -> ThreadPoolExecutor:
        with self._locks_guard:
            if self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="tts-preload")
            return self._executor

    def _preload_one(self, raw_text: str) -> None:
        try:
            self.get_or_create(raw_text)
        except Exception as exc:
            logger.warning("Background TTS preload failed for %r: %s", raw_text, exc)

    def preload(self, texts: Iterable[str]) -> list[Future[None]]:
        """Schedule background synthesis for any uncached, valid items."""
        if self.synthesizer is None:
            return []
        seen_paths: set[Path] = set()
        futures: list[Future[None]] = []
        for raw_text in texts:
            try:
                mp3_path, _, _ = self._resolve_target(raw_text)
            except InvalidPronunciationTextError:
                continue
            if mp3_path in seen_paths:
                continue
            seen_paths.add(mp3_path)
            if mp3_path.is_file() and mp3_path.stat().st_size > 0:
                continue
            futures.append(self._get_executor().submit(self._preload_one, raw_text))
        return futures

    def get_or_create(self, raw_text: str) -> tuple[Path, Literal["word", "phrase"], bool]:
        """Return `(mp3_path, kind, cached)`, synthesizing atomically on a cache miss."""
        mp3_path, kind, normalized = self._resolve_target(raw_text)
        if mp3_path.is_file() and mp3_path.stat().st_size > 0:
            return mp3_path, kind, True

        with self._lock_for(mp3_path):
            if mp3_path.is_file() and mp3_path.stat().st_size > 0:
                return mp3_path, kind, True

            if self.synthesizer is None:
                raise SpeechSynthesisError("Pronunciation audio service is not configured.")
            started = perf_counter()
            logger.info("Synthesizing British TTS %s: %r", kind, normalized)
            audio_bytes = self.synthesizer.synthesize(normalized)
            logger.info("Synthesized British TTS %s in %.2fs", kind, perf_counter() - started)
            if not audio_bytes:
                raise SpeechSynthesisError("Pronunciation synthesizer returned empty audio.")

            mp3_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path: Path | None = None
            try:
                with NamedTemporaryFile(
                    dir=mp3_path.parent, prefix=f".{mp3_path.stem}_", suffix=".tmp", delete=False
                ) as tmp_file:
                    tmp_path = Path(tmp_file.name)
                    tmp_file.write(audio_bytes)
                tmp_path.replace(mp3_path)
            except Exception as exc:
                if tmp_path is not None:
                    tmp_path.unlink(missing_ok=True)
                raise SpeechSynthesisError(
                    f"Failed to write cached pronunciation audio: {exc}"
                ) from exc
            return mp3_path, kind, False
