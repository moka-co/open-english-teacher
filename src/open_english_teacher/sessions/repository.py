"""SQLite session metadata + JSONL conversation transcript storage."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from open_english_teacher.db import init_db
from open_english_teacher.logging.activity import compute_active_minutes
from open_english_teacher.logging.events import utc_now_iso
from open_english_teacher.pronunciation.models import WordScore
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

    def _session_file(self, session_id: int) -> Path:
        return self.sessions_dir / f"session_{session_id}.jsonl"

    def _read_session_events(self, session_id: int) -> list[dict[str, object]]:
        path = self._session_file(session_id)
        if not path.is_file():
            return []
        # Not `splitlines()`: it also splits on characters like U+2028 inside a message.
        lines = path.read_text(encoding="utf-8").split("\n")
        return [json.loads(line.strip()) for line in lines if line.strip()]

    def _compute_session_minutes(self, session_id: int) -> float:
        timestamps = [
            str(event["timestamp"])
            for event in self._read_session_events(session_id)
            if event.get("event_type") == "user-action" and isinstance(event.get("timestamp"), str)
        ]
        return compute_active_minutes(timestamps)

    def _is_keep_data_enabled(self, conn: sqlite3.Connection) -> bool:
        row = conn.execute("SELECT keep_data FROM users ORDER BY id ASC LIMIT 1").fetchone()
        if row is None:
            return True
        return int(row["keep_data"]) == 1

    def _has_open_sessions(self, conn: sqlite3.Connection) -> bool:
        row = conn.execute("SELECT 1 FROM sessions WHERE ended_at IS NULL LIMIT 1").fetchone()
        return row is not None

    def _unlink_audio_path(self, audio_path: str | None) -> None:
        if not audio_path:
            return
        candidate = Path(audio_path)
        if not candidate.is_absolute():
            # Handle both "audio/foo.wav" (relative to data_dir) and "data/audio/foo.wav".
            if candidate.parts and candidate.parts[0] == "data" and self.data_dir.name != "data":
                candidate = self.data_dir / Path(*candidate.parts[1:])
            elif candidate.parts and candidate.parts[0] == "data":
                candidate = self.data_dir.parent / candidate
            else:
                candidate = self.data_dir / candidate
        try:
            resolved = candidate.resolve()
            data_root = self.data_dir.resolve()
            if data_root in resolved.parents and resolved.is_file():
                resolved.unlink(missing_ok=True)
        except OSError:
            pass

    def _unlink_all_audio_wavs(self) -> None:
        audio_dir = self.data_dir / "audio"
        if not audio_dir.is_dir():
            return
        for wav in audio_dir.glob("*.wav"):
            wav.unlink(missing_ok=True)

    def purge_ended_session_personal_data(
        self,
        session_id: int,
        *,
        unlink_all_audio_if_no_open: bool = True,
    ) -> None:
        """Remove transcripts, audio, and personal log payloads for an ended session."""
        for event in self._read_session_events(session_id):
            audio_val = event.get("audio_path")
            if isinstance(audio_val, str):
                self._unlink_audio_path(audio_val)

        logs_dir = self.data_dir / "logs"
        word_perf_path = logs_dir / "word_performance.jsonl"
        if word_perf_path.is_file():
            kept_lines: list[str] = []
            for raw_line in word_perf_path.read_text(encoding="utf-8").split("\n"):
                if not raw_line.strip():
                    continue
                entry = json.loads(raw_line)
                if entry.get("session_id") == session_id:
                    audio_val = entry.get("audio_path")
                    if isinstance(audio_val, str):
                        self._unlink_audio_path(audio_val)
                    entry["sentence"] = ""
                    entry["audio_path"] = None
                kept_lines.append(json.dumps(entry, ensure_ascii=False))
            word_perf_path.write_text(
                "\n".join(kept_lines) + ("\n" if kept_lines else ""),
                encoding="utf-8",
            )

        agent_calls_path = logs_dir / "agent_calls.jsonl"
        if agent_calls_path.is_file():
            kept_calls: list[str] = []
            for raw_line in agent_calls_path.read_text(encoding="utf-8").split("\n"):
                if not raw_line.strip():
                    continue
                entry = json.loads(raw_line)
                if entry.get("session_id") != session_id:
                    kept_calls.append(json.dumps(entry, ensure_ascii=False))
            agent_calls_path.write_text(
                "\n".join(kept_calls) + ("\n" if kept_calls else ""),
                encoding="utf-8",
            )

        self._session_file(session_id).unlink(missing_ok=True)

        if unlink_all_audio_if_no_open:
            with self._connect() as conn:
                if not self._has_open_sessions(conn):
                    self._unlink_all_audio_wavs()

    def _close_open_sessions(
        self, conn: sqlite3.Connection, *, exclude_id: int | None = None
    ) -> None:
        now = utc_now_iso()
        # `IS NOT` also matches every id when there is nothing to exclude (NULL).
        open_rows = conn.execute(
            "SELECT id FROM sessions WHERE ended_at IS NULL AND id IS NOT ?", (exclude_id,)
        ).fetchall()
        closed_ids: list[int] = []
        for row in open_rows:
            sid = int(row["id"])
            conn.execute(
                "UPDATE sessions SET ended_at = ?, minutes_active = ? WHERE id = ?",
                (now, self._compute_session_minutes(sid), sid),
            )
            closed_ids.append(sid)

        if closed_ids and not self._is_keep_data_enabled(conn):
            for sid in closed_ids:
                self.purge_ended_session_personal_data(sid, unlink_all_audio_if_no_open=False)
            if not self._has_open_sessions(conn):
                self._unlink_all_audio_wavs()

    def end_active_session(self) -> None:
        """Close any currently open session and apply keep_data=0 cleanup if configured."""
        with self._connect() as conn:
            self._close_open_sessions(conn)

    def purge_closed_sessions_personal_data(self) -> None:
        """Purge personal data for all already-ended sessions."""
        with self._connect() as conn:
            rows = conn.execute("SELECT id FROM sessions WHERE ended_at IS NOT NULL").fetchall()
            has_open = self._has_open_sessions(conn)
        for row in rows:
            self.purge_ended_session_personal_data(
                int(row["id"]), unlink_all_audio_if_no_open=False
            )
        if not has_open:
            self._unlink_all_audio_wavs()

    def delete_all_personal_data(self) -> SessionRecord:
        """Delete all personal audio, transcripts, logs, and practice DB rows, keeping user."""
        self._unlink_all_audio_wavs()
        for session_file in self.sessions_dir.glob("session_*.jsonl"):
            session_file.unlink(missing_ok=True)
        logs_dir = self.data_dir / "logs"
        if logs_dir.is_dir():
            for log_file in logs_dir.glob("*.jsonl"):
                log_file.unlink(missing_ok=True)

        with self._connect() as conn:
            conn.execute("DELETE FROM sentences")
            conn.execute("DELETE FROM sessions")
            conn.execute("DELETE FROM words")
            return self._create_open_session(conn)

    def _create_open_session(self, conn: sqlite3.Connection) -> SessionRecord:
        user = conn.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1").fetchone()
        cursor = conn.execute(
            "INSERT INTO sessions (user_id, focus, started_at, ended_at) VALUES (?, ?, ?, NULL)",
            (user["id"], "pronunciation", utc_now_iso()),
        )
        row = conn.execute("SELECT * FROM sessions WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return SessionRecord(**row)

    def get_session(self, session_id: int) -> SessionRecord | None:
        """Return a session by id, or None if it does not exist."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return SessionRecord(**row) if row is not None else None

    def get_or_create_active_session(self) -> SessionRecord:
        """Return the latest open session, or create a new one if none is open."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE ended_at IS NULL ORDER BY id DESC LIMIT 1"
            ).fetchone()
            if row is not None:
                return SessionRecord(**row)
            return self._create_open_session(conn)

    def append_message(
        self,
        session_id: int,
        role: Literal["user", "assistant"],
        content: str,
        *,
        audio_path: str | None = None,
        examples: list[str] | None = None,
        words: list[Any] | None = None,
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
        if words:
            record["words"] = [item.model_dump() for item in words]
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")

    def get_messages(self, session_id: int) -> list[SessionMessageItem]:
        """Return all persisted chat messages for a session in order."""
        messages: list[SessionMessageItem] = []
        for event in self._read_session_events(session_id):
            role, content = event.get("role"), event.get("content")
            if (
                event.get("event_type") != "chat-message"
                or role not in ("user", "assistant")
                or not isinstance(content, str)
            ):
                continue
            examples = event.get("examples")
            if isinstance(examples, list) and examples:
                examples = [item for item in examples if isinstance(item, str)]
            else:
                examples = None
            raw_words = event.get("words")
            words = (
                [WordScore.model_validate(item) for item in raw_words if isinstance(item, dict)]
                if isinstance(raw_words, list) and raw_words
                else None
            )
            messages.append(
                SessionMessageItem(
                    role=role,
                    content=content,
                    audio_path=event.get("audio_path"),
                    examples=examples,
                    words=words or None,
                )
            )
        return messages

    def to_summary(self, record: SessionRecord) -> SessionSummaryItem:
        """Build a sidebar summary item for a session record."""
        return SessionSummaryItem(
            **record.model_dump(),
            title=default_title(record.started_at),
            message_count=len(self.get_messages(record.id)),
        )

    def list_sessions(self) -> list[SessionSummaryItem]:
        """Return all sessions ordered newest first."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM sessions ORDER BY id DESC").fetchall()
        return [self.to_summary(SessionRecord(**row)) for row in rows]

    def compute_session_minutes(self, session_id: int) -> float:
        """Compute active minutes for a session from its user-action events."""
        return self._compute_session_minutes(session_id)

    def list_session_records(self) -> list[SessionRecord]:
        """Return all session rows ordered newest first."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM sessions ORDER BY id DESC").fetchall()
        return [SessionRecord(**row) for row in rows]

    def activate_session(self, session_id: int) -> SessionRecord:
        """Set a previous session as active (open) and close other open sessions."""
        with self._connect() as conn:
            target = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            if target is None:
                raise KeyError(f"Session {session_id} not found")
            self._close_open_sessions(conn, exclude_id=session_id)
            conn.execute("UPDATE sessions SET ended_at = NULL WHERE id = ?", (session_id,))
            updated = conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
            return SessionRecord(**updated)

    def clear_active_session(self) -> SessionRecord:
        """Close the active session(s) into history and create a fresh empty session."""
        with self._connect() as conn:
            self._close_open_sessions(conn)
            return self._create_open_session(conn)

    def delete_session(self, session_id: int) -> SessionRecord:
        """Delete a single session's transcript file and SQLite row, returning an active session."""
        self._session_file(session_id).unlink(missing_ok=True)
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
