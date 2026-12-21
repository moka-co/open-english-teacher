from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from open_english_teacher.agent import build_tutor_graph
from open_english_teacher.prompts import load_prompt


class FakeTutorChatModel(BaseChatModel):
    """In-memory fake chat model for testing the tutor graph without network calls."""

    calls: list[list[BaseMessage]] = []

    @property
    def _llm_type(self) -> str:
        return "fake-tutor-chat-model"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls.append(list(messages))
        reply = AIMessage(content="Let's practise British pronunciation.")
        return ChatResult(generations=[ChatGeneration(message=reply)])


def test_tutor_graph_when_invoked_prepends_system_prompt_and_returns_ai_reply() -> None:
    # Arrange
    fake_model = FakeTutorChatModel()
    graph = build_tutor_graph(model=fake_model, level="B2 First")

    # Act
    result = graph.invoke({"messages": [HumanMessage(content="Hello")]})

    # Assert
    assert len(fake_model.calls) == 1
    sent_messages = fake_model.calls[0]
    assert isinstance(sent_messages[0], SystemMessage)
    assert "B2 First" in str(sent_messages[0].content)
    assert isinstance(sent_messages[1], HumanMessage)
    assert sent_messages[1].content == "Hello"
    assert isinstance(result["messages"][-1], AIMessage)
    assert result["messages"][-1].content == "Let's practise British pronunciation."


def test_tutor_graph_when_system_message_already_present_does_not_duplicate_it() -> None:
    # Arrange
    fake_model = FakeTutorChatModel()
    graph = build_tutor_graph(model=fake_model, level="B2 First")
    initial_messages = [
        SystemMessage(content="Custom system"),
        HumanMessage(content="Hi"),
    ]

    # Act
    graph.invoke({"messages": initial_messages})

    # Assert
    assert len(fake_model.calls) == 1
    sent_messages = fake_model.calls[0]
    system_messages = [msg for msg in sent_messages if isinstance(msg, SystemMessage)]
    assert len(system_messages) == 1
    assert system_messages[0].content == "Custom system"


def test_tutor_graph_when_invoked_includes_restrictions_in_system_message() -> None:
    # Arrange
    fake_model = FakeTutorChatModel()
    graph = build_tutor_graph(model=fake_model, level="B2 First")

    # Act
    graph.invoke({"messages": [HumanMessage(content="Hello")]})

    # Assert
    assert len(fake_model.calls) == 1
    system_content = str(fake_model.calls[0][0].content).lower()
    assert "b2 first" in system_content
    assert "learning english" in system_content
    assert "out loud" in system_content
    assert "you cannot judge pronunciation by ear" in system_content


def test_load_prompt_when_pronunciation_rules_loaded_limits_judgements_to_the_check() -> None:
    # Arrange
    level = "B2 First"

    # Act
    rules = load_prompt("pronunciation_rules", level=level)

    # Assert
    assert "Pronunciation check" in rules
    assert "You cannot judge pronunciation by ear" in rules
