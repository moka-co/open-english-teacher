import sqlite3
from pathlib import Path

import pytest

from open_english_teacher.db import init_db


def test_init_db_when_database_missing_creates_empty_mvp_tables(tmp_path: Path) -> None:
    # Arrange
    db_path = tmp_path / "nested" / "app.db"

    # Act
    created_path = init_db(db_path)

    # Assert
    assert created_path == db_path
    assert db_path.exists()
    with sqlite3.connect(db_path) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert tables == {"users", "words", "sessions", "sentences"}
        for table_name in tables:
            count = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            assert count == 0


def test_init_db_when_called_twice_is_idempotent(tmp_path: Path) -> None:
    # Arrange
    db_path = tmp_path / "app.db"

    # Act
    init_db(db_path)
    init_db(db_path)

    # Assert
    with sqlite3.connect(db_path) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
    assert tables == {"users", "words", "sessions", "sentences"}


def test_init_db_when_invalid_enum_inserted_raises_integrity_error(tmp_path: Path) -> None:
    # Arrange
    db_path = tmp_path / "app.db"
    init_db(db_path)

    # Act & Assert
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO users (pin_hash, native_language, created_at) "
                "VALUES ('hash', 'french', '2026-12-21T17:00:00Z')"
            )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO words (word, phonemes, status) VALUES ('hello', 'həˈləʊ', 'unknown')"
            )
        conn.execute(
            "INSERT INTO users (pin_hash, native_language, created_at) "
            "VALUES ('hash', 'italian', '2026-12-21T17:00:00Z')"
        )
        conn.execute(
            "INSERT INTO sessions (user_id, focus, started_at) "
            "VALUES (1, 'pronunciation', '2026-12-21T17:00:00Z')"
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO sentences (session_id, topic, text, difficulty, created_at) "
                "VALUES (1, 'travel', 'Hello world.', 'extreme', '2026-12-21T17:00:00Z')"
            )
