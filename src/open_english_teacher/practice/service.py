from __future__ import annotations

import random
import re
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from typing import Protocol

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage

from open_english_teacher.config import (
    DEFAULT_DIFFICULTY_SPLIT,
    DEFAULT_SETTINGS,
    Difficulty,
    DifficultySplit,
    NativeLanguage,
    Settings,
)
from open_english_teacher.llm import create_openrouter_chat_model
from open_english_teacher.practice.models import (
    MAX_REVIEW_ATTEMPTS_PER_DAY,
    MAX_SENTENCE_TRIES,
    REVIEW_INTERVAL_HOURS,
    REVIEW_SESSION_MIX_RATIO,
    AttemptOutcome,
    CurrentPractice,
    FullAttemptScore,
    ReviewOutcome,
    SentenceRecord,
    review_step_label,
)
from open_english_teacher.practice.repository import SentenceStore
from open_english_teacher.prompts import load_prompt
from open_english_teacher.pronunciation import group_wrong_words
from open_english_teacher.pronunciation.models import PronunciationReport, WordScore
from open_english_teacher.pronunciation.scoring import WORD_PATTERN
from open_english_teacher.sessions import SessionStore

DIFFICULTY_GUIDANCE: dict[Difficulty, str] = {
    "easy": "one short sentence of about 6 to 10 words",
    "medium": "one natural sentence of about 12 to 18 words",
    "hard": (
        "1 to 2 natural sentences (about 20 to 25 words in total) "
        "including words with challenging British English sounds"
    ),
}


def resolve_topic(topic: str, themes: Sequence[str]) -> str:
    """Resolve a user or tool topic string to a canonical B2 theme."""
    cleaned = topic.strip()
    if not cleaned:
        raise ValueError(f"Topic cannot be empty. Valid themes: {', '.join(themes)}")
    lowered = cleaned.casefold()
    for theme in themes:
        if theme.casefold() == lowered:
            return theme
    matches = [theme for theme in themes if lowered in theme.casefold()]
    if len(matches) == 1:
        return matches[0]
    raise ValueError(f"Unknown topic {topic!r}. Valid themes: {', '.join(themes)}")


def select_next_topic(
    themes: Sequence[str],
    learned_counts: Mapping[str, Mapping[Difficulty, int]],
    difficulty_split: DifficultySplit = DEFAULT_DIFFICULTY_SPLIT,
    *,
    last_topic: str | None = None,
    rng: random.Random | None = None,
) -> str:
    """Pick the theme with the most remaining sentences, alternating away from last_topic."""
    total_per_topic = difficulty_split.total
    remaining_by_theme: dict[str, int] = {}
    for theme in themes:
        learned = sum(learned_counts.get(theme, {}).values())
        remaining_by_theme[theme] = max(0, total_per_topic - learned)

    candidates = list(themes)
    if last_topic in candidates and len(candidates) > 1:
        others = [t for t in candidates if t != last_topic]
        if any(remaining_by_theme[t] > 0 for t in others) or all(
            remaining_by_theme[t] == 0 for t in candidates
        ):
            candidates = others

    max_remaining = max(remaining_by_theme[t] for t in candidates)
    best = [t for t in candidates if remaining_by_theme[t] == max_remaining]
    chooser = rng or random
    return chooser.choice(best)


def select_next_difficulty(
    learned_for_topic: Mapping[Difficulty, int],
    difficulty_split: DifficultySplit = DEFAULT_DIFFICULTY_SPLIT,
    *,
    rng: random.Random | None = None,
) -> Difficulty:
    """Pick easy/medium/hard weighted by remaining quota for the topic."""
    difficulties: tuple[Difficulty, ...] = ("easy", "medium", "hard")
    targets = difficulty_split.as_dict()
    weights = [max(0, targets[d] - learned_for_topic.get(d, 0)) for d in difficulties]
    if sum(weights) == 0:
        weights = [targets[d] for d in difficulties]
    chooser = rng or random
    return chooser.choices(difficulties, weights=weights, k=1)[0]


class SentenceGenerator(Protocol):
    def generate(
        self,
        *,
        topic: str,
        difficulty: Difficulty,
        recent_sentences: Sequence[str],
        level: str = "B2 First",
        focus_words: Sequence[str] = (),
    ) -> str: ...


