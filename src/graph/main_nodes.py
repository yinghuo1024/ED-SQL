import logging
import re
from typing import Dict, Any, List

from langgraph.config import get_stream_writer
from langchain_core.messages import AIMessage, ToolMessage, SystemMessage, HumanMessage
from langchain_core.runnables import RunnableConfig

from src.core.llms import get_llm_by_type
from src.prompts.template import apply_system_prompt_template, get_prompt_lang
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
    usage_for_query_and_schema,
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


def _extract_identifiers_from_error(error: str) -> List[str]:
    """
    从执行错误信息中提取可能缺失的表名/列名，供 planner 作为 schema_linker_tool 的 query 建议。
    支持 SQLite / MySQL 等常见报错格式。
    """
    if not error or not isinstance(error, str):
        return []
    out = []
    # SQLite: "no such column: xxx", "no such table: xxx"
    for pattern in [
        r"no such column:\s*[`\"]?(\w+)[`\"]?",
        r"no such table:\s*[`\"]?(\w+)[`\"]?",
        r"(?:unknown column|column)\s+[`\"]?(\w+)[`\"]?\s+(?:does not exist|not found)",
        r"table\s+[`\"]?(\w+)[`\"]?\s+(?:does not exist|not found|unknown)",
        r"Unknown column\s+[`\"]?(\w+)[`\"]?\s+in",
    ]:
        for m in re.finditer(pattern, error, re.IGNORECASE):
            name = (m.group(1) or "").strip()
            if name and name not in out:
                out.append(name)
    return out


