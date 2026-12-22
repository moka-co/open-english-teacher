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


def test_auth_setup_unlock_lock_and_middleware_protection(tmp_path: Path) -> None:
    # Arrange
    client = _make_client(tmp_path, reset_pin="9999")

    # Act: initial status is unregistered & unlocked=False, /api/sessions/current allowed
    status_res = client.get("/api/auth/status")
    assert status_res.status_code == 200
    assert status_res.json()["registered"] is False
    assert status_res.json()["unlocked"] is False
    assert client.get("/api/sessions/current").status_code == 200

    # Act: setup user
    setup_res = client.post(
        "/api/auth/setup",
        json={"pin": "1234", "native_language": "italian", "keep_data": False},
    )
    assert setup_res.status_code == 200
    assert setup_res.json()["registered"] is True
    assert setup_res.json()["unlocked"] is True
    assert setup_res.json()["native_language"] == "italian"
    assert setup_res.json()["keep_data"] is False

    # Act: lock app
    lock_res = client.post("/api/auth/lock")
    assert lock_res.status_code == 200
    assert lock_res.json()["unlocked"] is False

    # Assert: protected endpoint returns 401 when locked
    locked_res = client.get("/api/sessions/current")
    assert locked_res.status_code == 401
    assert "locked" in locked_res.json()["detail"]["message"].lower()

    # Act: wrong PIN returns 401
    bad_unlock = client.post("/api/auth/unlock", json={"pin": "0000"})
    assert bad_unlock.status_code == 401

    # Act: correct PIN unlocks
    good_unlock = client.post("/api/auth/unlock", json={"pin": "1234"})
    assert good_unlock.status_code == 200
    assert good_unlock.json()["unlocked"] is True
    assert good_unlock.json()["pin_reset"] is False
    assert client.get("/api/sessions/current").status_code == 200


def test_auth_reset_pin_preserves_data_and_unlocks(tmp_path: Path) -> None:
    # Arrange
    client = _make_client(tmp_path, reset_pin="8888")
    client.post(
        "/api/auth/setup",
        json={"pin": "1234", "native_language": "generic", "keep_data": True},
    )
    client.post("/api/auth/lock")

    # Act: reset PIN using RESET_PIN
    res = client.post(
        "/api/auth/reset-pin",
        json={"reset_pin": "8888", "new_pin": "5678"},
    )

    # Assert
    assert res.status_code == 200
    assert res.json()["unlocked"] is True
    assert res.json()["pin_reset"] is True
    client.post("/api/auth/lock")
    assert client.post("/api/auth/unlock", json={"pin": "5678"}).status_code == 200


def test_keep_data_zero_purges_ended_session_personal_data_but_keeps_stats(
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
                "audio_path": "audio/sample.wav",
                "attempt": 1,
                "source": "practice",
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

    # Act: end active session
    end_res = client.post("/api/sessions/end")

    # Assert
    assert end_res.status_code == 200
    assert not wav_file.exists()
    assert not (tmp_path / "sessions" / f"session_{session.id}.jsonl").exists()
    assert (logs_dir / "agent_calls.jsonl").read_text(encoding="utf-8") == ""
    perf_entry = json.loads((logs_dir / "word_performance.jsonl").read_text(encoding="utf-8"))
    assert perf_entry["sentence"] == ""
    assert perf_entry["audio_path"] is None
    assert perf_entry["sentence_id"] == 1
    assert tts_file.exists()


def test_delete_my_data_wipes_personal_data_and_keeps_user_and_tts(tmp_path: Path) -> None:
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

    # Assert
    assert res.status_code == 200
    payload = res.json()
    assert payload["messages"] == []
    assert len(payload["sessions"]) == 1
    assert tts_file.exists()
    # User registration is preserved
    status = client.get("/api/auth/status").json()
    assert status["registered"] is True
    assert status["native_language"] == "italian"