class LLMSentenceGenerator:
    """Generate original B2 British English practice sentences via OpenRouter."""

    def __init__(
        self,
        model: BaseChatModel | None = None,
        native_language_provider: Callable[[], NativeLanguage] | None = None,
    ) -> None:
        self._model = model
        self._native_language_provider = native_language_provider

    def _get_model(self) -> BaseChatModel:
        if self._model is None:
            self._model = create_openrouter_chat_model(temperature=0.7)
        return self._model

    def generate(
        self,
        *,
        topic: str,
        difficulty: Difficulty,
        recent_sentences: Sequence[str],
        level: str = "B2 First",
        focus_words: Sequence[str] = (),
    ) -> str:
        recent_block = (
            "\n".join(f"- {s}" for s in recent_sentences) if recent_sentences else "- (none)"
        )
        guidance = DIFFICULTY_GUIDANCE[difficulty]
        if (
            difficulty == "hard"
            and self._native_language_provider is not None
            and self._native_language_provider() == "italian"
        ):
            guidance = (
                f"{guidance} Include British English sounds that are challenging for "
                "Italian speakers (such as /θ/, /ð/, /ɪ/ vs /iː/, /h/, /ʌ/ vs /æ/, or "
                "non-rhotic /r/)."
            )
        if focus_words:
            guidance = (
                f"{guidance}; include as many of these words as fit: {', '.join(focus_words)}"
            )
        prompt_text = load_prompt(
            "generate_exercise_phrase",
            level=level,
            topic=topic,
            difficulty=difficulty,
            difficulty_guidance=guidance,
            recent_sentences=recent_block,
        )
        response = self._get_model().invoke([HumanMessage(content=prompt_text)])
        return str(response.text).strip().strip('"').strip()


