from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.main import create_app


class FakeSessionChatModel(BaseChatModel):
    """Fake chat model for testing session persistence and /clear endpoints."""

    @property
    def _llm_type(self) -> str:
        return "fake-session-chat-model"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        reply = AIMessage(content="Let's practise British English!")
        return ChatResult(generations=[ChatGeneration(message=reply)])


def test_sessions_api_when_chat_sent_and_reopened_resumes_previous_conversation(
    tmp_path: Path,
) -> None:
    # Arrange
    graph = build_tutor_graph(model=FakeSessionChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    initial = client.get("/api/sessions/current").json()
    session_id = initial["session"]["id"]

    # Act
    chat_response = client.post(
        "/api/chat",
        json={
            "session_id": session_id,
            "messages": [{"role": "user", "content": "Practise travel"}],
        },
    )
    resumed = client.get("/api/sessions/current").json()

    # Assert
    assert chat_response.status_code == 200
    assert resumed["session"]["id"] == session_id
    assert resumed["messages"] == [
        {"role": "user", "content": "Practise travel"},
        {"role": "assistant", "content": "Let's practise British English!"},
    ]


def test_sessions_api_when_cleared_and_deleted_updates_history_and_active_session(
    tmp_path: Path,
) -> None:
    # Arrange
    graph = build_tutor_graph(model=FakeSessionChatModel())
    client = TestClient(create_app(tutor_graph=graph, data_dir=tmp_path))
    first_id = client.get("/api/sessions/current").json()["session"]["id"]
    client.post(
        "/api/chat",
        json={
            "session_id": first_id,
            "messages": [{"role": "user", "content": "First chat"}],
        },
    )

    # Act
    cleared = client.post("/api/sessions/clear")
    second_id = cleared.json()["session"]["id"]
    activated = client.post(f"/api/sessions/{first_id}/activate")
    after_delete_one = client.delete(f"/api/sessions/{first_id}")
    after_delete_all = client.delete("/api/sessions")

    # Assert
    assert cleared.status_code == 200
    assert second_id != first_id
    assert cleared.json()["messages"] == []
    assert len(cleared.json()["sessions"]) == 2
    assert activated.status_code == 200
    assert activated.json()["session"]["id"] == first_id
    assert len(activated.json()["messages"]) == 2
    assert after_delete_one.status_code == 200
    remaining_ids = [s["id"] for s in after_delete_one.json()["sessions"]]
    assert first_id not in remaining_ids
    assert second_id in remaining_ids
    assert after_delete_all.status_code == 200
    assert len(after_delete_all.json()["sessions"]) == 1
    assert after_delete_all.json()["messages"] == []
