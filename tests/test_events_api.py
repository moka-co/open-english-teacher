import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app


class FakeLoggingChatModel(BaseChatModel):
    """Fake chat model with reasoning metadata for testing agent-call logging."""

    @property
    def _llm_type(self) -> str:
        return "fake-logging-chat-model"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        reply = AIMessage(
            content="Let's practise British English.",
            additional_kwargs={"reasoning": "Greet student and stay on topic."},
        )
        return ChatResult(generations=[ChatGeneration(message=reply)])


def test_events_action_endpoint_when_posted_persists_user_action(tmp_path: Path) -> None:
    # Arrange
    graph = build_tutor_graph(model=FakeLoggingChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.post(
        "/api/events/action",
        json={"action": "sidebar_switched", "metadata": {"section": "review"}},
    )

    # Assert
    assert response.status_code == 201
    payload = response.json()
    assert payload["logged"] is True
    assert payload["timestamp"].endswith("Z")
    lines = (tmp_path / "logs" / "user_actions.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["action"] == "sidebar_switched"


def test_chat_endpoint_when_called_logs_user_action_and_agent_call(tmp_path: Path) -> None:
    # Arrange
    graph = build_tutor_graph(model=FakeLoggingChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))

    # Act
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "Hello"}]},
    )

    # Assert
    assert response.status_code == 200
    user_lines = (tmp_path / "logs" / "user_actions.jsonl").read_text(encoding="utf-8").splitlines()
    agent_lines = (tmp_path / "logs" / "agent_calls.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(user_lines) == 1
    assert json.loads(user_lines[0])["action"] == "chat_message_sent"
    assert len(agent_lines) == 1
    agent_record = json.loads(agent_lines[0])
    assert agent_record["reply"] == "Let's practise British English."
    assert agent_record["cot"] == "Greet student and stay on topic."
