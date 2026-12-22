from __future__ import annotations

from collections.abc import Sequence

from pydantic import BaseModel, ConfigDict

from open_english_teacher.pronunciation.models import WordScore

MAX_WRONG_WORDS_PER_BLOCK = 3
SHORT_SENTENCE_MAX_WORDS = 6


class CorrectionBlock(BaseModel):
    """A contiguous slice of a scored sentence containing up to three wrong words."""

    model_config = ConfigDict(frozen=True)

    start_index: int
    end_index: int
    wrong_indices: tuple[int, ...]
    words: tuple[WordScore, ...]

    @property
    def wrong_words(self) -> tuple[WordScore, ...]:
        return tuple(w for w in self.words if w.wrong)

    @property
    def text(self) -> str:
        return " ".join(w.word for w in self.words)


def group_wrong_words(
    words: Sequence[WordScore],
    *,
    context_words: int = 2,
) -> list[CorrectionBlock]:
    """Group mispronounced words into non-overlapping correction blocks of at most 3."""
    n = len(words)
    wrong_indices = [i for i, score in enumerate(words) if score.wrong]
    if not wrong_indices:
        return []

    if n <= SHORT_SENTENCE_MAX_WORDS:
        distance_groups = [wrong_indices]
    else:
        first = [i for i in wrong_indices if (i * 3) // n == 0]
        middle = [i for i in wrong_indices if (i * 3) // n == 1]
        last = [i for i in wrong_indices if (i * 3) // n == 2]
        if first and last:
            left = list(first)
            right_middle: list[int] = []
            for m in middle:
                if m - first[-1] <= last[0] - m:
                    left.append(m)
                else:
                    right_middle.append(m)
            distance_groups = [left, [*right_middle, *last]]
        else:
            distance_groups = [wrong_indices]

    chunks = [
        group[k : k + MAX_WRONG_WORDS_PER_BLOCK]
        for group in distance_groups
        for k in range(0, len(group), MAX_WRONG_WORDS_PER_BLOCK)
    ]

    blocks: list[CorrectionBlock] = []
    prev_end = -1
    for idx, chunk in enumerate(chunks):
        min_start = 0 if idx == 0 else prev_end + 1
        start = max(min_start, chunk[0] - context_words)
        if idx + 1 < len(chunks):
            end = min(n - 1, chunk[-1] + context_words, (chunk[-1] + chunks[idx + 1][0]) // 2)
        else:
            end = min(n - 1, chunk[-1] + context_words)
        blocks.append(
            CorrectionBlock(
                start_index=start,
                end_index=end,
                wrong_indices=tuple(chunk),
                words=tuple(words[start : end + 1]),
            )
        )
        prev_end = end

    return blocks
