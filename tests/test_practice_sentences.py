from __future__ import annotations

import random
from pathlib import Path

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage

from open_english_teacher.config import DifficultySplit, load_themes
from open_english_teacher.practice import (
    LLMSentenceGenerator,
    PracticeService,
    SentenceStore,
    resolve_topic,
    select_next_difficulty,
    select_next_topic,
)
from open_english_teacher.sessions import SessionStore


class _FakeSentenceGenerator:
    def __init__(self, responses: list[str]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, object]] = []

    def generate(
        self,
        *,
        topic: str,
        difficulty: str,
        recent_sentences: list[str] | tuple[str, ...],
        level: str = "B2 First",
    ) -> str:
        self.calls.append(
            {
                "topic": topic,
                "difficulty": difficulty,
                "recent_sentences": list(recent_sentences),
                "level": level,
            }
        )
        return self._responses.pop(0)


def test_resolve_topic_when_exact_or_unique_keyword_given_returns_canonical_b2_theme() -> None:
    # Arrange
    themes = load_themes()

    # Act
    by_keyword = resolve_topic("travel", themes)
    by_case = resolve_topic("THE ENVIRONMENT", themes)

    # Assert
    assert by_keyword == "travel and holidays"
    assert by_case == "the environment"


def test_resolve_topic_when_unknown_theme_given_raises_value_error() -> None:
    # Arrange
    themes = load_themes()

    # Act / Assert
    with pytest.raises(ValueError):
        resolve_topic("quantum physics", themes)


def test_select_next_topic_when_counts_differ_picks_most_remaining_and_alternates_last_topic() -> (
    None
):
    # Arrange
    themes = ["travel and holidays", "the environment", "education"]
    learned_counts = {
        "travel and holidays": {"easy": 10, "medium": 20, "hard": 29},  # 1 remaining
        "the environment": {"easy": 0, "medium": 0, "hard": 0},  # 60 remaining
        "education": {"easy": 0, "medium": 0, "hard": 0},  # 60 remaining
    }
    split = DifficultySplit(easy=10, medium=20, hard=30)

    # Act
    picked = select_next_topic(
        themes,
        learned_counts,
        split,
        last_topic="the environment",
        rng=random.Random(42),
    )

    # Assert
    assert picked == "education"


def test_select_next_difficulty_when_easy_and_medium_complete_picks_hard() -> None:
    # Arrange
    learned = {"easy": 10, "medium": 20, "hard": 5}
    split = DifficultySplit(easy=10, medium=20, hard=30)

    # Act
    picked = select_next_difficulty(learned, split, rng=random.Random(42))

    # Assert
    assert picked == "hard"


def test_generate_and_save_sentence_when_recent_sentences_exist_passes_them_and_retries_duplicates(
    tmp_path: Path,
) -> None:
    # Arrange
    session_store = SessionStore(data_dir=tmp_path)
    session = session_store.get_or_create_active_session()
    sentence_store = SentenceStore(data_dir=tmp_path)
    sentence_store.create_sentence(
        session_id=session.id,
        topic="travel and holidays",
        text="We booked a quiet hotel near the station.",
        difficulty="easy",
    )
    fake_gen = _FakeSentenceGenerator(
        [
            "We booked a quiet hotel near the station.",
            "The train arrived on time despite the heavy rain.",
        ]
    )
    service = PracticeService(
        sentence_store=sentence_store,
        session_store=session_store,
        generator=fake_gen,
    )

    # Act
    saved = service.generate_and_save_sentence(
        session_id=session.id,
        topic="travel",
        difficulty="easy",
    )

    # Assert
    assert len(fake_gen.calls) == 2
    assert "We booked a quiet hotel near the station." in fake_gen.calls[0]["recent_sentences"]
    assert saved.text == "The train arrived on time despite the heavy rain."
    assert saved.passed == 0
    assert saved.review_step is None
    active = sentence_store.get_active_sentence(session.id)
    assert active is not None
    assert active.id == saved.id


def test_llm_sentence_generator_when_model_returns_content_blocks_extracts_plain_text() -> None:
    # Arrange
    class _BlockChatModel(FakeListChatModel):
        responses: list[str] = []

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            from langchain_core.outputs import ChatGeneration, ChatResult

            msg = AIMessage(
                content=[{"type": "text", "text": '"We caught an early train to Brighton."'}]
            )
            return ChatResult(generations=[ChatGeneration(message=msg)])

    generator = LLMSentenceGenerator(model=_BlockChatModel())

    # Act
    sentence = generator.generate(
        topic="travel and holidays",
        difficulty="easy",
        recent_sentences=[],
    )

    # Assert
    assert sentence == "We caught an early train to Brighton."


def test_llm_sentence_generator_when_hard_difficulty_requested_includes_word_cap_guidance() -> None:
    # Arrange
    recorded_prompts: list[str] = []

    class _RecordingChatModel(FakeListChatModel):
        responses: list[str] = []

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            from langchain_core.outputs import ChatGeneration, ChatResult

            recorded_prompts.append(str(messages[0].content))
            msg = AIMessage(content="Although the weather was cold, we walked along the coast.")
            return ChatResult(generations=[ChatGeneration(message=msg)])

    generator = LLMSentenceGenerator(model=_RecordingChatModel())

    # Act
    generator.generate(
        topic="health and fitness",
        difficulty="hard",
        recent_sentences=[],
    )

    # Assert
    assert len(recorded_prompts) == 1
    assert "1 to 2 natural sentences" in recorded_prompts[0]
    assert "20 to 25 words" in recorded_prompts[0]
    assert "2 to 3" not in recorded_prompts[0]
