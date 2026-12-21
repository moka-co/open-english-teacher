"""Append-only JSONL event writer for category and per-session logs."""

from pathlib import Path

from open_english_teacher.logging.events import (
    AgentCallEvent,
    UserActionEvent,
    WordPerformanceEvent,
)


class EventLogger:
    """Writes structured events to category `.jsonl` files and session `.jsonl` logs."""

    def __init__(self, data_dir: Path | str = Path("data")) -> None:
        self.data_dir = Path(data_dir)

    def _write_event(
        self, category: str, event: UserActionEvent | AgentCallEvent | WordPerformanceEvent
    ) -> None:
        paths = [self.data_dir / "logs" / f"{category}.jsonl"]
        if event.session_id is not None:
            paths.append(self.data_dir / "sessions" / f"session_{event.session_id}.jsonl")
        for path in paths:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(event.model_dump_json() + "\n")

    def log_user_action(self, event: UserActionEvent) -> None:
        self._write_event("user_actions", event)

    def log_agent_call(self, event: AgentCallEvent) -> None:
        self._write_event("agent_calls", event)

    def log_word_performance(self, event: WordPerformanceEvent) -> None:
        self._write_event("word_performance", event)
