from pathlib import Path

import pytest

from open_english_teacher.voice.tts import (
    InvalidPronunciationTextError,
    PronunciationAudioCache,
    SpeechSynthesisError,
    normalize_pronunciation_text,
)


class FakeSpeechSynthesizer:
    """Fake synthesizer that records calls and returns deterministic MP3 bytes."""

    def __init__(
        self,
        payload: bytes = b"ID3fake-mp3-bytes",
        error: Exception | None = None,
    ) -> None:
        self.payload = payload
        self.error = error
        self.calls: list[str] = []

    def synthesize(self, text: str) -> bytes:
        self.calls.append(text)
        if self.error is not None:
            raise self.error
        return self.payload


def test_normalize_pronunciation_text_when_word_has_punctuation_or_caps_normalizes_to_lowercase_word() -> (  # noqa: E501
    None
):
    # Arrange
    raw_thought = "  “Thought,” "
    raw_contraction = "Don't!"

    # Act
    kind_thought, norm_thought = normalize_pronunciation_text(raw_thought)
    kind_contraction, norm_contraction = normalize_pronunciation_text(raw_contraction)

    # Assert
    assert (kind_thought, norm_thought) == ("word", "thought")
    assert (kind_contraction, norm_contraction) == ("word", "don't")


def test_normalize_pronunciation_text_when_multi_word_sentence_preserves_internal_punctuation() -> (
    None
):
    # Arrange
    raw_phrase = '  "Could   you check, please?"  '

    # Act
    kind, normalized = normalize_pronunciation_text(raw_phrase)

    # Assert
    assert kind == "phrase"
    assert normalized == "could you check, please?"


@pytest.mark.parametrize(
    "bad_text",
    [
        "",
        "   ",
        '""',
        "12345!?",
        "...",
        "a" * 301,
    ],
)
def test_normalize_pronunciation_text_when_empty_or_no_letters_or_too_long_raises_invalid_error(
    bad_text: str,
) -> None:
    # Arrange & Act & Assert
    with pytest.raises(InvalidPronunciationTextError):
        normalize_pronunciation_text(bad_text)


def test_pronunciation_cache_when_same_word_requested_twice_synthesizes_once_and_reuses_disk_file(
    tmp_path: Path,
) -> None:
    # Arrange
    synth = FakeSpeechSynthesizer(payload=b"MP3DATA-THOUGHT")
    cache = PronunciationAudioCache(data_dir=tmp_path, synthesizer=synth)

    # Act
    first_path, first_kind, first_cached = cache.get_or_create("Thought,")
    second_path, second_kind, second_cached = cache.get_or_create("thought")

    # Assert
    assert first_kind == "word"
    assert second_kind == "word"
    assert first_cached is False
    assert second_cached is True
    assert first_path == second_path
    assert first_path.parent == tmp_path / "tts" / "words"
    assert first_path.suffix == ".mp3"
    assert first_path.read_bytes() == b"MP3DATA-THOUGHT"
    assert synth.calls == ["thought"]


def test_pronunciation_cache_when_phrase_requested_twice_reuses_cached_phrase_file(
    tmp_path: Path,
) -> None:
    # Arrange
    synth = FakeSpeechSynthesizer(payload=b"MP3DATA-PHRASE")
    cache = PronunciationAudioCache(data_dir=tmp_path, synthesizer=synth)

    # Act
    first_path, first_kind, first_cached = cache.get_or_create("  Could you check,   please? ")
    second_path, second_kind, second_cached = cache.get_or_create("could you check, please?")

    # Assert
    assert first_kind == "phrase"
    assert second_kind == "phrase"
    assert first_cached is False
    assert second_cached is True
    assert first_path == second_path
    assert first_path.parent == tmp_path / "tts" / "phrases"
    assert first_path.suffix == ".mp3"
    assert first_path.read_bytes() == b"MP3DATA-PHRASE"
    assert synth.calls == ["could you check, please?"]


def test_pronunciation_cache_when_synthesizer_fails_raises_synthesis_error_and_leaves_no_partial_file(  # noqa: E501
    tmp_path: Path,
) -> None:
    # Arrange
    failing_synth = FakeSpeechSynthesizer(error=SpeechSynthesisError("network offline"))
    cache = PronunciationAudioCache(data_dir=tmp_path, synthesizer=failing_synth)

    # Act & Assert
    with pytest.raises(SpeechSynthesisError):
        cache.get_or_create("thought")

    words_dir = tmp_path / "tts" / "words"
    if words_dir.exists():
        assert list(words_dir.iterdir()) == []
