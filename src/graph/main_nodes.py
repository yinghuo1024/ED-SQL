import logging
from typing import Dict, Any

from langgraph.config import get_stream_writer
from langchain_core.messages import AIMessage, ToolMessage, SystemMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from src.core.llms import get_llm_by_type
from src.prompts.template import apply_system_prompt_template
from src.utils.data_formatter import format_data_preview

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
    ainvoke_llm_with_usage,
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

def _build_sql_summary(state: Dict[str, Any]) -> str:
    """
    构建 planner prompt 中展示的 SQL/验证/执行信息。
    """
    generated_sql = state.get("generated_sql") or []
    sql_validation_result = state.get("sql_validation_result") or []
    sql_execution_result = state.get("sql_execution_result") or []

    parts = []

    if generated_sql:
        parts.append("【SQL】:")
        parts.append(str(generated_sql[-1]))
    else:
        parts.append("（尚未生成 SQL，需先调用 sql_generator_tool）")
        return "\n".join(parts)

    # 有执行结果时不再展示验证结果，避免冗余
    if not sql_execution_result and sql_validation_result:
        vr = sql_validation_result[-1]
        parts.append("\n【验证】：")
        if vr.is_sql_valid:
            parts.append("验证通过")
        else:
            parts.append("验证不通过")
            parts.append("issues=" + "; ".join([str(x) for x in vr.issues]))
            parts.append("suggested_fix=" + str(vr.suggested_fix))

    if sql_execution_result:
        er = sql_execution_result[-1]
        parts.append("\n【执行结果】：")
        if er.success:
            parts.append("执行成功")
            parts.append("rows=" + str(len(er.data) if er.data is not None else 0))
            if er.data:
                parts.append("preview=" + str(format_data_preview(er.data, max_rows=3)))
        else:
            parts.append("执行失败")
            parts.append("error=" + str(er.error))

    return "\n".join(parts)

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
    initial_query = state.get("query", "")
    enable_clarification = state.get("enable_clarification", False)

    state_updates: Dict[str, Any] = {}
    # 使用副本，避免直接变异 state 中的 list/dict
    tool_call_history = list(state.get("tool_call_history", []) or [])
    tool_call_count = dict(state.get("tool_call_count", {}) or {})
    messages = list(state.get("messages", []) or [])

    # 1. 澄清用户问题（始终设置 clarified_query，供 planner/answer 使用）
    state_updates["clarified_query"] = initial_query
    if enable_clarification:
        # 目前不做额外交互式澄清：保留扩展点（如需要可加 clarification 子图）
        pass
 
    # 2. 构建初始 schema（仅在初始构建时使用 domain_knowledge 参与检索）
    sub_state = dict(state)
    existing_queries = sub_state.get("retrieve_query", []) or []
    sub_state["retrieve_query"] = existing_queries + [initial_query]
    sub_state["use_domain_knowledge_in_retrieval"] = True

    result = await schema_linker_graph.ainvoke(sub_state, config)
    
    schema_candidates = result.get("schema_candidates", [])
    M_schema_str = result.get("M_schema_str", "")
    schema_update_message = result.get("schema_update_message", "")
    # 与当前 state 合并 usage，避免覆盖 planner 等已累计的用量
    updated_usage = update_usage_in_state(state, result.get("usage", {}))
    
    state_updates["schema_candidates"] = schema_candidates
    state_updates["M_schema_str"] = M_schema_str
    state_updates["usage"] = updated_usage
    
    logger.info(f"调用 schema_linker_tool 构建初始模式信息")
    _write_stream_content("<think>")
    _write_stream_content(f"调用 schema_linker_tool 构建初始模式信息, 检索到 {len(schema_candidates)} 个候选模式\n")
    
    tool_call_history.append({
        "tool_name": "schema_linker_tool",
        "tool_args": {
            "query": initial_query,
        },
        "result": schema_candidates,
    })
    tool_call_count["schema_linker_tool"] = tool_call_count.get("schema_linker_tool", 0) + 1
    state = {**state, **state_updates}
    
    # 3. 生成初始 sql, 并得到验证结果、执行结果
    sub_state = dict(state)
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
    sql_summary = _build_sql_summary(state_updates)
    state_updates["sql_summary"] = sql_summary
    state_updates["usage"] = updated_usage
    
    logger.info(f"调用 sql_generator_tool 生成初始SQL")
    _write_stream_content(f"调用 sql_generator_tool, 生成初始SQL\n")
    tool_call_history.append({
        "tool_name": "sql_generator_tool",
        "tool_args": {
            "instruction": "",
        },
        "result": generated_sql,
    })
    tool_call_count["sql_generator_tool"] = tool_call_count.get("sql_generator_tool", 0) + 1

    return {
        "messages": messages,
        "tool_call_history": tool_call_history,
        "tool_call_count": tool_call_count,
        **state_updates,
    }

