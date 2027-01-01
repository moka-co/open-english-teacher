from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from open_english_teacher.pronunciation import (
    DEFAULT_SOFT_CHOICE_RULES,
    BritfoneDictionary,
    SoftChoiceRule,
    score_sentence,
)
from open_english_teacher.pronunciation.recognizer import decode_ctc
from open_english_teacher.pronunciation.soft_choices import (
    attach_soft_choices,
    rule_token_groups,
    token_ids_for_rule,
)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"phoneme": "", "min_share": 0.5, "reason": "empty phoneme"},
        {"phoneme": "ɑ|ɒ", "min_share": 0.5, "reason": "contains pipe"},
        {"phoneme": "ɑ ɒ", "min_share": 0.5, "reason": "contains space"},
        {"phoneme": "ɒ", "min_share": 0.0, "reason": "zero share"},
        {"phoneme": "ɒ", "min_share": -0.1, "reason": "negative share"},
        {"phoneme": "ɒ", "min_share": 1.1, "reason": "above one"},
        {"phoneme": "ɒ", "min_share": 0.5, "reason": "   "},
        {"phoneme": "ɒ", "min_share": 0.5, "when_winner": "invalid", "reason": "bad filter"},
    ],
)
def test_soft_choice_rule_when_invalid_fields_given_raises_value_error(
    kwargs: dict[str, Any],
) -> None:
    # Arrange & Act & Assert
    with pytest.raises(ValueError):
        SoftChoiceRule(**kwargs)


def test_default_soft_choice_rules_when_loaded_contains_british_short_o_rule() -> None:
    # Arrange & Act
    rules = DEFAULT_SOFT_CHOICE_RULES

    # Assert
    assert len(rules) == 1
    assert rules[0].phoneme == "ɒ"
    assert rules[0].min_share == 0.5
    assert rules[0].when_winner == "vowel"
    assert rules[0].reason.strip()


def test_token_ids_for_rule_when_vocab_scanned_matches_normalized_target_and_skips_special_tokens() -> (  # noqa: E501
    None
):
    # Arrange
    tokens = {0: "<pad>", 1: "<unk>", 2: "ɒ", 3: "ɔ", 4: "ɑ", 5: "ˈɒ"}
    short_o_rule = SoftChoiceRule(
        phoneme="ɒ",
        min_share=0.5,
        when_winner="vowel",
        reason="short o",
    )
    missing_rule = SoftChoiceRule(
        phoneme="θ",
        min_share=0.5,
        when_winner="consonant",
        reason="voiceless th",
    )

    # Act
    matched_ids = token_ids_for_rule(short_o_rule, tokens)
    missing_ids = token_ids_for_rule(missing_rule, tokens)
    groups = rule_token_groups(tokens, (short_o_rule, missing_rule))

    # Assert
    assert matched_ids == [2, 3, 5]
    assert missing_ids == []
    assert groups == {"ɒ": [2, 3, 5]}


def test_attach_soft_choices_when_winner_filter_varies_attaches_only_matching_close_candidates() -> (  # noqa: E501
    None
):
    # Arrange
    vowel_rule = SoftChoiceRule(phoneme="ɒ", min_share=0.5, when_winner="vowel", reason="short o")
    consonant_rule = SoftChoiceRule(
        phoneme="ð", min_share=0.5, when_winner="consonant", reason="voiced th"
    )
    set_rule = SoftChoiceRule(
        phoneme="θ",
        min_share=0.5,
        when_winner=frozenset({"s", "t"}),
        reason="voiceless th",
    )
    rules = (vowel_rule, consonant_rule, set_rule)
    candidates = {
        "ɒ": [0.30, 0.30],
        "ð": [0.30, 0.30],
        "θ": [0.30, 0.30],
    }

    # Act
    vowel_result = attach_soft_choices(
        "ɑ", best=[0.5, 0.5], candidates=candidates, start=0, end=2, rules=rules
    )
    already_equiv = attach_soft_choices(
        "ɔ", best=[0.5, 0.5], candidates=candidates, start=0, end=2, rules=rules
    )
    d_result = attach_soft_choices(
        "d", best=[0.5, 0.5], candidates=candidates, start=0, end=2, rules=rules
    )
    s_result = attach_soft_choices(
        "s", best=[0.5, 0.5], candidates=candidates, start=0, end=2, rules=rules
    )
    cluster_result = attach_soft_choices(
        "ɑːɹ", best=[0.5, 0.5], candidates=candidates, start=0, end=2, rules=rules
    )

    # Assert
    assert vowel_result == "ɑ|ɒ"
    assert already_equiv == "ɔ"
    assert d_result == "d|ð"
    assert s_result == "s|ð|θ"
    assert cluster_result == "ɑːɹ"


def test_decode_ctc_and_score_sentence_when_multiple_soft_rules_configured_accepts_any_matching_choice(  # noqa: E501
    tmp_path: Path,
) -> None:
    # Arrange
    dict_path = tmp_path / "britfone.csv"
    dict_path.write_text("THIS, ð ɪ s\nCHOP, tʃ ɒ p\n", encoding="utf-8")
    dictionary = BritfoneDictionary.from_file(dict_path)
    rules = (
        SoftChoiceRule(phoneme="ɒ", min_share=0.5, when_winner="vowel", reason="short o"),
        SoftChoiceRule(phoneme="ʌ", min_share=0.5, when_winner="vowel", reason="strut"),
        SoftChoiceRule(
            phoneme="ð",
            min_share=0.6,
            when_winner=frozenset({"d"}),
            reason="voiced th",
        ),
    )
    tokens = {0: "<pad>", 1: "d", 2: "ɪ", 3: "s", 4: "tʃ", 5: "ɑ", 6: "p"}
    ids = [1, 2, 3, 0, 4, 5, 6]
    best = [0.5, 0.8, 0.8, 0.9, 0.8, 0.5, 0.8]
    candidates = {
        "ɒ": [0.0, 0.0, 0.0, 0.0, 0.0, 0.3, 0.0],
        "ʌ": [0.0, 0.0, 0.0, 0.0, 0.0, 0.3, 0.0],
        "ð": [0.3, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    }

    # Act
    heard = decode_ctc(ids, tokens, best=best, candidates=candidates, rules=rules)
    scores = score_sentence("this chop", heard, dictionary)

    # Assert
    assert heard == ["d|ð", "ɪ", "s", "tʃ", "ɑ|ɒ|ʌ", "p"]
    assert [score.wrong for score in scores] == [False, False]
    assert scores[0].heard == "ð ɪ s"
    assert scores[1].heard == "tʃ ɒ p"
    assert scores[1].model_heard == "tʃ ɑ|ɒ|ʌ p"
