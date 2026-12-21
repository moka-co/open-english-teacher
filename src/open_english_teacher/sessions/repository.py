"""SQLite session metadata + JSONL conversation transcript storage."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Literal

from open_english_teacher.db import init_db
from open_english_teacher.logging.activity import compute_active_minutes
from open_english_teacher.logging.events import utc_now_iso
from open_english_teacher.sessions.models import (
    SessionMessageItem,
    SessionRecord,
    SessionSummaryItem,
)


def default_title(started_at: str) -> str:
    """Name a chat after its start date and time, in this computer's time zone."""
    local = datetime.fromisoformat(started_at).astimezone()
    return f"{local.day} {local:%b}, {local:%H:%M}"


class SessionStore:
    """Manages SQLite `sessions` rows and `data/sessions/session_<id>.jsonl` transcripts."""

    def __init__(self, data_dir: Path | str = Path("data")) -> None:
        self.data_dir = Path(data_dir)
        self.db_path = self.data_dir / "app.db"
        self.sessions_dir = self.data_dir / "sessions"
        init_db(self.db_path)
        self.sessions_dir.mkdir(parents=True, exist_ok=True)
        self._ensure_default_user()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _ensure_default_user(self) -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
            if row is None:
                conn.execute(
                    "INSERT INTO users (pin_hash, native_language, created_at) VALUES (?, ?, ?)",
                    ("", "unspecified", utc_now_iso()),
                )

    def _default_user_id(self, conn: sqlite3.Connection) -> int:
        row = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
        return int(row["id"])

    def _session_file(self, session_id: int) -> Path:
        return self.sessions_dir / f"session_{session_id}.jsonl"

    @staticmethod
    def _row_to_record(row: sqlite3.Row) -> SessionRecord:
        return SessionRecord(
            id=int(row["id"]),
            user_id=int(row["user_id"]),
            focus=str(row["focus"]),
            started_at=str(row["started_at"]),
            ended_at=str(row["ended_at"]) if row["ended_at"] is not None else None,
            new_words_learned=int(row["new_words_learned"]),
            words_corrected=int(row["words_corrected"]),
            minutes_active=(
                float(row["minutes_active"]) if row["minutes_active"] is not None else None
            ),
        )

    def _read_session_events(self, session_id: int) -> list[dict[str, object]]:
        path = self._session_file(session_id)
        if not path.is_file():
            return []
        events: list[dict[str, object]] = []
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line:
                continue
            events.append(json.loads(line))
        return events

    def _compute_session_minutes(self, session_id: int) -> float:
        timestamps = [
            str(event["timestamp"])
            for event in self._read_session_events(session_id)
            if event.get("event_type") == "user-action" and isinstance(event.get("timestamp"), str)
        ]
        return compute_active_minutes(timestamps)

    def _close_open_sessions(
        self, conn: sqlite3.Connection, *, exclude_id: int | None = None
    ) -> None:
        now = utc_now_iso()
        if exclude_id is None:
            open_rows = conn.execute("SELECT id FROM sessions WHERE ended_at IS NULL").fetchall()
        else:
            open_rows = conn.execute(
                "SELECT id FROM sessions WHERE ended_at IS NULL AND id != ?",
                (exclude_id,),
            ).fetchall()

        for row in open_rows:
            sid = int(row["id"])
            minutes = self._compute_session_minutes(sid)
            conn.execute(
                "UPDATE sessions SET ended_at = ?, minutes_active = ? WHERE id = ?",
                (now, minutes, sid),
            )

    def _create_open_session(self, conn: sqlite3.Connection) -> SessionRecord:
        user_id = self._default_user_id(conn)
        started_at = utc_now_iso()
        cursor = conn.execute(
            "INSERT INTO sessions (user_id, focus, started_at, ended_at) VALUES (?, ?, ?, NULL)",
            (user_id, "pronunciation", started_at),
        )
        session_id = int(cursor.lastrowid)
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return self._row_to_record(row)

    def get_or_create_active_session(self) -> SessionRecord:
        """Return the latest open session, or create a new one if none is open."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE ended_at IS NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row is not None:
                return self._row_to_record(row)
            return self._create_open_session(conn)

    def append_message(
        self,
        session_id: int,
        role: Literal["user", "assistant"],
        content: str,
        *,
        audio_path: str | None = None,
        examples: list[str] | None = None,
    ) -> None:
        """Append a chat message to the session's JSONL transcript."""
        path = self._session_file(session_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        record: dict[str, object] = {
            "event_type": "chat-message",
            "session_id": session_id,
            "role": role,
            "content": content,
            "timestamp": utc_now_iso(),
        }
        if audio_path is not None:
            record["audio_path"] = audio_path
        if examples:
            record["examples"] = examples
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def get_messages(self, session_id: int) -> list[SessionMessageItem]:
        """Return all persisted chat messages for a session in order."""
        messages: list[SessionMessageItem] = []
        for event in self._read_session_events(session_id):
            if event.get("event_type") == "chat-message":
                role = event.get("role")
                content = event.get("content")
                if role in ("user", "assistant") and isinstance(content, str):
                    raw_examples = event.get("examples")
                    examples = (
                        [item for item in raw_examples if isinstance(item, str)]
                        if isinstance(raw_examples, list) and raw_examples
                        else None
                    )
                    messages.append(
                        SessionMessageItem(
                            role=role,
                            content=content,
                            audio_path=event.get("audio_path"),
                            examples=examples,
                        )
                    )
        return messages

    def to_summary(self, record: SessionRecord) -> SessionSummaryItem:
        """Build a sidebar summary item for a session record."""
        messages = self.get_messages(record.id)
        return SessionSummaryItem(
            id=record.id,
            title=default_title(record.started_at),
            started_at=record.started_at,
            ended_at=record.ended_at,
            minutes_active=record.minutes_active,
            message_count=len(messages),
        )

    def list_sessions(self) -> list[SessionSummaryItem]:
        """Return all sessions ordered newest first."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM sessions ORDER BY id DESC").fetchall()
        return [self.to_summary(self._row_to_record(row)) for row in rows]

    def activate_session(self, session_id: int) -> SessionRecord:
        """Set a previous session as active (open) and close other open sessions."""
        with self._connect() as conn:
            target = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if target is None:
                raise KeyError(f"Session {session_id} not found")
            self._close_open_sessions(conn, exclude_id=session_id)
            conn.execute("UPDATE sessions SET ended_at = NULL WHERE id = ?", (session_id,))
            updated = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            return self._row_to_record(updated)

    def clear_active_session(self) -> SessionRecord:
        """Close the active session(s) into history and create a fresh empty session."""
        with self._connect() as conn:
            self._close_open_sessions(conn)
            return self._create_open_session(conn)

    def delete_session(self, session_id: int) -> SessionRecord:
        """Delete a single session's transcript file and SQLite row, returning an active session."""
        path = self._session_file(session_id)
        if path.is_file():
            path.unlink()
        with self._connect() as conn:
            conn.execute("DELETE FROM sentences WHERE session_id = ?", (session_id,))
            conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        return self.get_or_create_active_session()

    def delete_all_sessions(self) -> SessionRecord:
        """Delete all session transcripts and rows, returning one fresh empty session."""
        for path in self.sessions_dir.glob("session_*.jsonl"):
            path.unlink()
        with self._connect() as conn:
            conn.execute("DELETE FROM sentences")
            conn.execute("DELETE FROM sessions")
            return self._create_open_session(conn)
