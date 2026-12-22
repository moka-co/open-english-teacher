"""Persistent word progress tracking and session counter updates."""

import sqlite3
from collections.abc import Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from open_english_teacher.db import init_db
from open_english_teacher.pronunciation.models import WordScore

WordStatus = Literal["unseen", "learned", "wrong", "corrected"]


class WordRecord(BaseModel):
    """Row from the SQLite `words` table."""

    id: int
    word: str
    phonemes: str
    status: WordStatus = "unseen"
    times_wrong: int = 0


class WordTransition(BaseModel):
    """Result of applying one pronunciation outcome to a word's current status."""

    model_config = ConfigDict(frozen=True)

    status: WordStatus
    times_wrong_delta: int = 0
    new_words_learned_delta: int = 0
    words_corrected_delta: int = 0


def transition_word_status(current_status: WordStatus, *, wrong: bool) -> WordTransition:
    """Compute the next word status and counter deltas for one checked pronunciation."""
    if wrong:
        return WordTransition(status="wrong", times_wrong_delta=1)
    if current_status == "unseen":
        return WordTransition(status="learned", new_words_learned_delta=1)
    if current_status == "wrong":
        return WordTransition(status="corrected", words_corrected_delta=1)
    return WordTransition(status=current_status)


class WordProgressUpdate(BaseModel):
    """Summary of word and session counter updates from one recording."""

    model_config = ConfigDict(frozen=True)

    new_words_learned: int = 0
    words_corrected: int = 0
    updated_words: tuple[WordRecord, ...] = ()


class WordStore:
    """SQLite-backed store for per-word pronunciation progress."""

    def __init__(self, data_dir: Path | str = Path("data")) -> None:
        self.db_path = Path(data_dir) / "app.db"
        init_db(self.db_path)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def get_word(self, word: str) -> WordRecord | None:
        """Return the stored record for a word (case-insensitive), or None."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT id, word, phonemes, status, times_wrong FROM words WHERE word = ?",
                (word.lower(),),
            ).fetchone()
        if row is None:
            return None
        return WordRecord(**dict(row))

    def list_words(self) -> list[WordRecord]:
        """Return all tracked words ordered alphabetically."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, word, phonemes, status, times_wrong FROM words ORDER BY word ASC"
            ).fetchall()
        return [WordRecord(**dict(row)) for row in rows]

    def list_most_wrong_words(self, *, limit: int = 8) -> list[WordRecord]:
        """Return words with errors ordered by most wrong first, then alphabetically."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, word, phonemes, status, times_wrong FROM words "
                "WHERE times_wrong > 0 ORDER BY times_wrong DESC, word ASC LIMIT ?",
                (limit,),
            ).fetchall()
        return [WordRecord(**dict(row)) for row in rows]

    def record_scores(
        self,
        scores: Sequence[WordScore],
        *,
        session_id: int | None = None,
    ) -> WordProgressUpdate:
        """Persist checked word scores and update session counters in one transaction."""
        aggregates: dict[str, tuple[str, bool]] = {}
        for score in scores:
            if score.error is None:
                continue
            key = score.word.lower()
            prev_phonemes, prev_wrong = aggregates.get(key, ("", False))
            phonemes = prev_phonemes or score.expected
            aggregates[key] = (phonemes, prev_wrong or score.wrong)

        if not aggregates:
            return WordProgressUpdate()

        learned_delta = 0
        corrected_delta = 0
        records: list[WordRecord] = []

        with self._connect() as conn:
            for word, (phonemes, wrong) in aggregates.items():
                row = conn.execute(
                    "SELECT id, word, phonemes, status, times_wrong FROM words WHERE word = ?",
                    (word,),
                ).fetchone()
                current_status: WordStatus = row["status"] if row is not None else "unseen"
                transition = transition_word_status(current_status, wrong=wrong)

                if row is None:
                    cursor = conn.execute(
                        "INSERT INTO words (word, phonemes, status, times_wrong) "
                        "VALUES (?, ?, ?, ?)",
                        (word, phonemes, transition.status, transition.times_wrong_delta),
                    )
                    word_id = int(cursor.lastrowid)
                else:
                    word_id = int(row["id"])
                    merged_phonemes = row["phonemes"] or phonemes
                    conn.execute(
                        "UPDATE words SET phonemes = ?, status = ?, "
                        "times_wrong = times_wrong + ? WHERE id = ?",
                        (merged_phonemes, transition.status, transition.times_wrong_delta, word_id),
                    )

                updated_row = conn.execute(
                    "SELECT id, word, phonemes, status, times_wrong FROM words WHERE id = ?",
                    (word_id,),
                ).fetchone()
                records.append(WordRecord(**dict(updated_row)))
                learned_delta += transition.new_words_learned_delta
                corrected_delta += transition.words_corrected_delta

            if session_id is not None and (learned_delta or corrected_delta):
                conn.execute(
                    "UPDATE sessions SET new_words_learned = new_words_learned + ?, "
                    "words_corrected = words_corrected + ? WHERE id = ?",
                    (learned_delta, corrected_delta, session_id),
                )

        return WordProgressUpdate(
            new_words_learned=learned_delta,
            words_corrected=corrected_delta,
            updated_words=tuple(records),
        )
