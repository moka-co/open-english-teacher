from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from open_english_teacher.config import DEFAULT_WRONG_WORD_THRESHOLD, Difficulty
from open_english_teacher.db import init_db
from open_english_teacher.logging.events import utc_now_iso
from open_english_teacher.practice.models import (
    FIRST_REVIEW_HOURS,
    MAX_REVIEW_ATTEMPTS_PER_DAY,
    RECENT_SENTENCES_LIMIT,
    REVIEW_INTERVAL_HOURS,
    FullAttemptScore,
    SentenceRecord,
)
from open_english_teacher.pronunciation.scoring import WORD_PATTERN


class SentenceStore:
    """SQLite repository for practice sentences and session attempt counts."""

    def __init__(self, data_dir: Path | str = Path("data")) -> None:
        self.data_dir = Path(data_dir)
        self.db_path = self.data_dir / "app.db"
        self.sessions_dir = self.data_dir / "sessions"
        init_db(self.db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> SentenceRecord:
        return SentenceRecord(
            id=row["id"],
            session_id=row["session_id"],
            topic=row["topic"],
            text=row["text"],
            difficulty=row["difficulty"],
            passed=row["passed"],
            wrong_words=row["wrong_words"],
            review_step=row["review_step"],
            next_review_at=row["next_review_at"],
            created_at=row["created_at"],
        )

    def create_sentence(
        self,
        *,
        session_id: int,
        topic: str,
        text: str,
        difficulty: Difficulty,
        created_at: str | None = None,
    ) -> SentenceRecord:
        timestamp = created_at or utc_now_iso()
        with self._connect() as conn:
            cursor = conn.execute(
                """
                INSERT INTO sentences (session_id, topic, text, difficulty, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, topic, text, difficulty, timestamp),
            )
            sentence_id = cursor.lastrowid
            assert sentence_id is not None
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
            assert row is not None
            return self._row_to_record(row)

    def get_sentence(self, sentence_id: int) -> SentenceRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
            return self._row_to_record(row) if row is not None else None

    def get_active_sentence(self, session_id: int) -> SentenceRecord | None:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT * FROM sentences
                WHERE session_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            record = self._row_to_record(row)
            if record.passed == 0 and record.review_step is None:
                return record
            return None

    def list_recent_sentences(
        self,
        *,
        topic: str | None = None,
        limit: int = RECENT_SENTENCES_LIMIT,
    ) -> list[str]:
        with self._connect() as conn:
            if topic is not None:
                rows = conn.execute(
                    """
                    SELECT text FROM sentences
                    WHERE topic = ?
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (topic, limit * 2),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT text FROM sentences
                    ORDER BY id DESC
                    LIMIT ?
                    """,
                    (limit * 2,),
                ).fetchall()
        seen: set[str] = set()
        unique: list[str] = []
        for row in rows:
            text = str(row["text"])
            if text not in seen:
                seen.add(text)
                unique.append(text)
                if len(unique) >= limit:
                    break
        return unique

    def get_learned_counts(self) -> dict[str, dict[Difficulty, int]]:
        counts: dict[str, dict[Difficulty, int]] = {}
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT topic, difficulty, COUNT(*) AS cnt
                FROM sentences
                WHERE passed = 1
                GROUP BY topic, difficulty
                """
            ).fetchall()
        for row in rows:
            topic = str(row["topic"])
            difficulty: Difficulty = row["difficulty"]
            counts.setdefault(topic, {})[difficulty] = int(row["cnt"])
        return counts

    def count_learned_since(self, since: str) -> int:
        """Count learned sentences that were first practised at or after `since`."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) FROM sentences WHERE passed = 1 AND created_at >= ?",
                (since,),
            ).fetchone()
        return int(row[0])

    def get_last_topic(self) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT topic FROM sentences ORDER BY id DESC LIMIT 1").fetchone()
            return str(row["topic"]) if row is not None else None

    def mark_passed(self, sentence_id: int) -> SentenceRecord:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE sentences
                SET passed = 1, wrong_words = NULL, review_step = NULL, next_review_at = NULL
                WHERE id = ?
                """,
                (sentence_id,),
            )
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
            assert row is not None
            return self._row_to_record(row)

    def update_wrong_words(self, sentence_id: int, wrong_words: list[str]) -> SentenceRecord:
        serialized = json.dumps(wrong_words) if wrong_words else None
        with self._connect() as conn:
            conn.execute(
                "UPDATE sentences SET wrong_words = ? WHERE id = ?",
                (serialized, sentence_id),
            )
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
            assert row is not None
            return self._row_to_record(row)

    def move_to_review(
        self,
        sentence_id: int,
        wrong_words: list[str],
        *,
        now: datetime | None = None,
    ) -> SentenceRecord:
        base = (now or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
        next_review = (
            (base + timedelta(hours=FIRST_REVIEW_HOURS)).isoformat().replace("+00:00", "Z")
        )
        serialized = json.dumps(wrong_words)
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE sentences
                SET review_step = 0, next_review_at = ?, wrong_words = ?
                WHERE id = ?
                """,
                (next_review, serialized, sentence_id),
            )
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
            assert row is not None
            return self._row_to_record(row)

    def list_full_attempts(
        self,
        session_id: int,
        sentence_id: int,
        *,
        expected_text: str | None = None,
        wrong_threshold: float = DEFAULT_WRONG_WORD_THRESHOLD,
    ) -> list[FullAttemptScore]:
        """Return scored full readings for a practice sentence in chronological order."""
        target_text = expected_text
        if target_text is None:
            record = self.get_sentence(sentence_id)
            target_text = record.text if record is not None else ""
        log_path = self.sessions_dir / f"session_{session_id}.jsonl"
        if not log_path.is_file():
            return []

        results: list[FullAttemptScore] = []
        for line in log_path.read_text(encoding="utf-8").split("\n"):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                event = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if (
                event.get("event_type") != "word-performance"
                or event.get("sentence_id") != sentence_id
                or event.get("source") == "review"
                or event.get("attempt") is None
            ):
                continue
            spoken_text = str(event.get("sentence", ""))
            if target_text and not _contains_all_expected_words(target_text, spoken_text):
                continue
            raw_scores = event.get("word_scores")
            entries = _parse_word_scores(raw_scores) if isinstance(raw_scores, dict) else []
            wrong_tokens = [word for word, err in entries if err > wrong_threshold]
            results.append(
                FullAttemptScore(
                    attempt=len(results) + 1,
                    checked_count=len(entries),
                    wrong_count=len(wrong_tokens),
                    wrong_words=list(dict.fromkeys(wrong_tokens)),
                )
            )
        return results

    def count_attempts(self, session_id: int, sentence_id: int) -> int:
        return len(self.list_full_attempts(session_id, sentence_id))

    def count_review_attempts_today(
        self,
        sentence_id: int,
        *,
        now: datetime | None = None,
    ) -> int:
        log_path = self.data_dir / "logs" / "word_performance.jsonl"
        if not log_path.is_file():
            return 0
        today_utc = (now or datetime.now(UTC)).astimezone(UTC).date().isoformat()
        count = 0
        for line in log_path.read_text(encoding="utf-8").split("\n"):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                event = json.loads(stripped)
            except json.JSONDecodeError:
                continue
            if (
                event.get("event_type") == "word-performance"
                and event.get("source") == "review"
                and event.get("sentence_id") == sentence_id
                and str(event.get("timestamp", ""))[:10] == today_utc
            ):
                count += 1
        return count

    def list_due_reviews(self, *, now: datetime | None = None) -> list[SentenceRecord]:
        now_iso = (
            (now or datetime.now(UTC))
            .astimezone(UTC)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z")
        )
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM sentences
                WHERE review_step IS NOT NULL
                  AND next_review_at IS NOT NULL
                  AND next_review_at <= ?
                ORDER BY next_review_at ASC, id ASC
                """,
                (now_iso,),
            ).fetchall()
        due: list[SentenceRecord] = []
        for row in rows:
            record = self._row_to_record(row)
            if self.count_review_attempts_today(record.id, now=now) < MAX_REVIEW_ATTEMPTS_PER_DAY:
                due.append(record)
        return due

    def get_upcoming_review_summary(self, *, now: datetime | None = None) -> tuple[int, str | None]:
        due_ids = {card.id for card in self.list_due_reviews(now=now)}
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, next_review_at FROM sentences
                WHERE review_step IS NOT NULL
                  AND next_review_at IS NOT NULL
                ORDER BY next_review_at ASC, id ASC
                """
            ).fetchall()
        upcoming = [row for row in rows if int(row["id"]) not in due_ids]
        earliest = str(upcoming[0]["next_review_at"]) if upcoming else None
        return len(upcoming), earliest

    def advance_review(
        self,
        sentence_id: int,
        *,
        next_step: int,
        now: datetime | None = None,
    ) -> SentenceRecord:
        base = (now or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
        hours = REVIEW_INTERVAL_HOURS[next_step]
        next_review = (base + timedelta(hours=hours)).isoformat().replace("+00:00", "Z")
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE sentences
                SET passed = 1, wrong_words = NULL, review_step = ?, next_review_at = ?
                WHERE id = ?
                """,
                (next_step, next_review, sentence_id),
            )
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
            assert row is not None
            return self._row_to_record(row)

    def complete_review(self, sentence_id: int) -> SentenceRecord:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE sentences
                SET passed = 1, wrong_words = NULL, review_step = NULL, next_review_at = NULL
                WHERE id = ?
                """,
                (sentence_id,),
            )
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
            assert row is not None
            return self._row_to_record(row)

    def step_back_review(
        self,
        sentence_id: int,
        *,
        prev_step: int,
        wrong_words: list[str],
        now: datetime | None = None,
    ) -> SentenceRecord:
        base = (now or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
        hours = REVIEW_INTERVAL_HOURS[prev_step]
        next_review = (base + timedelta(hours=hours)).isoformat().replace("+00:00", "Z")
        serialized = json.dumps(wrong_words)
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE sentences
                SET review_step = ?, next_review_at = ?, wrong_words = ?
                WHERE id = ?
                """,
                (prev_step, next_review, serialized, sentence_id),
            )
            row = conn.execute(
                "SELECT * FROM sentences WHERE id = ?",
                (sentence_id,),
            ).fetchone()
            assert row is not None
            return self._row_to_record(row)


def _contains_all_expected_words(expected_text: str, spoken_text: str) -> bool:
    expected_words = WORD_PATTERN.findall(expected_text.replace("’", "'").lower())
    if not expected_words:
        return False
    spoken_iter = iter(WORD_PATTERN.findall(spoken_text.replace("’", "'").lower()))
    return all(any(sw == ew for sw in spoken_iter) for ew in expected_words)


def _parse_word_scores(raw_scores: dict[str, object]) -> list[tuple[str, float]]:
    parsed: list[tuple[int, str, float]] = []
    for fallback_idx, (key, value) in enumerate(raw_scores.items()):
        if not isinstance(value, (int, float)):
            continue
        pos_str, sep, word = str(key).partition(":")
        if sep and pos_str.isdigit():
            pos = int(pos_str)
            clean_word = word
        else:
            pos = fallback_idx
            clean_word = str(key)
        parsed.append((pos, clean_word, float(value)))
    parsed.sort(key=lambda item: item[0])
    return [(word, err) for _, word, err in parsed]