def _build_retrieval_hints(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    根据当前执行结果与用户问题，生成「何时检索」与「建议检索 query」的提示，
    注入到 planner 的 prompt，帮助节点明确何时进行探索性模式链接以及应传入哪些 query。
    返回 retrieval_trigger_hint (str)、suggested_retrieval_queries (list)。
    """
    retrieval_trigger_hint = ""
    suggested_retrieval_queries: List[str] = []
    lang = get_prompt_lang()
    query = (state.get("query") or "").strip()
    sql_execution_result = state.get("sql_execution_result") or []

    # 1. 执行失败且 error 提示表/列不存在 → 明确触发探索，并从 error 提取建议 query
    if sql_execution_result:
        er = sql_execution_result[-1]
        if not getattr(er, "success", True) and getattr(er, "error", None):
            err_text = str(er.error).lower()
            if any(k in err_text for k in ("no such table", "no such column", "unknown column", "table does not exist", "column does not exist", "表", "列")):
                if lang == "en":
                    retrieval_trigger_hint = (
                        "Execution failed and the error indicates a missing table or column. "
                        "You must perform exploratory schema linking: call schema_linker_tool at least 2–3 times with different queries (see Exploration protocol)."
                    )
                else:
                    retrieval_trigger_hint = (
                        "当前执行失败，且 error 提示缺少表或列。"
                        "你必须进行探索性模式链接：至少 2～3 次调用 schema_linker_tool，且每次 query 不同角度（见 3.1 节）。"
                    )
                from_error = _extract_identifiers_from_error(str(er.error))
                suggested_retrieval_queries = list(from_error)
                if query and query not in suggested_retrieval_queries:
                    suggested_retrieval_queries.append(query)
                # 若从 error 未提取到，至少保留用户问题
                if not suggested_retrieval_queries and query:
                    suggested_retrieval_queries = [query]

    # 不在「执行成功且有数据」时注入探索提示，避免模型对已符合意图的结果仍多次探索、引入噪声降低 SQL 效果。
    # 仅在「执行失败且 error 明确表/列不存在」时给出 retrieval_trigger_hint 与 suggested_retrieval_queries。

    return {
        "retrieval_trigger_hint": retrieval_trigger_hint,
        "suggested_retrieval_queries": suggested_retrieval_queries,
    }


def _build_intent_result_context(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    构建「用户意图 vs 当前结果」的上下文摘要，帮助模型判断是否符合用户意图，
    并在不符合时明确差距、检索方向与优化方向。
    返回 intent_result_context (str)、current_result_columns (list，用于模板可选展示)。
    """
    lang = get_prompt_lang()
    query = (state.get("query") or "").strip()
    schema_candidates = state.get("schema_candidates") or []
    sql_execution_result = state.get("sql_execution_result") or []
    generated_sql = state.get("generated_sql") or []

    parts = []
    col_names: List[str] = []
    if lang == "en":
        parts.append("**User intent**: " + (query or "(no query)"))
    else:
        parts.append("**用户意图**：" + (query or "（无）"))

    # 当前结果摘要
    if not generated_sql:
        if lang == "en":
            parts.append("**Current result**: No SQL generated yet.")
        else:
            parts.append("**当前结果**：尚未生成 SQL。")
    elif not sql_execution_result:
        if lang == "en":
            parts.append("**Current result**: SQL generated but not executed yet (see SQL/validation in section 2.3).")
        else:
            parts.append("**当前结果**：已生成 SQL 但尚未执行（详见 2.3 的 SQL/验证）。")
    else:
        er = sql_execution_result[-1]
        if getattr(er, "success", False):
            data = getattr(er, "data", None) or []
            row_count = len(data)
            col_names = list(data[0].keys()) if data and isinstance(data[0], dict) else []
            col_summary = ", ".join(col_names[:12]) if col_names else "(no columns)"
            if len(col_names) > 12:
                col_summary += ", ..."
            if lang == "en":
                parts.append("**Current result**: Execution succeeded. Returned columns: " + col_summary + "; rows=" + str(row_count))
            else:
                parts.append("**当前结果**：执行成功。返回列：" + col_summary + "；行数=" + str(row_count))
            # 执行成功时强调：执行正确 ≠ 结果符合意图，给出逐项核对清单便于发现“结果与意图不符”
            if lang == "en":
                parts.append("**Check (execution OK ≠ result matches intent)**: ① Do returned columns cover what the user asked? ② If user wanted a list/names, is there a name column? ③ Aggregation: should it be summary but got detail (or vice versa)? ④ Filter (time/region) correct? ⑤ If user asked 'top N' or 'highest', is there ORDER BY + LIMIT? If any fails → call sql_generator_tool(instruction=concrete fix).")
            else:
                parts.append("**核对（执行成功 ≠ 结果符合意图）**：① 返回列是否覆盖用户问的维度？② 用户要名单/名称时是否有名称列？③ 应为聚合结果却返回明细（或反之）？④ 筛选条件（时间/地区等）是否一致？⑤ 问「前N」「最高」时是否有 ORDER BY 与 LIMIT？任一项不满足 → 调用 sql_generator_tool(instruction=具体修正说明)。")
        else:
            err_snippet = (getattr(er, "error", None) or "")
            if len(str(err_snippet)) > 200:
                err_snippet = str(err_snippet)[:200] + "..."
            if lang == "en":
                parts.append("**Current result**: Execution failed. error=" + str(err_snippet))
            else:
                parts.append("**当前结果**：执行失败。error=" + str(err_snippet))

    # 当前已检索模式涉及的列（便于判断「已有 vs 缺失」）
    current_cols = []
    for c in schema_candidates:
        if isinstance(c, dict):
            t, col = c.get("table_name"), c.get("column_name")
            if t and col:
                current_cols.append(f"{t}.{col}")
    if current_cols:
        col_list_str = ", ".join(current_cols[:20]) if len(current_cols) <= 20 else ", ".join(current_cols[:20]) + ", ..."
        if lang == "en":
            parts.append("**Currently retrieved schema columns** (partial): " + col_list_str)
        else:
            parts.append("**当前已检索模式列**（部分）：" + col_list_str)

    if lang == "en":
        parts.append("**Your task**: (1) First judge whether the current result **already** satisfies user intent. If it does, do **not** call schema_linker_tool again (extra exploration adds noise and hurts SQL quality). (2) Only if the result clearly does not match (e.g. execution failed with table/column missing, or result clearly missing columns like list vs type), then state Gap, Retrieval direction, Optimization direction and call the appropriate tool(s).")
    else:
        parts.append("**请你**：(1) 先判断当前结果**是否已**满足用户意图。若已满足，**切勿再调用 schema_linker_tool**（多余探索会引入噪声、降低 SQL 生成效果）。 (2) 仅当结果**明确**不符合（如执行报错缺表/列，或结果明显缺字段如名单 vs 类型）时，再写出差距、检索方向、优化方向并调用相应工具。")

    return {
        "intent_result_context": "\n".join(parts),
        "current_result_columns": col_names,
    }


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
    
    # 注入「意图 vs 当前结果」上下文，以及「何时检索 / 建议 query」提示
    intent_ctx = _build_intent_result_context(state)
    hints = _build_retrieval_hints(state)
    state_for_prompt = {**state, **intent_ctx, **hints}
    # 获取系统提示词
    system_prompt = apply_system_prompt_template("planner", state_for_prompt)
    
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
        # 优先复用 planner 的结论，避免仅返回底层 SQL 错误
        messages = state.get("messages", []) or []
        planner_content = None
        if messages:
            last_msg = messages[-1]
            if isinstance(last_msg, AIMessage) and isinstance(last_msg.content, str):
                text = last_msg.content.strip()
                if text:
                    planner_content = text

        if planner_content:
            return {"messages": [AIMessage(content=planner_content)], "success": False}

        # 回退：若没有可用的 planner 结论，则直接把错误作为回答（避免图无输出）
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
    # updated_usage = update_usage_in_state(state, usage)
    updated_usage = usage_for_query_and_schema(query, state.get("M_schema_str", ""))

    return {
        "messages": [response], 
        "success": True, 
        "usage": updated_usage
    }