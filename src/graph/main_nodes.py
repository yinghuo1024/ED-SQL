import logging
from typing import Dict, Any

from langgraph.config import get_stream_writer
from langchain_core.messages import AIMessage, ToolMessage, SystemMessage
from langchain_core.runnables import RunnableConfig

from src.core.llms import get_llm_by_type
from src.prompts.template import apply_system_prompt_template

from .state import NL2SQLState
from .sub_nodes import (
    schema_linker_graph,
    sql_generator_graph,
)
from ..tools import (
    explore_column_values,
    schema_linker_tool,
    sql_generator_tool,
)
from ..utils import (
    extract_usage_from_response,
    get_usage_from_state,
    update_usage_in_state,
)

logger = logging.getLogger(__name__)

# Planner 可用的工具列表
PLANNER_TOOLS = [
    schema_linker_tool,
    sql_generator_tool,
    explore_column_values,
]

def _get_stream_writer_safe():
    """
    安全地获取流写入器，如果获取失败返回 None。
    
    Returns:
        流写入器对象或 None
    """
    try:
        return get_stream_writer()
    except Exception as e:
        logger.warning("stream writer failed: %s", e)
        return None

def _write_stream_content(content: str, role: str = "assistant"):
    """
    写入流内容的辅助函数。
    
    Args:
        content: 要写入的内容
        role: 角色，默认为 "assistant"
    """
    writer = _get_stream_writer_safe()
    if writer:
        try:
            writer({
                "type": "custom",
                "role": role,
                "content": content,
            })
        except Exception as e:
            logger.warning("write stream failed: %s", e)

async def coordinator(
    state: NL2SQLState,
    config: RunnableConfig
) -> Dict[str, Any]:
    """
    Coordinator 节点：澄清用户问题，并生成初始 schema 和 sql
    """
    enable_clarification = state.get("enable_clarification", False)
    
    # 1. 澄清用户问题
    if enable_clarification:
        pass

    # 2. 构建初始 schema
    

    # 3. 生成初始 sql, 并得到验证结果、执行结果

    return {"messages": []}

async def planner(
    state: NL2SQLState, 
    config: RunnableConfig
) -> Dict[str, Any]:
    """
        Planner 节点：分析当前状态，决定调用哪个工具。
        
        使用 LLM + bind_tools 进行单步决策。
        不使用 create_agent，因为 agent 会在内部执行工具调用，而我们的工具是占位符，需要由 execute_tools_node 执行真正的子图。
        
        决策逻辑（由 LLM 判断）：
        1. 尚未模式链接 -> 调用 schema_linker_tool
        2. 已有模式，尚未生成 SQL -> 调用 sql_generator_tool
        3. SQL 执行成功有数据 -> LLM 验证结果是否满足用户需求
        4. SQL 执行失败或空结果 -> 根据分析调用相应工具
        
        Returns:
            包含 messages 的状态更新，messages 中包含 AIMessage（可能带工具调用）
    """
    query = state.get("query", "")
    sql_execution_result = state.get("sql_execution_result", [])
    messages = state.get("messages", [])
    schema_candidates = state.get("schema_candidates", [])
    
    logger.info(f"planner query=%r schema=%d exec=%d msgs=%d",
                query, len(schema_candidates), len(sql_execution_result or []), len(messages))
    
    # 获取系统提示词
    system_prompt = apply_system_prompt_template("planner", state)
    
    # 获取 LLM 并绑定工具
    llm = get_llm_by_type("reasoning")
    llm_with_tools = llm.bind_tools(PLANNER_TOOLS)
    
    # 构建消息列表：一条 SystemMessage + 完整的 state["messages"]
    planner_messages = [SystemMessage(content=system_prompt)] + list(messages)
    
    try:
        # 调用 LLM（单次调用，不使用 agent 的内部循环）
        response: AIMessage = await llm_with_tools.ainvoke(planner_messages)
        usage = extract_usage_from_response(response)
        updated_usage = update_usage_in_state(state, usage)
        
        # 检查是否有工具调用
        if response.tool_calls:
            tool_names = [tc["name"] for tc in response.tool_calls]
            logger.info(f"planner tools=%s", tool_names)
            return {
                "messages": [response],
                "usage": updated_usage,
            }
        
        # LLM 没有调用工具，表示任务完成或无法继续
        is_success = False
        if sql_execution_result:
            last_result = sql_execution_result[-1]
            is_success = last_result.success and last_result.data and len(last_result.data) > 0
        
        logger.info(f"planner done success=%s", is_success)
        return {
            "messages": [response],
            "success": is_success,
            "usage": updated_usage,
        }
        
    except Exception as e:
        logger.exception("planner error: %s", e)
        error_msg = AIMessage(content=f"Planner 执行出错: {str(e)}")
        usage_fallback = get_usage_from_state(state)
        return {
            "messages": [error_msg],
            "success": False,
            "error": str(e),
            "usage": usage_fallback,
        }


