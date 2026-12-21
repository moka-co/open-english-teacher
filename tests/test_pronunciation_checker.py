from pathlib import Path

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel

from open_english_teacher.prompts import load_prompt
from open_english_teacher.pronunciation import (
    BritfoneDictionary,
    LLMTranscriber,
    LLMWordSplitter,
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


def test_llm_word_splitter_when_reply_has_separators_returns_segments() -> None:
    # Arrange
    splitter = LLMWordSplitter(model=FakeListChatModel(responses=["b ɪ g | k ʌ p"]))

    # Act
    segments = splitter(["big", "cup"], "b ɪ g k ʌ p".split())

    # Assert
    assert segments == [["b", "ɪ", "g"], ["k", "ʌ", "p"]]


def test_llm_word_splitter_when_model_fails_returns_none() -> None:
    # Arrange
    splitter = LLMWordSplitter(model=FakeListChatModel(responses=[]))

    # Act
    segments = splitter(["big"], ["b"])

    # Assert
    assert segments is None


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
