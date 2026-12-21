"""Append-only JSONL event writer for category and per-session logs."""

from pathlib import Path

from pydantic import BaseModel

from open_english_teacher.logging.events import (
    AgentCallEvent,
    UserActionEvent,
    WordPerformanceEvent,
)


class EventLogger:
    """Writes structured events to category `.jsonl` files and session `.jsonl` logs."""

    def __init__(self, data_dir: Path | str = Path("data")) -> None:
        self.data_dir = Path(data_dir)
        self.logs_dir = self.data_dir / "logs"
        self.sessions_dir = self.data_dir / "sessions"

    def _append_line(self, path: Path, payload: BaseModel) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(payload.model_dump_json() + "\n")

    def _write_event(
        self, category_filename: str, event: BaseModel, session_id: int | None
    ) -> None:
        self._append_line(self.logs_dir / category_filename, event)
        if session_id is not None:
            self._append_line(self.sessions_dir / f"session_{session_id}.jsonl", event)

    def log_user_action(self, event: UserActionEvent) -> None:
        """Persist a user-action event."""
        self._write_event("user_actions.jsonl", event, event.session_id)

    def log_agent_call(self, event: AgentCallEvent) -> None:
        """Persist an agent-call event."""
        self._write_event("agent_calls.jsonl", event, event.session_id)

    def log_word_performance(self, event: WordPerformanceEvent) -> None:
        """Persist a word-performance event."""
        self._write_event("word_performance.jsonl", event, event.session_id)