async def execute_tools_node(
    state: NL2SQLState,
    config: RunnableConfig
) -> Dict[str, Any]:
    """
    工具执行节点：根据工具名调用对应的子图或直接执行工具。
    
    工具映射：
    - schema_linker_tool: 调用 schema_linker_graph 子图
    - sql_generator_tool: 调用 sql_generator_graph 子图
    - explore_column_values: 直接执行列值探索
    
    同时维护工具调用统计信息。
    
    Returns:
        状态更新，包含工具执行结果和调用统计
    """
    messages = state.get("messages", [])
    if not messages:
        logger.warning("execute_tools: no messages")
        return {"messages": []}
    
    last_msg = messages[-1]
    if not hasattr(last_msg, "tool_calls") or not last_msg.tool_calls:
        logger.warning("execute_tools: no tool_calls")
        return {"messages": []}
    
    logger.info("execute_tools n=%d", len(last_msg.tool_calls))
    
    tool_messages = []
    state_updates: Dict[str, Any] = {}
    
    # 获取现有的工具调用统计
    tool_call_stats = dict(state.get("tool_call_stats", {}) or {})
    
    for tool_call in last_msg.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call.get("args", {})
        tool_call_id = tool_call["id"]
        
        # 更新工具调用统计
        tool_call_stats[tool_name] = tool_call_stats.get(tool_name, 0) + 1
        total_calls = sum(tool_call_stats.values())
        logger.info("tool %s total=%s", tool_name, tool_call_stats)
        
        try:
            if tool_name == "schema_linker_tool":
                sub_state = dict(state)
                if "query" in tool_args:
                    existing_queries = sub_state.get("retrieve_query", []) or []
                    sub_state["retrieve_query"] = existing_queries + [tool_args["query"]]
                
                result = await schema_linker_graph.ainvoke(sub_state, config)
                
                schema_candidates = result.get("schema_candidates", [])
                M_schema_str = result.get("M_schema_str", "")
                schema_update_message = result.get("schema_update_message", "")
                # 与当前 state 合并 usage，避免覆盖 planner 等已累计的用量
                updated_usage = update_usage_in_state(state, result.get("usage", {}))
                
                logger.info("schema_linker done candidates=%d M_len=%d", len(schema_candidates), len(M_schema_str or ""))
                
                state_updates["schema_candidates"] = schema_candidates
                state_updates["M_schema_str"] = M_schema_str
                state_updates["usage"] = updated_usage
                
                _write_stream_content(f"调用 schema_linker_tool完成, 结果：{schema_update_message}")
                tool_messages.append(ToolMessage(
                    content=schema_update_message,
                    tool_call_id=tool_call_id,
                ))
                
            elif tool_name == "sql_generator_tool":
                sub_state = dict(state)
                if "instruction" in tool_args and tool_args["instruction"]:
                    existing_plan = sub_state.get("revision_plan", []) or []
                    sub_state["revision_plan"] = existing_plan + [tool_args["instruction"]]
                
                result = await sql_generator_graph.ainvoke(sub_state, config)
                
                # 提取子图结果；usage 与当前 state（含已更新的 state_updates）合并，避免覆盖前面步骤的用量
                generated_sql = result.get("generated_sql", [])
                sql_execution_result = result.get("sql_execution_result", [])
                sql_validation_result = result.get("sql_validation_result", [])
                current_state = {**state, **state_updates}
                updated_usage = update_usage_in_state(current_state, result.get("usage", {}))

                state_updates["generated_sql"] = generated_sql
                state_updates["sql_execution_result"] = sql_execution_result
                state_updates["sql_validation_result"] = sql_validation_result
                state_updates["usage"] = updated_usage
                # 构建工具响应消息
                if sql_execution_result:
                    last_exec = sql_execution_result[-1]
                    if last_exec.success:
                        data_count = len(last_exec.data) if last_exec.data else 0
                        response_content = f"SQL 执行成功，返回 {data_count} 条记录。"
                        if last_exec.data:
                            preview = str(last_exec.data[:3])
                            response_content += f"\n数据预览: {preview}"
                    else:
                        response_content = f"SQL 执行失败: {last_exec.error}"
                else:
                    response_content = f"SQL 生成完成: {generated_sql[-1] if generated_sql else '无'}"
                
                _write_stream_content(f"调用 sql_generator_tool 完成, 结果: {response_content}")
                tool_messages.append(ToolMessage(
                    content=response_content,
                    tool_call_id=tool_call_id,
                ))
                
            elif tool_name == "explore_column_values":
                # 直接执行列值探索工具
                result = explore_column_values.invoke(tool_args, config)
                _write_stream_content(f"调用 explore_column_values 完成, 结果: {result}")
    
                tool_messages.append(ToolMessage(
                    content=str(result),
                    tool_call_id=tool_call_id,
                ))
                
            else:
                logger.warning("unknown tool: %s", tool_name)
                tool_messages.append(ToolMessage(
                    content=f"未知工具: {tool_name}",
                    tool_call_id=tool_call_id,
                ))
                
        except Exception as e:
            logger.exception("tool %s failed: %s", tool_name, e)
            tool_messages.append(ToolMessage(
                content=f"工具执行失败: {str(e)}",
                tool_call_id=tool_call_id,
            ))
    
    total_calls = sum(tool_call_stats.values())
    logger.info("tools total=%d", total_calls)
    
    # 合并状态更新，包含工具调用统计
    return {
        "messages": tool_messages,
        "tool_call_stats": tool_call_stats,
        **state_updates,
    }

async def answer(
    state: NL2SQLState,
    config: RunnableConfig
) -> Dict[str, Any]:
    """
    Answer 节点：根据当前 sql 执行结果生成回答。
    """
    sql_execution_result = state.get("sql_execution_result", [])
    if not sql_execution_result:
        logger.warning("answer: no sql_execution_result")
        return {"messages": []}
    
    last_result = sql_execution_result[-1]
    if not last_result.success:
        logger.warning("answer: sql_execution_result failed")
        return {"messages": []}
    
    return {"messages": []}