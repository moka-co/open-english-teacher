import json
from pathlib import Path

from open_english_teacher.logging import (
    AgentCallEvent,
    EventLogger,
    UserActionEvent,
    WordPerformanceEvent,
)


def test_event_logger_when_events_logged_writes_category_and_session_jsonl(
    tmp_path: Path,
) -> None:
    # Arrange
    logger = EventLogger(data_dir=tmp_path)
    user_event = UserActionEvent(
        action="chat_message_sent",
        session_id=7,
        metadata={"length": 12},
        timestamp="2026-12-21T10:00:00Z",
    )
    agent_event = AgentCallEvent(
        session_id=7,
        model="google/gemini-3.8-flash",
        input_messages=[{"role": "user", "content": "Hello"}],
        reply="Hi there!",
        cot="Keep it brief.",
        duration_ms=123.4,
        timestamp="2026-12-21T10:00:01Z",
    )
    word_event = WordPerformanceEvent(
        session_id=7,
        sentence="Hello world.",
        word_scores={"hello": 0.0, "world": 0.5},
        audio_path="audio/sample.wav",
        timestamp="2026-12-21T10:00:02Z",
    )

    # Act
    logger.log_user_action(user_event)
    logger.log_agent_call(agent_event)
    logger.log_word_performance(word_event)

    # Assert
    user_lines = (tmp_path / "logs" / "user_actions.jsonl").read_text(encoding="utf-8").splitlines()
    agent_lines = (tmp_path / "logs" / "agent_calls.jsonl").read_text(encoding="utf-8").splitlines()
    word_lines = (
        (tmp_path / "logs" / "word_performance.jsonl").read_text(encoding="utf-8").splitlines()
    )
    session_lines = (
        (tmp_path / "sessions" / "session_7.jsonl").read_text(encoding="utf-8").splitlines()
    )

    assert len(user_lines) == 1
    assert json.loads(user_lines[0])["event_type"] == "user-action"
    assert len(agent_lines) == 1
    assert json.loads(agent_lines[0])["cot"] == "Keep it brief."
    assert len(word_lines) == 1
    assert json.loads(word_lines[0])["word_scores"]["world"] == 0.5
    assert [json.loads(line)["event_type"] for line in session_lines] == [
        "user-action",
        "agent-call",
        "word-performance",
    ]
