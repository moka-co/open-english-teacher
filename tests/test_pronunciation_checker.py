from pathlib import Path

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from open_english_teacher.prompts import load_prompt
from open_english_teacher.pronunciation import (
    BritfoneDictionary,
    LLMTranscriber,
    PronunciationChecker,
    PronunciationReport,
    WordScore,
    format_report,
)
from open_english_teacher.pronunciation.recognizer import decode_ctc, resample
from pronunciation_fakes import FakeRecognizer, FakeTranscriber, make_dictionary


def _checker(tmp_path: Path, recognizer: FakeRecognizer, sentence: str) -> PronunciationChecker:
    dictionary = make_dictionary(tmp_path)
    return PronunciationChecker(
        recognizer=recognizer,
        transcriber=FakeTranscriber(sentence),
        load_dictionary=lambda: dictionary,
    )


def test_check_when_word_mispronounced_reports_it_per_word(tmp_path: Path) -> None:
    # Arrange
    checker = _checker(tmp_path, FakeRecognizer("ʃ iː p ɪ z b ɪ ɡ"), "Ship is big")

    # Act
    report = checker.check(b"wav", tutor_message="Say: ship is big")

    # Assert
    assert report.status == "checked"
    assert report.sentence == "Ship is big"
    assert [word.word for word in report.words if word.wrong] == ["ship"]


def test_check_when_no_english_heard_skips_scoring(tmp_path: Path) -> None:
    # Arrange
    checker = _checker(tmp_path, FakeRecognizer("tʃ a o"), "")

    # Act
    report = checker.check(b"wav", tutor_message=None)

    # Assert
    assert report.status == "no_english"
    assert report.words == []


def test_check_when_recognizer_fails_returns_unavailable(tmp_path: Path) -> None:
    # Arrange
    recognizer = FakeRecognizer("", error=ImportError("torch is not installed"))
    checker = _checker(tmp_path, recognizer, "ship")

    # Act
    report = checker.check(b"wav", tutor_message=None)

    # Assert
    assert report.status == "unavailable"
    assert report.words == []


def test_check_when_dictionary_missing_returns_unavailable_without_transcribing(
    tmp_path: Path,
) -> None:
    # Arrange
    transcriber = FakeTranscriber("ship")
    checker = PronunciationChecker(
        recognizer=FakeRecognizer("ʃ ɪ p"),
        transcriber=transcriber,
        load_dictionary=lambda: BritfoneDictionary.from_file(tmp_path / "missing.csv"),
    )

    # Act
    report = checker.check(b"wav", tutor_message=None)

    # Assert
    assert report.status == "unavailable"
    assert transcriber.contexts == []


def test_format_report_when_word_wrong_lists_each_verdict() -> None:
    # Arrange
    report = PronunciationReport(
        status="checked",
        sentence="Mark ship big",
        words=[
            WordScore(word="mark", error=None, wrong=False, expected="", heard="m ɑː k"),
            WordScore(word="ship", error=0.33, wrong=True, expected="ʃ ɪ p", heard="ʃ iː p"),
            WordScore(word="big", error=0.0, wrong=False, expected="b ɪ g", heard="b ɪ g"),
        ],
    )

    # Act
    text = format_report(report)

    # Assert
    assert "- ship: MISPRONOUNCED (expected /ʃ ɪ p/, heard /ʃ iː p/)" in text
    assert "- big: OK" in text
    assert "- mark: NOT CHECKED" in text


@pytest.mark.parametrize("status", ["unavailable", "no_english"])
def test_format_report_when_not_checked_forbids_judgement(status: str) -> None:
    # Arrange
    report = PronunciationReport(status=status)

    # Act
    text = format_report(report)

    # Assert
    assert "Do not judge" in text


def test_llm_transcriber_when_reply_quoted_returns_plain_sentence() -> None:
    # Arrange
    transcriber = LLMTranscriber(model=FakeListChatModel(responses=['"The ship is big."']))

    # Act
    sentence = transcriber.transcribe(b"wav", tutor_message="Say: The ship is big.")

    # Assert
    assert sentence == "The ship is big."


def test_decode_ctc_when_frames_repeat_collapses_and_drops_blanks() -> None:
    # Arrange
    tokens = {0: "<pad>", 3: "<unk>", 5: "ʃ", 6: "ɪ", 7: "p"}

    # Act
    phonemes = decode_ctc([0, 5, 5, 0, 6, 6, 3, 7, 7, 0, 7], tokens)

    # Assert
    assert phonemes == ["ʃ", "ɪ", "p", "p"]


def test_resample_when_rate_is_48k_averages_down_to_16k() -> None:
    # Arrange
    samples = [0.0, 0.3, 0.6, 0.9, 0.9, 0.9]

    # Act
    resampled = resample(samples, 48000, 16000)

    # Assert
    assert resampled == pytest.approx([0.3, 0.9])


def test_load_prompt_when_transcribing_asks_for_words_beyond_the_proposed_sentence() -> None:
    # Arrange
    tutor_message = "Say: The ship is big."

    # Act
    prompt = load_prompt("transcribe_intended", tutor_message=tutor_message)

    # Assert
    assert tutor_message in prompt
    assert "every other word they said" in prompt


def test_check_when_transcript_has_more_words_than_sounds_is_unavailable(tmp_path: Path) -> None:
    # Arrange: the model described the task instead of writing what was said
    leaked = "The ship is big. The ship is big. Is the ship big? The car is red."
    checker = _checker(tmp_path, FakeRecognizer("ʃ ɪ p ɪ z b ɪ ɡ"), leaked)

    # Act
    report = checker.check(b"wav", tutor_message=None)

    # Assert
    assert report.status == "unavailable"
    assert report.words == []


@pytest.mark.parametrize(
    ("transcript", "scored"),
    [
        ("The sheep is big", "The ship is big"),
        ("the ship is pig.", "the ship is big."),
        ("The the ship is big", "The the ship is big"),
        ("The ship is", "The ship is"),
        ("the ship ship big", "the ship ship big"),
        ("Is the car red?", "Is the car red?"),
    ],
)
def test_check_when_practice_sentence_is_read_scores_its_words(
    tmp_path: Path, transcript: str, scored: str
) -> None:
    # Arrange
    checker = _checker(tmp_path, FakeRecognizer("ð ə ʃ ɪ p ɪ z b ɪ ɡ"), transcript)

    # Act
    report = checker.check(b"wav", tutor_message=None, sentence="The ship is big.")

    # Assert
    assert report.sentence == scored


@pytest.mark.parametrize(
    ("vowel", "best", "short_o", "expected"),
    [
        ("ɑ", 0.35, 0.28, "ɑ|ɒ"),
        ("o", 0.40, 0.20, "o|ɒ"),
        ("ɑ", 0.36, 0.14, "ɑ"),
        ("ɔ", 0.50, 0.50, "ɔ"),
        ("p", 0.40, 0.40, "p"),
    ],
)
def test_decode_ctc_when_short_o_is_second_choice_keeps_it_if_close(
    vowel: str, best: float, short_o: float, expected: str
) -> None:
    # Arrange: two frames of one sound, then a blank
    tokens = {0: "<pad>", 1: vowel}

    # Act
    symbols = decode_ctc(
        [1, 1, 0], tokens, best=[0.1, best, 0.9], candidates={"ɒ": [short_o, 0.0, 0.8]}
    )

    # Assert
    assert symbols == [expected]
