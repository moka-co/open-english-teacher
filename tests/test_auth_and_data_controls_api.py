from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from open_english_teacher.config import Settings
from open_english_teacher.main import create_app
from open_english_teacher.sessions import SessionStore


def _make_client(tmp_path: Path, *, reset_pin: str | None = None) -> TestClient:
    app = create_app(
        data_dir=tmp_path,
        settings=Settings(reset_pin=reset_pin),
    )
    return TestClient(app)


def test_auth_endpoints_when_setup_locked_and_unlocked_enforce_access(tmp_path: Path) -> None:
    # Arrange
    client = _make_client(tmp_path, reset_pin="9999")

    # Act
    status_res = client.get("/api/auth/status")
    unregistered_sessions_res = client.get("/api/sessions/current")

    # Assert
    assert status_res.status_code == 200
    assert status_res.json()["registered"] is False
    assert status_res.json()["unlocked"] is False
    assert unregistered_sessions_res.status_code == 200

    # Act
    setup_res = client.post(
        "/api/auth/setup",
        json={"pin": "1234", "native_language": "italian", "keep_data": False},
    )
    lock_res = client.post("/api/auth/lock")
    locked_res = client.get("/api/sessions/current")
    bad_unlock = client.post("/api/auth/unlock", json={"pin": "0000"})
    good_unlock = client.post("/api/auth/unlock", json={"pin": "1234"})
    unlocked_sessions_res = client.get("/api/sessions/current")

    # Assert
    assert setup_res.status_code == 200
    assert setup_res.json()["registered"] is True
    assert setup_res.json()["unlocked"] is True
    assert setup_res.json()["native_language"] == "italian"
    assert setup_res.json()["keep_data"] is False
    assert lock_res.status_code == 200
    assert lock_res.json()["unlocked"] is False
    assert locked_res.status_code == 401
    assert "locked" in locked_res.json()["detail"]["message"].lower()
    assert bad_unlock.status_code == 401
    assert good_unlock.status_code == 200
    assert good_unlock.json()["unlocked"] is True
    assert good_unlock.json()["pin_reset"] is False
    assert unlocked_sessions_res.status_code == 200


def test_auth_reset_pin_when_valid_preserves_data_and_unlocks(tmp_path: Path) -> None:
    # Arrange
    client = _make_client(tmp_path, reset_pin="8888")
    client.post(
        "/api/auth/setup",
        json={"pin": "1234", "native_language": "generic", "keep_data": True},
    )
    client.post("/api/auth/lock")

    # Act
    res = client.post(
        "/api/auth/reset-pin",
        json={"reset_pin": "8888", "new_pin": "5678"},
    )
    client.post("/api/auth/lock")
    reunlock_res = client.post("/api/auth/unlock", json={"pin": "5678"})

    # Assert
    assert res.status_code == 200
    assert res.json()["unlocked"] is True
    assert res.json()["pin_reset"] is True
    assert reunlock_res.status_code == 200


def test_keep_data_zero_when_session_locked_or_ended_purges_personal_data_keeps_stats(
    tmp_path: Path,
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    session = store.get_or_create_active_session()
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    wav_file = audio_dir / "sample.wav"
    wav_file.write_bytes(b"RIFF")

    tts_dir = tmp_path / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    tts_file = tts_dir / "cached.mp3"
    tts_file.write_bytes(b"ID3")

    store.append_message(session.id, "user", "hello", audio_path="audio/sample.wav")

    logs_dir = tmp_path / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    (logs_dir / "agent_calls.jsonl").write_text(
        json.dumps({"session_id": session.id, "prompt": "secret"}) + "\n",
        encoding="utf-8",
    )
    (logs_dir / "word_performance.jsonl").write_text(
        json.dumps(
            {
                "session_id": session.id,
                "sentence_id": 1,
                "sentence": "The ship is here.",
                "word_scores": {"1:the": 0.0, "2:ship": 0.5},
                "audio_path": "audio/sample.wav",
                "attempt": 1,
                "source": "practice",
                "timestamp": "2026-01-01T00:00:00Z",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (logs_dir / "user_actions.jsonl").write_text(
        json.dumps(
            {
                "event_type": "user-action",
                "action": "voice_message_sent",
                "session_id": session.id,
                "metadata": {"audio_path": "audio/sample.wav"},
                "timestamp": "2026-01-01T00:00:00Z",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    client = _make_client(tmp_path)
    client.post(
        "/api/auth/setup",
        json={"pin": "1234", "native_language": "italian", "keep_data": False},
    )

    # Act: locking with keep_data=False ends the open session and purges personal data immediately
    lock_res = client.post("/api/auth/lock")

    # Assert
    assert lock_res.status_code == 200
    assert not wav_file.exists()
    assert not (tmp_path / "sessions" / f"session_{session.id}.jsonl").exists()
    assert (logs_dir / "agent_calls.jsonl").read_text(encoding="utf-8") == ""
    perf_entry = json.loads((logs_dir / "word_performance.jsonl").read_text(encoding="utf-8"))
    assert perf_entry["sentence"] == ""
    assert perf_entry["word_scores"] == {}
    assert perf_entry["audio_path"] is None
    assert perf_entry["sentence_id"] == 1
    action_entry = json.loads((logs_dir / "user_actions.jsonl").read_text(encoding="utf-8"))
    assert "audio_path" not in action_entry["metadata"]
    assert tts_file.exists()


def test_activate_session_when_purged_and_reended_preserves_prior_minutes_active(
    tmp_path: Path,
) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    first = store.get_or_create_active_session()
    with store._connect() as conn:
        conn.execute(
            "UPDATE sessions SET ended_at = ?, minutes_active = 4.5 WHERE id = ?",
            ("2026-01-01T10:10:00Z", first.id),
        )
    store.purge_ended_session_personal_data(first.id)

    # Act
    reactivated = store.activate_session(first.id)
    store.end_active_session()
    reended = store.get_session(first.id)

    # Assert
    assert reactivated.minutes_active == 4.5
    assert reended is not None
    assert reended.minutes_active == 4.5


def test_delete_session_when_recording_exists_removes_wav_file(tmp_path: Path) -> None:
    # Arrange
    store = SessionStore(data_dir=tmp_path)
    session = store.get_or_create_active_session()
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    wav_file = audio_dir / "clip.wav"
    wav_file.write_bytes(b"RIFF")
    store.append_message(session.id, "user", "hello", audio_path="audio/clip.wav")

    # Act
    store.delete_session(session.id)

    # Assert
    assert not wav_file.exists()


def test_delete_my_data_when_called_wipes_personal_data_and_keeps_user_and_tts(
    tmp_path: Path,
) -> None:
    # Arrange
    client = _make_client(tmp_path)
    client.post(
        "/api/auth/setup",
        json={"pin": "1234", "native_language": "italian", "keep_data": True},
    )
    tts_dir = tmp_path / "tts"
    tts_dir.mkdir(parents=True, exist_ok=True)
    tts_file = tts_dir / "keep.mp3"
    tts_file.write_bytes(b"ID3")

    # Act
    res = client.post("/api/user/delete-data")
    status = client.get("/api/auth/status").json()

    # Assert
    assert res.status_code == 200
    payload = res.json()
    assert payload["messages"] == []
    assert len(payload["sessions"]) == 1
    assert tts_file.exists()
    assert status["registered"] is True
    assert status["native_language"] == "italian"
