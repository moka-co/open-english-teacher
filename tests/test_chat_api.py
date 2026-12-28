from pathlib import Path
from typing import Any

import httpx
import openai
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app


class FakeChatModel(BaseChatModel):
    """Fake chat model returning a configurable AIMessage or raising an exception."""

    response_content: Any = "Hello! Let's practise British English pronunciation."
    error_to_raise: Exception | None = None

    @property
    def _llm_type(self) -> str:
        return "fake-chat-model"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        if self.error_to_raise is not None:
            raise self.error_to_raise
        reply = AIMessage(content=self.response_content)
        return ChatResult(generations=[ChatGeneration(message=reply)])


def test_status_endpoint_when_api_key_configured_returns_ready(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # Arrange
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-test-key")
    client = TestClient(create_app(data_dir=tmp_path))

    # Act
    response = client.get("/api/status")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"configured": True, "model": "google/gemini-3.8-flash"}


def test_chat_endpoint_when_valid_messages_sent_returns_tutor_reply(tmp_path: Path) -> None:
    # Arrange
    graph = build_tutor_graph(model=FakeChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "reply": "Hello! Let's practise British English pronunciation.",
        "model": "google/gemini-3.8-flash",
    }


def test_chat_endpoint_when_model_returns_content_blocks_extracts_text(tmp_path: Path) -> None:
    # Arrange
    graph = build_tutor_graph(
        model=FakeChatModel(response_content=[{"type": "text", "text": "Good job!"}])
    )
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "How was that?"}]},
    )

    # Assert
    assert response.status_code == 200
    assert response.json()["reply"] == "Good job!"


def test_chat_endpoint_when_messages_empty_returns_unprocessable_entity(tmp_path: Path) -> None:
    # Arrange
    graph = build_tutor_graph(model=FakeChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.post("/api/chat", json={"messages": []})

    # Assert
    assert response.status_code == 422


def test_chat_endpoint_when_api_key_missing_returns_service_unavailable_with_tip(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    # Arrange
    monkeypatch.setattr("open_english_teacher.llm.load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    client = TestClient(create_app(data_dir=tmp_path))

    # Act
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )

    # Assert
    assert response.status_code == 503
    detail = response.json()["detail"]
    assert "OPENROUTER_API_KEY" in detail["message"]
    assert ".env" in detail["tip"]


def test_chat_endpoint_when_upstream_fails_returns_bad_gateway_with_tip(tmp_path: Path) -> None:
    # Arrange
    request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    upstream_error = openai.APIConnectionError(request=request)
    graph = build_tutor_graph(model=FakeChatModel(error_to_raise=upstream_error))
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )

    # Assert
    assert response.status_code == 502
    detail = response.json()["detail"]
    assert detail["message"]
    assert detail["tip"]


def test_session_start_endpoint_when_called_returns_tutor_opening_prompt(tmp_path: Path) -> None:
    # Arrange
    opening_reply = (
        "Hello! Let's practise British English for B2 First. "
        "Would you like to try a phrase to say out loud?"
    )
    graph = build_tutor_graph(model=FakeChatModel(response_content=opening_reply))
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.post("/api/session/start")

    # Assert
    assert response.status_code == 200
    assert response.json() == {
        "reply": opening_reply,
        "model": "google/gemini-3.8-flash",
    }
