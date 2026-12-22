from __future__ import annotations

from open_english_teacher.pronunciation import (
    CorrectionBlock,
    PronunciationReport,
    WordScore,
    format_report,
    group_wrong_words,
)


def _make_words(total: int, wrong_indices: set[int]) -> list[WordScore]:
    words: list[WordScore] = []
    for i in range(total):
        is_wrong = i in wrong_indices
        words.append(
            WordScore(
                word=f"w{i}",
                expected="tɛst",
                heard="tæst" if is_wrong else "tɛst",
                error=1.0 if is_wrong else 0.0,
                wrong=is_wrong,
            )
        )
    return words


def test_group_wrong_words_when_no_word_wrong_returns_empty_list() -> None:
    # Arrange
    words = _make_words(6, set())

    # Act
    blocks = group_wrong_words(words)

    # Assert
    assert blocks == []


def test_group_wrong_words_when_short_sentence_has_distant_errors_keeps_single_block() -> None:
    # Arrange
    words = _make_words(6, {0, 5})

    # Act
    blocks = group_wrong_words(words)

    # Assert
    assert len(blocks) == 1
    assert isinstance(blocks[0], CorrectionBlock)
    assert blocks[0].wrong_indices == (0, 5)
    assert blocks[0].start_index == 0
    assert blocks[0].end_index == 5


def test_group_wrong_words_when_first_and_last_thirds_have_errors_splits_into_two_blocks() -> None:
    # Arrange
    words = _make_words(15, {1, 13})

    # Act
    blocks = group_wrong_words(words, context_words=2)

    # Assert
    assert len(blocks) == 2
    assert blocks[0].wrong_indices == (1,)
    assert blocks[0].start_index == 0
    assert blocks[0].end_index == 3
    assert blocks[1].wrong_indices == (13,)
    assert blocks[1].start_index == 11
    assert blocks[1].end_index == 14
    assert blocks[0].end_index < blocks[1].start_index


def test_group_wrong_words_when_only_first_and_middle_thirds_have_errors_keeps_single_block() -> (
    None
):
    # Arrange
    words = _make_words(15, {1, 7})

    # Act
    blocks = group_wrong_words(words)

    # Assert
    assert len(blocks) == 1
    assert blocks[0].wrong_indices == (1, 7)


def test_group_wrong_words_when_middle_third_error_present_joins_nearest_block() -> None:
    # Arrange
    words_left = _make_words(15, {1, 6, 13})
    words_right = _make_words(15, {1, 9, 13})

    # Act
    blocks_left = group_wrong_words(words_left)
    blocks_right = group_wrong_words(words_right)

    # Assert
    assert [b.wrong_indices for b in blocks_left] == [(1, 6), (13,)]
    assert [b.wrong_indices for b in blocks_right] == [(1,), (9, 13)]


def test_group_wrong_words_when_more_than_three_close_errors_caps_blocks_at_three() -> None:
    # Arrange
    words = _make_words(7, {1, 2, 3, 4, 5})

    # Act
    blocks = group_wrong_words(words)

    # Assert
    assert [b.wrong_indices for b in blocks] == [(1, 2, 3), (4, 5)]
    assert blocks[0].end_index < blocks[1].start_index


def test_format_report_when_four_words_wrong_marks_at_most_three_mispronounced_and_defers_rest() -> (  # noqa: E501
    None
):
    # Arrange
    words = _make_words(5, {0, 1, 2, 3})
    report = PronunciationReport(
        status="checked",
        sentence=" ".join(w.word for w in words),
        words=words,
        wrong_count=4,
    )

    # Act
    formatted = format_report(report)

    # Assert
    lines = formatted.splitlines()
    mispronounced_lines = [line for line in lines if ": MISPRONOUNCED" in line]
    deferred_lines = [line for line in lines if ": DEFERRED" in line]
    assert len(mispronounced_lines) == 3
    assert len(deferred_lines) == 1
    assert "- w3: DEFERRED" in formatted
    assert "- w3: MISPRONOUNCED" not in formatted
    assert "- w3: OK" not in formatted