def _normalize_sentence(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().casefold()


def is_attempt_on_sentence(expected_text: str, words: Sequence[WordScore]) -> bool:
    """Return True when at least half of the spoken words belong to the expected sentence."""
    if not words:
        return False
    expected_words = set(WORD_PATTERN.findall(expected_text.replace("’", "'").lower()))
    if not expected_words:
        return False
    spoken_words = [w.word.lower() for w in words]
    overlap = sum(1 for w in spoken_words if w in expected_words)
    return overlap * 2 >= len(spoken_words)


def is_full_sentence_spoken(expected_text: str, words: Sequence[WordScore]) -> bool:
    """Return True when all expected words appear in order as a subsequence of spoken words."""
    expected_words = WORD_PATTERN.findall(expected_text.replace("’", "'").lower())
    if not expected_words:
        return False
    spoken_iter = iter(w.word.lower() for w in words)
    return all(any(sw == ew for sw in spoken_iter) for ew in expected_words)


def should_pick_due_review(
    *,
    has_due_reviews: bool,
    has_new_remaining: bool,
    rng: random.Random | None = None,
    review_ratio: float = REVIEW_SESSION_MIX_RATIO,
) -> bool:
    """Return True when the next exercise should be a due review card (70/30 mix)."""
    if not has_due_reviews:
        return False
    if not has_new_remaining:
        return True
    chooser = rng or random
    return chooser.random() < review_ratio


class PracticeService:
    """Coordinates sentence selection, generation, persistence, and 3-try evaluation."""

    def __init__(
        self,
        *,
        sentence_store: SentenceStore,
        session_store: SessionStore,
        generator: SentenceGenerator,
        settings: Settings = DEFAULT_SETTINGS,
        rng: random.Random | None = None,
    ) -> None:
        self.sentence_store = sentence_store
        self.session_store = session_store
        self.generator = generator
        self.settings = settings
        self.rng = rng
        self._active_review_by_session: dict[int, int] = {}

    def get_active_review_sentence(self, session_id: int) -> SentenceRecord | None:
        sentence_id = self._active_review_by_session.get(session_id)
        if sentence_id is None:
            return None
        for card in self.sentence_store.list_due_reviews():
            if card.id == sentence_id:
                return card
        self._active_review_by_session.pop(session_id, None)
        return None

    def get_current_practice(self, session_id: int) -> CurrentPractice | None:
        """Return the sentence waiting to be read aloud in this chat, if any."""
        review = self.get_active_review_sentence(session_id)
        if review is not None:
            return CurrentPractice(
                sentence=review,
                is_review=True,
                attempt=self.sentence_store.count_review_attempts_today(review.id) + 1,
                max_attempts=MAX_REVIEW_ATTEMPTS_PER_DAY,
            )
        sentence = self.sentence_store.get_active_sentence(session_id)
        if sentence is None:
            return None
        tries = self.sentence_store.count_attempts(session_id, sentence.id)
        return CurrentPractice(
            sentence=sentence,
            is_review=False,
            attempt=min(tries + 1, MAX_SENTENCE_TRIES),
            max_attempts=MAX_SENTENCE_TRIES,
        )

    def next_exercise_sentence(
        self,
        *,
        session_id: int | None = None,
        topic: str | None = None,
        difficulty: Difficulty | None = None,
        level: str = "B2 First",
        now: datetime | None = None,
        focus_words: Sequence[str] = (),
    ) -> tuple[SentenceRecord, bool]:
        target_session_id = (
            session_id
            if session_id is not None
            else self.session_store.get_or_create_active_session().id
        )
        if topic is None and difficulty is None and not focus_words:
            due_reviews = self.sentence_store.list_due_reviews(now=now)
            themes = self.settings.load_themes()
            learned_counts = self.sentence_store.get_learned_counts()
            total_target = len(themes) * self.settings.difficulty_split.total
            total_learned = sum(sum(c.values()) for c in learned_counts.values())
            has_new_remaining = total_learned < total_target
            if due_reviews and should_pick_due_review(
                has_due_reviews=True,
                has_new_remaining=has_new_remaining,
                rng=self.rng,
            ):
                chosen = due_reviews[0]
                self._active_review_by_session[target_session_id] = chosen.id
                return chosen, True

        self._active_review_by_session.pop(target_session_id, None)
        return (
            self.generate_and_save_sentence(
                session_id=target_session_id,
                topic=topic,
                difficulty=difficulty,
                level=level,
                focus_words=focus_words,
            ),
            False,
        )

    def generate_and_save_sentence(
        self,
        *,
        session_id: int | None = None,
        topic: str | None = None,
        difficulty: Difficulty | None = None,
        level: str = "B2 First",
        focus_words: Sequence[str] = (),
    ) -> SentenceRecord:
        themes = self.settings.load_themes()
        learned_counts = self.sentence_store.get_learned_counts()
        last_topic = self.sentence_store.get_last_topic()

        if topic is not None:
            chosen_topic = resolve_topic(topic, themes)
        else:
            chosen_topic = select_next_topic(
                themes,
                learned_counts,
                self.settings.difficulty_split,
                last_topic=last_topic,
                rng=self.rng,
            )

        if difficulty is not None:
            chosen_difficulty: Difficulty = difficulty
        else:
            chosen_difficulty = select_next_difficulty(
                learned_counts.get(chosen_topic, {}),
                self.settings.difficulty_split,
                rng=self.rng,
            )

        recent = list(
            dict.fromkeys(
                [
                    *self.sentence_store.list_recent_sentences(topic=chosen_topic, limit=15),
                    *self.sentence_store.list_recent_sentences(limit=15),
                ]
            )
        )
        recent_normalized = {_normalize_sentence(s) for s in recent}

        generated = ""
        for _ in range(3):
            candidate = self.generator.generate(
                topic=chosen_topic,
                difficulty=chosen_difficulty,
                recent_sentences=recent,
                level=level,
                **({"focus_words": focus_words} if focus_words else {}),
            )
            generated = candidate
            if _normalize_sentence(candidate) not in recent_normalized:
                break
            recent.append(candidate)
            recent_normalized.add(_normalize_sentence(candidate))

        target_session_id = (
            session_id
            if session_id is not None
            else self.session_store.get_or_create_active_session().id
        )
        return self.sentence_store.create_sentence(
            session_id=target_session_id,
            topic=chosen_topic,
            text=generated,
            difficulty=chosen_difficulty,
        )

    def evaluate_attempt(
        self,
        *,
        session_id: int,
        sentence: SentenceRecord,
        report: PronunciationReport,
        now: datetime | None = None,
    ) -> tuple[AttemptOutcome, str]:
        prior_readings = self.sentence_store.list_full_attempts(
            session_id,
            sentence.id,
            expected_text=sentence.text,
            wrong_threshold=self.settings.wrong_word_threshold,
        )
        prior_tries = len(prior_readings)
        wrong_words = list(dict.fromkeys(w.word for w in report.words if w.wrong))
        full_spoken = is_full_sentence_spoken(sentence.text, report.words)

        if not full_spoken:
            updated = self.sentence_store.update_wrong_words(sentence.id, wrong_words)
            remaining = max(1, MAX_SENTENCE_TRIES - prior_tries)
            outcome = AttemptOutcome(
                sentence=updated,
                attempt_number=None,
                status="retry",
                remaining_tries=remaining,
            )
            if wrong_words:
                note = (
                    f'Practice status: Incomplete reading on "{sentence.text}". Correct ONLY the '
                    "MISPRONOUNCED words in the active block above (at most 3 words) and "
                    "naturally encourage the student to read the whole sentence aloud. Do NOT "
                    "mention attempt numbers or how many tries remain."
                )
            else:
                note = (
                    "Practice status: Incomplete reading — the spoken part had no pronunciation "
                    f'errors, so encourage the student naturally to read all of "{sentence.text}" '
                    "aloud. Do NOT mention attempt numbers or how many tries remain."
                )
            return outcome, note

        attempt_number = prior_tries + 1

        if not wrong_words:
            updated = self.sentence_store.mark_passed(sentence.id)
            outcome = AttemptOutcome(
                sentence=updated,
                attempt_number=attempt_number,
                status="passed",
                remaining_tries=0,
                keep_practising=[],
            )
            note = (
                f'Practice status: The student pronounced "{sentence.text}" clearly with no '
                "pronunciation errors. Congratulate warmly with one brief tip, do not mention "
                "attempt numbers, and ask naturally if they are ready for another phrase."
            )
            return outcome, note

        if attempt_number >= MAX_SENTENCE_TRIES:
            checked = [w for w in report.words if w.error is not None]
            current_reading = FullAttemptScore(
                attempt=attempt_number,
                checked_count=len(checked),
                wrong_count=sum(1 for w in checked if w.wrong),
                wrong_words=wrong_words,
            )
            best = min(
                [*prior_readings, current_reading],
                key=lambda reading: (reading.wrong_ratio, -reading.attempt),
            )
            if best.within_try_3_limit():
                updated = self.sentence_store.mark_passed(sentence.id)
                keep_practising = best.wrong_words
                words_to_name = ", ".join(keep_practising[:3])
                outcome = AttemptOutcome(
                    sentence=updated,
                    attempt_number=attempt_number,
                    status="passed",
                    remaining_tries=0,
                    keep_practising=keep_practising,
                )
                note = (
                    f'Practice status: The student passed "{sentence.text}". Congratulate warmly '
                    "on passing, do NOT say there were no pronunciation errors, and name ONLY "
                    f"these words to keep practising (at most 3): {words_to_name}. Do NOT ask them "
                    "to repeat this sentence again, do NOT mention attempt numbers, limits, or "
                    "percentages, and ask naturally if they are ready for a fresh phrase — wait "
                    "for their reply before calling generate_exercise_phrase."
                )
                return outcome, note

            persisted_wrong = wrong_words or WORD_PATTERN.findall(
                sentence.text.replace("’", "'").lower()
            )
            updated = self.sentence_store.move_to_review(
                sentence.id,
                persisted_wrong,
                now=now,
            )
            outcome = AttemptOutcome(
                sentence=updated,
                attempt_number=attempt_number,
                status="moved_to_review",
                remaining_tries=0,
            )
            note = (
                "Practice status: Wrap up practice on this sentence for now. Briefly explain "
                "ONLY the MISPRONOUNCED words in the active block above (at most 3 words), then "
                "say naturally in the student's language that you have practised these words "
                "enough for now and ask if they would like to switch things up and try a fresh "
                "phrase. Do NOT ask them to repeat this sentence again, do NOT mention attempt "
                "counts, limits, or saving for review, and do NOT call generate_exercise_phrase "
                "until the student replies."
            )
            return outcome, note

        updated = self.sentence_store.update_wrong_words(sentence.id, wrong_words)
        remaining = MAX_SENTENCE_TRIES - attempt_number
        outcome = AttemptOutcome(
            sentence=updated,
            attempt_number=attempt_number,
            status="retry",
            remaining_tries=remaining,
        )
        note = (
            f'Practice status: Retry on "{sentence.text}". Correct ONLY the MISPRONOUNCED '
            "words in the active block above (at most 3 words) and naturally invite the "
            "student to read the sentence aloud again. Do NOT mention attempt numbers or "
            "how many tries remain."
        )
        return outcome, note

    def evaluate_review_attempt(
        self,
        *,
        sentence: SentenceRecord,
        report: PronunciationReport,
        now: datetime | None = None,
    ) -> ReviewOutcome:
        attempt_today = self.sentence_store.count_review_attempts_today(sentence.id, now=now) + 1
        wrong_words = list(dict.fromkeys(w.word for w in report.words if w.wrong))
        full_spoken = is_full_sentence_spoken(sentence.text, report.words)
        current_step = sentence.review_step if sentence.review_step is not None else 0

        if not wrong_words and full_spoken:
            if current_step + 1 >= len(REVIEW_INTERVAL_HOURS):
                updated = self.sentence_store.complete_review(sentence.id)
                return ReviewOutcome(
                    sentence=updated,
                    attempt_today=attempt_today,
                    remaining_attempts_today=0,
                    passed=True,
                    outcome="completed",
                    feedback=(
                        "Right — every word was pronounced clearly! "
                        "You have completed all spaced review steps for this sentence."
                    ),
                )
            next_step = current_step + 1
            updated = self.sentence_store.advance_review(
                sentence.id,
                next_step=next_step,
                now=now,
            )
            label = review_step_label(next_step)
            return ReviewOutcome(
                sentence=updated,
                attempt_today=attempt_today,
                remaining_attempts_today=0,
                passed=True,
                outcome="advanced",
                feedback=f"Right — every word was pronounced clearly! Next review in {label}.",
            )

        persisted_wrong = wrong_words or WORD_PATTERN.findall(
            sentence.text.replace("’", "'").lower()
        )
        blocks = group_wrong_words(report.words)
        focus_words = [w.word for w in blocks[0].words[:3]] if blocks else persisted_wrong[:3]
        focus_text = ", ".join(focus_words)

        if attempt_today >= MAX_REVIEW_ATTEMPTS_PER_DAY:
            prev_step = max(0, current_step - 1)
            updated = self.sentence_store.step_back_review(
                sentence.id,
                prev_step=prev_step,
                wrong_words=persisted_wrong,
                now=now,
            )
            label = review_step_label(prev_step)
            return ReviewOutcome(
                sentence=updated,
                attempt_today=attempt_today,
                remaining_attempts_today=0,
                passed=False,
                outcome="stepped_back",
                feedback=(
                    f"You used all {MAX_REVIEW_ATTEMPTS_PER_DAY} attempts today"
                    + (f" (focus on: {focus_text})" if focus_text else "")
                    + f". Scheduled again in {label}."
                ),
            )

        updated = self.sentence_store.update_wrong_words(sentence.id, persisted_wrong)
        remaining = MAX_REVIEW_ATTEMPTS_PER_DAY - attempt_today
        if wrong_words:
            feedback = (
                f"Almost there — check {focus_text}. "
                f"You have {remaining} {'attempt' if remaining == 1 else 'attempts'} left today."
            )
        else:
            feedback = (
                "Please read the whole sentence aloud. "
                f"You have {remaining} {'attempt' if remaining == 1 else 'attempts'} left today."
            )
        return ReviewOutcome(
            sentence=updated,
            attempt_today=attempt_today,
            remaining_attempts_today=remaining,
            passed=False,
            outcome="retry",
            feedback=feedback,
        )
