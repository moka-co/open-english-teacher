import sqlite3
from pathlib import Path

DEFAULT_DB_PATH = Path("data/app.db")

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pin_hash TEXT NOT NULL,
    native_language TEXT NOT NULL DEFAULT 'unspecified'
        CHECK (native_language IN ('unspecified', 'italian', 'generic')),
    plan_path TEXT,
    keep_data INTEGER NOT NULL DEFAULT 1 CHECK (keep_data IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS words (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    word TEXT NOT NULL UNIQUE,
    phonemes TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'unseen'
        CHECK (status IN ('unseen', 'learned', 'wrong', 'corrected')),
    times_wrong INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    focus TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    new_words_learned INTEGER NOT NULL DEFAULT 0,
    words_corrected INTEGER NOT NULL DEFAULT 0,
    minutes_active REAL
);

CREATE TABLE IF NOT EXISTS sentences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL REFERENCES sessions(id),
    topic TEXT NOT NULL,
    text TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('easy', 'medium', 'hard')),
    passed INTEGER NOT NULL DEFAULT 0 CHECK (passed IN (0, 1)),
    wrong_words TEXT,
    review_step INTEGER,
    next_review_at TEXT,
    created_at TEXT NOT NULL
);
"""


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> Path:
    """Create the SQLite database file and empty MVP tables if missing."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_file) as conn:
        conn.executescript(SCHEMA_SQL)
    return db_file
