from pathlib import Path

from fastapi.testclient import TestClient

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app
from test_voice_api import RecordingFakeChatModel, _make_wav_b64


def _client(data_dir: Path) -> TestClient:
    graph = build_tutor_graph(model=RecordingFakeChatModel())
    return TestClient(create_app(tutor_graph=graph, data_dir=data_dir))


def test_get_recording_when_file_exists_returns_wav_bytes(tmp_path: Path) -> None:
    # Arrange
    client = _client(tmp_path)
    audio_b64 = _make_wav_b64([2000, -2000, 1500])
    audio_path = client.post("/api/voice/chat", json={"audio_base64": audio_b64}).json()[
        "audio_path"
    ]

    # Act
    response = client.get(f"/api/voice/recordings/{audio_path.removeprefix('audio/')}")

    # Assert
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    assert response.content == (tmp_path / audio_path).read_bytes()


def test_get_recording_when_file_missing_returns_not_found(tmp_path: Path) -> None:
    # Arrange
    client = _client(tmp_path)

    # Act
    response = client.get("/api/voice/recordings/20261221T170000Z_12345678.wav")

    # Assert
    assert response.status_code == 404
    assert response.json()["detail"]["tip"]


def test_get_recording_when_name_not_generated_by_app_returns_not_found(tmp_path: Path) -> None:
    # Arrange
    client = _client(tmp_path)
    (tmp_path / "audio").mkdir(exist_ok=True)
    (tmp_path / "audio" / "notes.wav").write_bytes(b"private")

    # Act
    responses = [
        client.get("/api/voice/recordings/notes.wav"),
        client.get("/api/voice/recordings/..%5Capp.db"),
    ]

    # Assert
    assert [response.status_code for response in responses] == [404, 404]


def test_voice_chat_when_turn_saved_history_keeps_the_recording_path(tmp_path: Path) -> None:
    # Arrange
    client = _client(tmp_path)
    session_id = client.get("/api/sessions/current").json()["session"]["id"]
    audio_b64 = _make_wav_b64([2000, -2000, 1500])

    # Act
    audio_path = client.post(
        "/api/voice/chat", json={"audio_base64": audio_b64, "session_id": session_id}
    ).json()["audio_path"]
    messages = client.get("/api/sessions/current").json()["messages"]

    # Assert
    assert messages[0]["audio_path"] == audio_path
    assert "audio_path" not in messages[1]
