from pathlib import Path

from open_english_teacher.pronunciation import score_sentence, use_spoken_examples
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


def test_score_sentence_when_small_word_is_wrong_expects_its_weak_form(tmp_path: Path) -> None:
    # Arrange
    heard = "ɛ ʃ ɪ p ɒ f ð ə k ʌ p"

    # Act
    words = _score(tmp_path, "A ship of the cup", heard)

    # Assert
    assert [(w.word, w.expected, w.example) for w in words if w.wrong] == [
        ("a", "ə", "a ship"),
        ("of", "ə v", "of the cup"),
    ]


def test_score_sentence_when_the_comes_before_a_vowel_expects_the_long_form(
    tmp_path: Path,
) -> None:
    # Arrange
    heard = "z ɑː ɪ z"

    # Act
    words = _score(tmp_path, "the is", heard)

    # Assert
    assert words[0].wrong
    assert words[0].expected == "ð iː"


def test_score_sentence_when_small_word_ends_the_sentence_allows_its_strong_form(
    tmp_path: Path,
) -> None:
    # Arrange
    heard = "ʃ ɪ p ɒ f"

    # Act
    words = _score(tmp_path, "ship of", heard)

    # Assert
    assert words[1].expected == "ɒ v"
    assert words[1].example is None


def test_score_sentence_when_strong_form_is_said_still_accepts_it(tmp_path: Path) -> None:
    # Arrange
    heard = "eɪ ʃ ɪ p"

    # Act
    words = _score(tmp_path, "a ship", heard)

    # Assert
    assert not words[0].wrong


def test_use_spoken_examples_when_small_word_was_wrong_plays_it_with_the_next_word(
    tmp_path: Path,
) -> None:
    # Arrange
    words = _score(tmp_path, "A big ship", "ɛ b iː ɡ ʃ ɪ p")

    # Act
    examples = use_spoken_examples(["a", "big", "ship"], words)

    # Assert
    assert examples == ["a big", "big", "ship"]
    assert use_spoken_examples(None, words) is None


def test_score_sentence_when_normal_variant_missing_from_dictionary_accepts_it(
    tmp_path: Path,
) -> None:
    # Arrange
    heard = "ɑː n uː ʃ ɪ p"

    # Act
    scores = _score(tmp_path, "our new ship", heard)

    # Assert
    assert [score.wrong for score in scores] == [False, False, False]


def test_score_sentence_when_new_is_wrong_advises_the_british_form(tmp_path: Path) -> None:
    # Arrange
    heard = "n a ʃ ɪ p"

    # Act
    scores = _score(tmp_path, "new ship", heard)

    # Assert
    assert scores[0].wrong
    assert scores[0].expected == "n j uː"


def test_score_sentence_when_short_o_is_a_close_second_accepts_it(tmp_path: Path) -> None:
    # Arrange
    heard = "tʃ ɑ|ɒ p"

    # Act
    scores = _score(tmp_path, "chop", heard)

    # Assert
    assert not scores[0].wrong
    assert scores[0].heard == "tʃ ɒ p"
    assert scores[0].model_heard == heard


def test_score_sentence_when_short_o_is_not_a_close_second_flags_the_word(tmp_path: Path) -> None:
    # Arrange
    heard = "tʃ ɑ p"

    # Act
    scores = _score(tmp_path, "chop", heard)

    # Assert
    assert scores[0].wrong
    assert scores[0].heard == "tʃ ɑ p"


def test_score_sentence_when_second_choice_is_not_expected_judges_the_first(
    tmp_path: Path,
) -> None:
    # Arrange
    heard = "k ɑː|ɒ k ʌ|ɒ p b ɑ|ɒ ɡ"

    # Act
    car, cup, big = _score(tmp_path, "car cup big", heard)

    # Assert
    assert (car.wrong, cup.wrong, big.wrong) == (False, False, True)
    assert big.heard == "b ɑ ɡ"


def test_score_sentence_when_word_is_wrong_shows_accepted_sounds_in_british_symbols(
    tmp_path: Path,
) -> None:
    # Arrange
    heard = "ʃ ɔ p"

    # Act
    scores = _score(tmp_path, "chop", heard)

    # Assert
    assert scores[0].wrong
    assert scores[0].expected == "tʃ ɒ p"
    assert scores[0].heard == "ʃ ɒ p"
