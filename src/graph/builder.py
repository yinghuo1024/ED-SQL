from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import tools_condition

from .main_nodes import (
    coordinator,
    planner,
    execute_tools_node,
)

from .state import NL2SQLState


def _build_execution_driven_nl2sql_graph():
    """
    构建执行驱动 NL2SQL 工作流（工具调用架构）。
    
    架构说明：
    - planner: ReAct Agent，通过工具调用决定下一步操作
    - tools: 执行工具节点，根据工具名调用对应子图或直接执行
    
    可用工具：
    - schema_linker_tool: 触发模式链接子图
    - sql_generator_tool: 触发 SQL 生成/执行子图
    - explore_column_values: 直接执行列值探索
    """
    builder = StateGraph(NL2SQLState)

    builder.add_node("coordinator", coordinator)
    builder.add_node("planner", planner)
    builder.add_node("tools", execute_tools_node)

    builder.add_edge(START, "coordinator")
    builder.add_edge("coordinator", "planner")
    builder.add_conditional_edges(
        "planner",
        tools_condition,
        {
            "tools": "tools",
            "__end__": END,
        },
    )
    builder.add_edge("tools", "planner")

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

