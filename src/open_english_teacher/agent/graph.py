"""Minimal LangGraph tutor agent scaffold."""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AnyMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph

from open_english_teacher.llm import create_openrouter_chat_model
from open_english_teacher.prompts import load_prompt


def build_tutor_graph(
    *, model: BaseChatModel | None = None, level: str = "B2 First"
) -> CompiledStateGraph:
    """Build and compile the minimal tutor LangGraph."""
    chat_model = model if model is not None else create_openrouter_chat_model()
    system_prompt = load_prompt("tutor_system", level=level)

    def tutor_node(state: MessagesState) -> dict[str, list[AnyMessage]]:
        messages = state["messages"]
        if not messages or not isinstance(messages[0], SystemMessage):
            messages = [SystemMessage(content=system_prompt), *messages]
        return {"messages": [chat_model.invoke(messages)]}

    workflow = StateGraph(MessagesState)
    workflow.add_node("tutor", tutor_node)
    workflow.add_edge(START, "tutor")
    workflow.add_edge("tutor", END)
    return workflow.compile()
