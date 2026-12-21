"""Minimal LangGraph tutor agent scaffold."""

from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AnyMessage, SystemMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.llm import create_openrouter_chat_model
from open_english_teacher.prompts import load_prompt


class TutorAgentState(TypedDict):
    """Conversation state for the tutor LangGraph."""

    messages: Annotated[list[AnyMessage], add_messages]


def build_tutor_graph(
    *,
    model: BaseChatModel | None = None,
    level: str = "B2 First",
    prompts_dir: Path | None = None,
) -> CompiledStateGraph:
    """Build and compile the minimal tutor LangGraph."""
    chat_model = model if model is not None else create_openrouter_chat_model()
    tutor_prompt = load_prompt("tutor_system", prompts_dir=prompts_dir, level=level)
    restrictions_prompt = load_prompt("agent_restrictions", prompts_dir=prompts_dir, level=level)
    pronunciation_prompt = load_prompt("pronunciation_rules", prompts_dir=prompts_dir)
    system_prompt = f"{tutor_prompt}\n\n{restrictions_prompt}\n\n{pronunciation_prompt}"

    def tutor_node(state: TutorAgentState) -> dict[str, list[AnyMessage]]:
        messages = state["messages"]
        if not messages or not isinstance(messages[0], SystemMessage):
            prompt_messages: list[AnyMessage] = [SystemMessage(content=system_prompt), *messages]
        else:
            prompt_messages = messages
        response = chat_model.invoke(prompt_messages)
        return {"messages": [response]}

    workflow = StateGraph(TutorAgentState)
    workflow.add_node("tutor", tutor_node)
    workflow.add_edge(START, "tutor")
    workflow.add_edge("tutor", END)
    return workflow.compile()
