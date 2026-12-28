from datetime import datetime
from pathlib import Path

import pytest

from open_english_teacher.sessions import SessionStore


def _expected_title(started_at: str) -> str:
    local = datetime.fromisoformat(started_at).astimezone()
    return f"{local.day} {local:%b}, {local:%H:%M}"


def test_session_store_when_chat_is_new_names_it_after_local_start_time(
    tmp_path: Path,
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)

    # Act
    record = store.get_or_create_active_session()
    summary = store.to_summary(record)

    # Assert
    assert summary.title == _expected_title(record.started_at)


def test_session_store_when_message_sent_keeps_default_name(
    tmp_path: Path,
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    record = store.get_or_create_active_session()
    default_title = store.to_summary(record).title

    # Act
    store.append_message(record.id, "user", "Hello tutor")

    # Assert
    assert store.to_summary(record).title == default_title


def test_session_store_when_resumed_returns_latest_open_session_and_messages(
    tmp_path: Path,
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    first = store.get_or_create_active_session()
    store.append_message(first.id, "user", "Hello tutor")
    store.append_message(first.id, "assistant", "Hello! Ready to practise?")

    # Act
    resumed = store.get_or_create_active_session()
    messages = store.get_messages(resumed.id)

    # Assert
    assert resumed.id == first.id
    assert [(m.role, m.content) for m in messages] == [
        ("user", "Hello tutor"),
        ("assistant", "Hello! Ready to practise?"),
    ]


def test_session_store_when_cleared_archives_old_session_and_opens_new_one(
    tmp_path: Path,
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    first = store.get_or_create_active_session()
    store.append_message(first.id, "user", "First topic")
    store.append_message(first.id, "assistant", "Lovely!")

    # Act
    second = store.clear_active_session()
    summaries = store.list_sessions()

    # Assert
    assert second.id != first.id
    assert store.get_messages(second.id) == []
    assert [s.id for s in summaries] == [first.id]
    archived = next(s for s in summaries if s.id == first.id)
    assert archived.ended_at is not None
    assert archived.title == _expected_title(first.started_at)


def test_session_store_when_deleted_or_cleared_all_removes_logs_and_rows(
    tmp_path: Path,
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    first = store.get_or_create_active_session()
    store.append_message(first.id, "user", "One")
    second = store.clear_active_session()
    store.append_message(second.id, "user", "Two")
    store.append_message(second.id, "assistant", "Well done!")

    # Act
    after_single_delete = store.delete_session(first.id)
    remaining_ids = [s.id for s in store.list_sessions()]
    after_delete_all = store.delete_all_sessions()
    final_summaries = store.list_sessions()

    # Assert
    assert after_single_delete.id == second.id
    assert remaining_ids == [second.id]
    assert not (tmp_path / "sessions" / f"session_{first.id}.jsonl").exists()
    assert after_delete_all.id != second.id
    assert final_summaries == []
    assert store.get_messages(after_delete_all.id) == []


def test_list_sessions_when_tutor_has_not_answered_leaves_chat_out_even_after_deleting(
    tmp_path: Path,
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    used = store.get_or_create_active_session()
    store.append_message(used.id, "user", "Hello tutor")
    store.append_message(used.id, "assistant", "Hello!")
    unanswered = store.clear_active_session()
    store.append_message(unanswered.id, "user", "Anyone there?")
    empty = store.clear_active_session()

    # Act
    before = [s.id for s in store.list_sessions()]
    store.delete_session(empty.id)
    store.delete_session(used.id)
    after = store.list_sessions()

    # Assert
    assert before == [used.id]
    assert after == []


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\u0085"])
def test_get_messages_when_content_has_unicode_line_separator_returns_message_intact(
    tmp_path: Path, separator: str
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    record = store.get_or_create_active_session()
    content = f"First line{separator}second line"
    store.append_message(record.id, "user", content)
    store.append_message(record.id, "assistant", "Well done!")

    # Act
    messages = store.get_messages(record.id)

    # Assert
    assert [message.content for message in messages] == [content, "Well done!"]
