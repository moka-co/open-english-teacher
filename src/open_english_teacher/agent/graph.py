"""Minimal LangGraph tutor agent scaffold."""

from collections.abc import Callable, Sequence

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AnyMessage, SystemMessage
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from open_english_teacher.config import NativeLanguage, format_native_language_guidance
from open_english_teacher.llm import create_openrouter_chat_model
from open_english_teacher.prompts import load_prompt


def build_tutor_graph(
    *,
    model: BaseChatModel | None = None,
    level: str = "B2 First",
    tools: Sequence[BaseTool] = (),
    native_language_provider: Callable[[], NativeLanguage] | None = None,
) -> CompiledStateGraph:
    """Build and compile the minimal tutor LangGraph."""
    chat_model = model if model is not None else create_openrouter_chat_model()
    if tools:
        try:
            bound_model = chat_model.bind_tools(list(tools))
        except NotImplementedError:
            bound_model = chat_model
    else:
        bound_model = chat_model
    system_prompt = load_prompt("tutor_system", level=level)

    def tutor_node(state: MessagesState) -> dict[str, list[AnyMessage]]:
        messages = state["messages"]
        if not messages or not isinstance(messages[0], SystemMessage):
            prompt = system_prompt
            if native_language_provider is not None:
                guidance = format_native_language_guidance(native_language_provider())
                if guidance:
                    prompt = f"{system_prompt}\n\n{guidance}"
            messages = [SystemMessage(content=prompt), *messages]
        return {"messages": [bound_model.invoke(messages)]}

    workflow = StateGraph(MessagesState)
    workflow.add_node("tutor", tutor_node)
    workflow.add_edge(START, "tutor")
    if tools:
        workflow.add_node("tools", ToolNode(list(tools)))
        workflow.add_conditional_edges("tutor", tools_condition)
        workflow.add_edge("tools", "tutor")
    else:
        workflow.add_edge("tutor", END)
    return workflow.compile()
