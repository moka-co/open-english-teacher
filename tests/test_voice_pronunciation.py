import json
from pathlib import Path

from fastapi.testclient import TestClient

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app
from open_english_teacher.pronunciation import PronunciationChecker
from pronunciation_fakes import FakeRecognizer, FakeTranscriber, make_dictionary
from test_voice_api import RecordingFakeChatModel, _make_wav_b64

AUDIO = _make_wav_b64([2000, -2000, 1500])


def _client(tmp_path: Path, model: RecordingFakeChatModel, **app_kwargs) -> TestClient:
    graph = build_tutor_graph(model=model)
    return TestClient(create_app(tutor_graph=graph, data_dir=tmp_path, **app_kwargs))


def _checker(tmp_path: Path) -> PronunciationChecker:
    dictionary = make_dictionary(tmp_path)
    return PronunciationChecker(
        recognizer=FakeRecognizer("ʃ iː p ɪ z b ɪ ɡ"),
        transcriber=FakeTranscriber("Ship is big"),
        load_dictionary=lambda: dictionary,
    )


def test_voice_chat_when_word_mispronounced_gives_tutor_and_client_per_word_result(
    tmp_path: Path,
) -> None:
    # Arrange
    model = RecordingFakeChatModel(recorded_messages=[])
    client = _client(tmp_path, model, pronunciation_checker=_checker(tmp_path))

    # Act
    response = client.post("/api/voice/chat", json={"audio_base64": AUDIO})

    # Assert
    prompt = model.recorded_messages[0][-1].content[0]["text"]
    assert "- ship: MISPRONOUNCED" in prompt
    assert "- big: OK" in prompt
    payload = response.json()
    assert payload["pronunciation_status"] == "checked"
    assert [word["word"] for word in payload["words"] if word["wrong"]] == ["ship"]
    log = (tmp_path / "logs" / "word_performance.jsonl").read_text(encoding="utf-8")
    assert json.loads(log)["word_scores"] == {"1:ship": 0.33, "2:is": 0.0, "3:big": 0.0}


def test_voice_chat_when_tutor_proposed_a_sentence_passes_it_to_transcriber(
    tmp_path: Path,
) -> None:
    # Arrange
    checker = _checker(tmp_path)
    client = _client(tmp_path, RecordingFakeChatModel(), pronunciation_checker=checker)

    # Act
    client.post(
        "/api/voice/chat",
        json={
            "audio_base64": AUDIO,
            "messages": [{"role": "assistant", "content": "Say: ship is big"}],
        },
    )

    # Assert
    assert checker.transcriber.contexts == ["Say: ship is big"]


def test_voice_chat_when_no_checker_configured_tells_tutor_not_to_judge(tmp_path: Path) -> None:
    # Arrange
    model = RecordingFakeChatModel(recorded_messages=[])
    client = _client(tmp_path, model)

    # Act
    response = client.post("/api/voice/chat", json={"audio_base64": AUDIO})

    # Assert
    assert "Do not judge" in model.recorded_messages[0][-1].content[0]["text"]
    assert response.json()["pronunciation_status"] == "unavailable"
    assert response.json()["words"] == []
