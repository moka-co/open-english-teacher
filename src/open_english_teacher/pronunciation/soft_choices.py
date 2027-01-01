"""Declarative soft-probability fallback rules for CTC phoneme decoding.

When `wav2vec2` is uncertain between the winning phoneme and a British target phoneme,
a `SoftChoiceRule` lets `decode_ctc` attach the runner-up as `"<winner>|<target>"` if
its frame probability reaches `min_share * peak_best` within that CTC run.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

from open_english_teacher.pronunciation.phonemes import (
    HEARD_EQUIVALENTS,
    SECOND_CHOICE,
    VOWELS,
    from_model,
)

WinnerFilter = Literal["vowel", "consonant", "any"] | frozenset[str]


@dataclass(frozen=True)
class SoftChoiceRule:
    """Rule for attaching a close runner-up phoneme to a CTC frame run."""

    phoneme: str
    min_share: float
    when_winner: WinnerFilter = "any"
    reason: str = ""

    def __post_init__(self) -> None:
        if (
            not self.phoneme
            or SECOND_CHOICE in self.phoneme
            or any(ch.isspace() for ch in self.phoneme)
        ):
            raise ValueError("phoneme must be a single non-empty symbol without '|' or spaces.")
        if not 0.0 < self.min_share <= 1.0:
            raise ValueError("min_share must be in (0.0, 1.0].")
        if not self.reason.strip():
            raise ValueError("reason must be a non-empty explanation.")
        if not isinstance(self.when_winner, frozenset) and self.when_winner not in (
            "vowel",
            "consonant",
            "any",
        ):
            raise ValueError("when_winner must be 'vowel', 'consonant', 'any', or a frozenset.")

    def applies_to_winner(self, winner_symbol: str) -> bool:
        """Return whether this rule may attach a fallback to `winner_symbol`."""
        converted = from_model(winner_symbol)
        if len(converted) != 1:
            return False
        winner_phoneme = converted[0]
        if winner_phoneme == self.phoneme or self.phoneme in HEARD_EQUIVALENTS.get(
            winner_phoneme, frozenset()
        ):
            return False
        is_vowel = bool(winner_phoneme) and winner_phoneme[0] in VOWELS
        if self.when_winner == "vowel":
            return is_vowel
        if self.when_winner == "consonant":
            return not is_vowel
        if self.when_winner == "any":
            return True
        return winner_phoneme in self.when_winner or winner_symbol in self.when_winner


DEFAULT_SOFT_CHOICE_RULES: tuple[SoftChoiceRule, ...] = (
    SoftChoiceRule(
        phoneme="ɒ",
        min_share=0.5,
        when_winner="vowel",
        reason=(
            "wav2vec2 is uncertain about the British short 'o' even on RP voices; "
            "a 0.5 share accepts close British readings while still rejecting American /ɑ/."
        ),
    ),
)


def token_ids_for_rule(rule: SoftChoiceRule, tokens: Mapping[int, str]) -> list[int]:
    """Return vocabulary token IDs whose normalized symbol matches `rule.phoneme`."""
    return [
        token_id
        for token_id, token in tokens.items()
        if not token.startswith("<") and from_model(token) == (rule.phoneme,)
    ]


def rule_token_groups(
    tokens: Mapping[int, str],
    rules: Sequence[SoftChoiceRule] = DEFAULT_SOFT_CHOICE_RULES,
) -> dict[str, list[int]]:
    """Map each active rule's phoneme to its matching vocabulary token IDs."""
    groups: dict[str, list[int]] = {}
    for rule in rules:
        if rule.phoneme in groups:
            continue
        ids = token_ids_for_rule(rule, tokens)
        if ids:
            groups[rule.phoneme] = ids
    return groups


def attach_soft_choices(
    winner_symbol: str,
    *,
    best: Sequence[float] | None,
    candidates: Mapping[str, Sequence[float]] | None,
    start: int,
    end: int,
    rules: Sequence[SoftChoiceRule] = DEFAULT_SOFT_CHOICE_RULES,
) -> str:
    """Append close runner-up phonemes from `rules` to `winner_symbol` for frames `[start, end)`."""
    if not best or not candidates or start >= end:
        return winner_symbol
    peak_best = max(best[start:end])
    if peak_best <= 0.0:
        return winner_symbol
    chosen: list[str] = []
    for rule in rules:
        if rule.phoneme in chosen or not rule.applies_to_winner(winner_symbol):
            continue
        track = candidates.get(rule.phoneme)
        if track and max(track[start:end]) >= rule.min_share * peak_best:
            chosen.append(rule.phoneme)
    if not chosen:
        return winner_symbol
    return SECOND_CHOICE.join([winner_symbol, *chosen])
