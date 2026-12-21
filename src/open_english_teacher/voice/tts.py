"""British English TTS synthesizer and normalized permanent disk cache."""

from __future__ import annotations

import asyncio
import hashlib
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal, Protocol

DEFAULT_TTS_VOICE = "en-GB-SoniaNeural"
MAX_PRONUNCIATION_TEXT_LENGTH = 300

_QUOTE_PAIRS = (
    ('"', '"'),
    ("'", "'"),
    ("“", "”"),
    ("‘", "’"),
)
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
        ...


class EdgeTtsSynthesizer:
    """Online British neural TTS via Microsoft Edge's Read Aloud service (`edge-tts`)."""

    def __init__(self, voice: str = DEFAULT_TTS_VOICE) -> None:
        self.voice = voice

    async def _synthesize_async(self, text: str) -> bytes:
        import edge_tts

        communicate = edge_tts.Communicate(text, self.voice)
        chunks: list[bytes] = []
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                data = chunk.get("data")
                if isinstance(data, (bytes, bytearray)) and data:
                    chunks.append(bytes(data))
        return b"".join(chunks)

    def synthesize(self, text: str) -> bytes:
        """Synthesize MP3 bytes using `edge-tts`, raising SpeechSynthesisError on failure."""
        try:
            audio_bytes = asyncio.run(self._synthesize_async(text))
        except Exception as exc:
            raise SpeechSynthesisError(f"Failed to synthesize pronunciation audio: {exc}") from exc

        if not audio_bytes:
            raise SpeechSynthesisError("Pronunciation synthesizer returned empty audio.")
        return audio_bytes


def _strip_matching_quotes(text: str) -> str:
    cleaned = text.strip()
    while len(cleaned) >= 2:
        pair = (cleaned[0], cleaned[-1])
        if pair in _QUOTE_PAIRS:
            cleaned = cleaned[1:-1].strip()
        else:
            break
    return cleaned


def normalize_pronunciation_text(raw_text: str) -> tuple[Literal["word", "phrase"], str]:
    """Normalize text for cache reuse and classify as a single word or multi-word phrase."""
    cleaned = " ".join(_strip_matching_quotes(raw_text).split())
    if not cleaned:
        raise InvalidPronunciationTextError("Provide an English word or phrase to pronounce.")
    if len(cleaned) > MAX_PRONUNCIATION_TEXT_LENGTH:
        raise InvalidPronunciationTextError(
            f"Text is too long (maximum {MAX_PRONUNCIATION_TEXT_LENGTH} characters)."
        )
    if not any(ch.isalpha() for ch in cleaned):
        raise InvalidPronunciationTextError("Text must contain at least one English letter.")

    word_candidate = cleaned.strip(_EDGE_PUNCTUATION)
    if word_candidate and " " not in word_candidate and any(ch.isalpha() for ch in word_candidate):
        return ("word", word_candidate.lower())
    return ("phrase", cleaned.lower())


def _build_slug(normalized_text: str) -> str:
    ascii_text = normalized_text.encode("ascii", "ignore").decode("ascii")
    slug = _NON_SLUG_CHARS.sub("_", ascii_text).strip("_")[:32]
    return slug or "clip"


class PronunciationAudioCache:
    """Permanent atomic MP3 cache under `<data_dir>/tts/{words,phrases}/`."""

    def __init__(
        self,
        data_dir: Path | str,
        synthesizer: SpeechSynthesizer | None = None,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.synthesizer = synthesizer

    def resolve_path(self, raw_text: str) -> tuple[Path, Literal["word", "phrase"], str]:
        """Compute the normalized cache path, kind, and normalized text without synthesizing."""
        kind, normalized = normalize_pronunciation_text(raw_text)
        digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        slug = _build_slug(normalized)
        if kind == "word":
            target_dir = self.data_dir / "tts" / "words"
            filename = f"{slug}_{digest[:8]}.mp3"
        else:
            target_dir = self.data_dir / "tts" / "phrases"
            filename = f"{slug}_{digest[:12]}.mp3"
        return target_dir / filename, kind, normalized

    def get_or_create(self, raw_text: str) -> tuple[Path, Literal["word", "phrase"], bool]:
        """Return `(mp3_path, kind, cached)`, synthesizing atomically on a cache miss."""
        mp3_path, kind, normalized = self.resolve_path(raw_text)
        if mp3_path.is_file() and mp3_path.stat().st_size > 0:
            return mp3_path, kind, True

        if self.synthesizer is None:
            raise SpeechSynthesisError("Pronunciation audio service is not configured.")

        audio_bytes = self.synthesizer.synthesize(normalized)
        if not audio_bytes:
            raise SpeechSynthesisError("Pronunciation synthesizer returned empty audio.")

        mp3_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with NamedTemporaryFile(
                mode="wb",
                dir=mp3_path.parent,
                prefix=f".{mp3_path.stem}_",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(audio_bytes)
            tmp_path.replace(mp3_path)
        except Exception as exc:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)
            if isinstance(exc, SpeechSynthesisError):
                raise
            raise SpeechSynthesisError(
                f"Failed to write cached pronunciation audio: {exc}"
            ) from exc

        return mp3_path, kind, False
