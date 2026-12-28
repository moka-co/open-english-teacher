"""FastAPI routes for statistics and B2 First topic progress."""

from datetime import UTC, datetime, timedelta

from fastapi import APIRouter

from open_english_teacher.api.schemas import (
    DifficultWordItem,
    OverallStatsSummary,
    SessionStatsSummary,
    StatisticsResponse,
    TopicProgressItem,
)
from open_english_teacher.config import DEFAULT_SETTINGS, Settings
from open_english_teacher.practice import SentenceStore
from open_english_teacher.sessions import SessionStore
from open_english_teacher.sessions.repository import default_title
from open_english_teacher.words import WordStore


def create_statistics_router(
    *,
    session_store: SessionStore,
    sentence_store: SentenceStore,
    word_store: WordStore,
    settings: Settings = DEFAULT_SETTINGS,
) -> APIRouter:
    """Create the statistics router."""
    router = APIRouter()

    @router.get("/api/statistics", response_model=StatisticsResponse)
    def get_statistics() -> StatisticsResponse:
        records = session_store.list_session_records()
        summaries: list[SessionStatsSummary] = []
        for record in records:
            if record.ended_at is None:
                prior = record.minutes_active or 0.0
                minutes = round(prior + session_store.compute_session_minutes(record.id), 2)
            elif record.minutes_active is not None:
                minutes = record.minutes_active
            else:
                minutes = session_store.compute_session_minutes(record.id)
            summaries.append(
                SessionStatsSummary(
                    session_id=record.id,
                    title=default_title(record.started_at),
                    started_at=record.started_at,
                    ended_at=record.ended_at,
                    is_active=record.ended_at is None,
                    new_words_learned=record.new_words_learned,
                    words_corrected=record.words_corrected,
                    minutes_active=minutes,
                )
            )

        last_session = next(
            (
                s
                for s in summaries
                if not s.is_active
                and (s.new_words_learned or s.words_corrected or s.minutes_active)
            ),
            None,
        )
        current_session = next((s for s in summaries if s.is_active), None)

        learned_counts = sentence_store.get_learned_counts()
        themes = settings.load_themes()
        split = settings.difficulty_split
        target_sentences = settings.sentences_per_topic

        topics: list[TopicProgressItem] = []
        for theme in themes:
            counts = learned_counts.get(theme, {})
            easy_learned = counts.get("easy", 0)
            medium_learned = counts.get("medium", 0)
            hard_learned = counts.get("hard", 0)
            learned_sentences = easy_learned + medium_learned + hard_learned
            remaining_sentences = max(0, target_sentences - learned_sentences)
            completed = learned_sentences >= target_sentences
            topics.append(
                TopicProgressItem(
                    topic=theme,
                    learned_sentences=learned_sentences,
                    target_sentences=target_sentences,
                    remaining_sentences=remaining_sentences,
                    completed=completed,
                    easy_learned=easy_learned,
                    easy_target=split.easy,
                    medium_learned=medium_learned,
                    medium_target=split.medium,
                    hard_learned=hard_learned,
                    hard_target=split.hard,
                )
            )

        missing_topics = [item.topic for item in topics if not item.completed]
        completed_topics = len(topics) - len(missing_topics)
        total_learned_sentences = sum(item.learned_sentences for item in topics)
        total_target_sentences = len(topics) * target_sentences

        week_ago = (datetime.now(UTC) - timedelta(days=7)).replace(microsecond=0)
        totals = OverallStatsSummary(
            total_sessions=len(summaries),
            new_words_learned=sum(s.new_words_learned for s in summaries),
            words_corrected=sum(s.words_corrected for s in summaries),
            minutes_active=round(sum(s.minutes_active for s in summaries), 2),
            completed_topics=completed_topics,
            total_topics=len(topics),
            missing_topics=len(missing_topics),
            total_learned_sentences=total_learned_sentences,
            total_target_sentences=total_target_sentences,
            new_sentences_this_week=sentence_store.count_learned_since(
                week_ago.isoformat().replace("+00:00", "Z")
            ),
        )

        difficult_words = [
            DifficultWordItem(
                word=w.word,
                phonemes=w.phonemes,
                status=w.status,
                times_wrong=w.times_wrong,
            )
            for w in word_store.list_most_wrong_words(limit=8)
        ]

        return StatisticsResponse(
            last_session=last_session,
            current_session=current_session,
            totals=totals,
            topics=topics,
            missing_topics=missing_topics,
            difficult_words=difficult_words,
        )

    return router
