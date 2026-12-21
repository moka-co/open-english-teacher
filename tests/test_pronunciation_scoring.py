from pathlib import Path

from open_english_teacher.pronunciation import score_sentence
from pronunciation_fakes import make_dictionary


def _score(tmp_path: Path, sentence: str, heard: str, **kwargs):
    return score_sentence(sentence, heard.split(), make_dictionary(tmp_path), **kwargs)


def test_score_sentence_when_all_phonemes_match_flags_no_word(tmp_path: Path) -> None:
    # Arrange
    heard = "ð ə ʃ ɪ p ɪ z b ɪ ɡ"

    # Act
    words = _score(tmp_path, "The ship is big.", heard)

    # Assert
    assert [word.word for word in words] == ["the", "ship", "is", "big"]
    assert [word.error for word in words] == [0.0, 0.0, 0.0, 0.0]
    assert not any(word.wrong for word in words)


def test_score_sentence_when_one_word_mispronounced_flags_only_that_word(tmp_path: Path) -> None:
    # Arrange
    heard = "ð ə ʃ iː p ɪ z b ɪ ɡ"

    # Act
    words = _score(tmp_path, "The ship is big", heard)

    # Assert
    assert [word.word for word in words if word.wrong] == ["ship"]
    ship = words[1]
    assert ship.error == 0.33
    assert ship.expected == "ʃ ɪ p"
    assert ship.heard == "ʃ iː p"


def test_score_sentence_when_vowel_added_at_word_end_flags_that_word(tmp_path: Path) -> None:
    # Arrange
    heard = "b ɪ ɡ ə k ʌ p"

    # Act
    words = _score(tmp_path, "big cup", heard)

    # Assert
    assert [(word.word, word.wrong) for word in words] == [("big", True), ("cup", False)]


def test_score_sentence_when_word_skipped_gives_it_full_error(tmp_path: Path) -> None:
    # Arrange
    heard = "ð ə b ɪ ɡ"

    # Act
    words = _score(tmp_path, "the ship big", heard)

    # Assert
    assert [word.error for word in words] == [0.0, 1.0, 0.0]
    assert words[1].heard == ""


def test_score_sentence_when_word_not_in_dictionary_marks_it_unchecked(tmp_path: Path) -> None:
    # Arrange
    heard = "m ɑː ɹ k ʌ p"

    # Act
    words = _score(tmp_path, "Mark cup", heard)

    # Assert
    assert words[0].error is None
    assert not words[0].wrong
    assert words[1].error == 0.0


def test_score_sentence_when_british_variant_used_accepts_it(tmp_path: Path) -> None:
    # Arrange
    heard = "ð i ʃ ɪ p"

    # Act
    words = _score(tmp_path, "the ship", heard)

    # Assert
    assert words[0].error == 0.0


def test_score_sentence_when_linking_r_before_vowel_accepts_it(tmp_path: Path) -> None:
    # Arrange
    heard = "k ɑː ɹ ɪ z"

    # Act
    words = _score(tmp_path, "car is", heard)

    # Assert
    assert [word.error for word in words] == [0.0, 0.0]


def test_score_sentence_when_r_pronounced_at_end_of_phrase_flags_the_word(tmp_path: Path) -> None:
    # Arrange
    heard = "b ɪ ɡ k ɑː r"

    # Act
    words = _score(tmp_path, "big car", heard)

    # Assert
    assert [word.word for word in words if word.wrong] == ["car"]


def test_score_sentence_when_error_equals_threshold_keeps_word_correct(tmp_path: Path) -> None:
    # Arrange
    heard = "s ɪ ŋ k"

    # Act
    words = _score(tmp_path, "think", heard)

    # Assert
    assert words[0].error == 0.25
    assert not words[0].wrong


def test_score_sentence_when_weak_vowel_heard_as_strut_flags_no_word(tmp_path: Path) -> None:
    # Arrange
    heard = "ʌ ʃ ɪ p ʌ v"

    # Act
    words = _score(tmp_path, "a ship of", heard)

    # Assert
    assert [word.error for word in words] == [0.0, 0.0, 0.0]


def test_score_sentence_when_strut_said_as_schwa_still_flags_the_word(tmp_path: Path) -> None:
    # Arrange
    heard = "k ə p"

    # Act
    words = _score(tmp_path, "cup", heard)

    # Assert
    assert words[0].wrong
