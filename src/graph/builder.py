from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from .main_nodes import (
    coordinator,
    planner,
    execute_tools_node,
    answer,
)
from .edges import (
    coordinator_route,
    planner_condition,
)
from .state import NL2SQLState


def _build_execution_driven_nl2sql_graph():

    builder = StateGraph(NL2SQLState)

    builder.add_node("coordinator", coordinator)
    builder.add_node("planner", planner)
    builder.add_node("tools", execute_tools_node)
    builder.add_node("answer", answer)

    builder.add_edge(START, "coordinator")
    builder.add_conditional_edges(
        "coordinator",
        coordinator_route,
        {
            "planner": "planner",
            "__end__": END,
        },
    )
    builder.add_conditional_edges(
        "planner",
        planner_condition,
        {
            "tools": "tools",
            "answer": "answer",
        },
    )
    builder.add_edge("tools", "planner")
    builder.add_edge("answer", END)

    return builder

def build_nl2sql_graph_with_memory():
    """构建带内存的 NL2SQL 工作流图。"""
    memory = MemorySaver()
    builder = _build_execution_driven_nl2sql_graph()
    return builder.compile(checkpointer=memory)


def build_nl2sql_graph():
    """构建不带内存的 NL2SQL 工作流图。"""
    builder = _build_execution_driven_nl2sql_graph()
    return builder.compile()