async def planner(
    state: NL2SQLState, 
    config: RunnableConfig
) -> Dict[str, Any]:
    """
        Planner 节点：分析，决定调用哪个工具。
        
        决策逻辑（由 LLM 判断）：

        3. SQL 执行成功有数据 -> LLM 验证结果是否满足用户需求
        4. SQL 执行失败或空结果 -> 根据分析调用相应工具
        
        Returns:
            包含 messages 的状态更新，messages 中包含 AIMessage（可能带工具调用）
    """
    query = state.get("query", "")
    sql_execution_result = state.get("sql_execution_result", [])
    messages = state.get("messages", [])
    schema_candidates = state.get("schema_candidates", [])
    
    logger.debug(f"planner query=%r schema=%d exec=%d msgs=%d",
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
        tool_call_history = state.get("tool_call_history", [])
        response, usage = await ainvoke_llm_with_usage(llm_with_tools, planner_messages)
        logger.info(f"planner response=%r", response)
        # 仅首次 planner 累加 token；后续 planner 不再累加（coordinator 后已有 2 条 history，故 >= 2 即视为“非首次”）
        if len(tool_call_history) >= 2:
            updated_usage = get_usage_from_state(state)
        else:
            updated_usage = update_usage_in_state(state, usage)
        
        return {
            "messages": [response],
            "usage": updated_usage,
        }
        
    except Exception as e:
        logger.exception("planner error: %s", e)
        error_msg = AIMessage(content=f"Planner 执行出错: {str(e)}")
        usage_fallback = get_usage_from_state(state)
        return {
            "messages": [error_msg],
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
    
    tool_messages = []
    state_updates: Dict[str, Any] = {}

    # 获取现有的工具调用统计与历史（使用副本，与 state 定义对齐）
    tool_call_count = dict(state.get("tool_call_count", {}) or {})
    tool_call_history = list(state.get("tool_call_history", []) or [])

    for tool_call in last_msg.tool_calls:
        tool_name = tool_call["name"]
        tool_args = tool_call.get("args", {})
        tool_call_id = tool_call["id"]

        # 更新工具调用统计
        tool_call_count[tool_name] = tool_call_count.get(tool_name, 0) + 1

        # 同轮中后续工具需要看到前面工具的 state_updates
        current_state = {**state, **state_updates}

        try:
            if tool_name == "schema_linker_tool":
                sub_state = dict(current_state)
                if "query" in tool_args:
                    existing_queries = sub_state.get("retrieve_query", []) or []
                    sub_state["retrieve_query"] = existing_queries + [tool_args["query"]]
                sub_state["use_domain_knowledge_in_retrieval"] = False  # planner 调用时不使用 domain_knowledge

                result = await schema_linker_graph.ainvoke(sub_state, config)
                
                schema_candidates = result.get("schema_candidates", [])
                M_schema_str = result.get("M_schema_str", "")
                schema_update_message = result.get("schema_update_message", "")
                # 与当前 state 合并 usage，避免覆盖 planner 等已累计的用量
                updated_usage = update_usage_in_state(state, result.get("usage", {}))
                
                state_updates["schema_candidates"] = schema_candidates
                state_updates["M_schema_str"] = M_schema_str
                state_updates["usage"] = updated_usage

                tool_call_history.append({
                    "tool_name": "schema_linker_tool",
                    "tool_args": tool_args,
                    "result": schema_candidates,
                })
                _write_stream_content(f"\n调用 schema_linker_tool完成, 结果：{schema_update_message}")
                tool_messages.append(ToolMessage(
                    content=schema_update_message,
                    tool_call_id=tool_call_id,
                ))

            elif tool_name == "sql_generator_tool":
                sub_state = dict(current_state)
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
                # 更新 sql_summary，供下一轮 planner 使用
                merged_for_summary = {**state, **state_updates}
                state_updates["sql_summary"] = _build_sql_summary(merged_for_summary)
                tool_call_history.append({
                    "tool_name": "sql_generator_tool",
                    "tool_args": tool_args,
                    "result": generated_sql,
                })
                # 构建工具响应消息
                if sql_execution_result:
                    last_exec = sql_execution_result[-1]
                    if last_exec.success:
                        data_count = len(last_exec.data) if last_exec.data else 0
                        response_content = f"SQL 执行成功，返回 {data_count} 条记录。"
                        if last_exec.data:
                            preview = str(format_data_preview(last_exec.data, max_rows=3))
                            response_content += f"\n数据预览: {preview}"
                    else:
                        response_content = f"SQL 执行失败: {last_exec.error}"
                else:
                    response_content = f"SQL 生成完成: {generated_sql[-1] if generated_sql else '无'}"
                
                _write_stream_content(f"\n调用 sql_generator_tool 完成, 结果: {response_content}")
                tool_messages.append(ToolMessage(
                    content=response_content,
                    tool_call_id=tool_call_id,
                ))
                
            elif tool_name == "explore_column_values":
                # 直接执行列值探索工具
                result = explore_column_values.invoke(tool_args, config)
                tool_call_history.append({
                    "tool_name": "explore_column_values",
                    "tool_args": tool_args,
                    "result": result,
                })
                _write_stream_content(f"\n调用 explore_column_values 完成, 结果: {result}")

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
    
    total_calls = sum(tool_call_count.values())

    # 合并状态更新，包含工具调用统计与历史
    return {
        "messages": tool_messages,
        "tool_call_count": tool_call_count,
        "tool_call_history": tool_call_history,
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
        # 失败时直接把错误作为回答（避免图无输出）
        err = getattr(last_result, "error", None) or "SQL 执行失败"
        return {"messages": [AIMessage(content=f"查询执行失败：{err}")], "success": False}

    _write_stream_content("</think>")

    query = state.get("clarified_query") or state.get("query", "")
    generated_sql = state.get("generated_sql") or []
    sql = generated_sql[-1] if generated_sql else ""
    data = last_result.data or []

    # 控制输出体积，避免上下文爆炸
    max_rows = 30
    preview = data[:max_rows]
    truncated_note = ""
    if len(data) > max_rows:
        truncated_note = f"\n（结果共 {len(data)} 行，仅展示前 {max_rows} 行用于回答）"

    system_prompt = (
        "你是一个数据分析助理。你将收到用户问题、SQL、以及 SQL 执行结果（JSON 行列表）。\n"
        "请基于这些事实用中文给出简洁、直接的回答：\n"
        "- 不要编造不存在的字段或结论\n"
        "- 需要时可用要点列出\n"
        "- 如果结果为空，说明未查询到数据并给出可能原因（筛选过严等）\n"
        "- 不要输出 SQL 以外的技术细节，除非用户明确要求\n"
    )

    user_content = (
        f"用户问题：{query}\n\n"
        f"SQL：\n{sql}\n\n"
        f"执行结果（JSON 行列表）：\n{preview}{truncated_note}"
    )

    llm = get_llm_by_type("reasoning")
    response, usage = await ainvoke_llm_with_usage(
        llm,
        [SystemMessage(content=system_prompt), HumanMessage(content=user_content)],
    )
    logger.info(f"answer response={response}")
    updated_usage = update_usage_in_state(state, usage)

    return {
        "messages": [response], 
        "success": True, 
        "usage": updated_usage
    }