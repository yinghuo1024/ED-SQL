import logging
from typing import Any, Dict, Literal

from langgraph.graph import END, START, StateGraph
from langchain_core.runnables import RunnableConfig

from src.core.configuration import Configuration
from src.schema_linking.token_exploratory import TokenExploratorySchemaLinking
from src.nl2sql.execution_driven_sql import ExecutionDrivenNL2SQL

from .state import NL2SQLState, ValidationResult
from ..utils import update_usage_in_state

logger = logging.getLogger(__name__)

# ================================================
# schema_linker 子图
# ================================================

async def _schema_linker_core(state: NL2SQLState, config: RunnableConfig) -> Dict[str, Any]:
    """
    schema_linker 子图内部逻辑：检索模式并合并到 schema_candidates，仅返回 state 更新。
    """
    configuration = Configuration.from_runnable_config(config)
    datasource_id = configuration.datasource_id
    logger.debug("schema_linker_core ds=%s keys=%d", datasource_id, len(state) if isinstance(state, dict) else 0)
    
    if not datasource_id:
        logger.error("datasource_id required")
        return state

    try:
        linker = TokenExploratorySchemaLinking(datasource_id=datasource_id)
        result_state = await linker.link(state)
        if result_state:
            schema_candidates = result_state.get("schema_candidates", [])
            M_schema_str = result_state.get("M_schema_str", "")
            logger.info("schema_linker done candidates=%d M_len=%d", len(schema_candidates), len(M_schema_str or ""))
        return result_state
    except Exception as e:
        logger.exception("schema_linker failed: %s", e)
        return state

def _build_schema_linker_subgraph():
    """schema_linker 子图：单节点 link，与主图共享 NL2SQLState。"""
    sub = StateGraph(NL2SQLState)
    sub.add_node("link", _schema_linker_core)
    sub.add_edge(START, "link")
    sub.add_edge("link", END)
    return sub.compile()

# ================================================
# sql_generator 子图
# ================================================

async def generate_sql(state: NL2SQLState, config: RunnableConfig) -> Dict[str, Any]:
    """
    generate_sql 节点：根据用户问题和 M_schema_str 生成 SQL。
    
    注意：子图不维护 messages，只更新业务字段。
    主图通过 ToolMessage 向 planner 反馈结果。
    """
    query = state.get("query", "")
    M_schema_str = state.get("M_schema_str", "")
    revision_plan = state.get("revision_plan", [])
    revision_plan_str = "\n".join(revision_plan) if revision_plan else ""
    generated_sql_list = state.get("generated_sql") or []
    previous_sql = generated_sql_list[-1] if generated_sql_list else None

    try:
        new_sql, usage = await ExecutionDrivenNL2SQL.generate_sql(
            query, M_schema_str, revision_plan_str, previous_sql
        )
        updated_usage = update_usage_in_state(state, usage)
        if not new_sql:
            raise ValueError("SQL 生成结果为空")
        
        logger.info("generate_sql ok len=%d", len(new_sql or ""))
        return {
            "generated_sql": generated_sql_list + [new_sql],
            "usage": updated_usage,
        }
    except Exception as e:
        logger.exception("generate_sql: %s", e)
        # 生成失败时，保持 generated_sql 不变
        return {}


def _route_after_generate(state: NL2SQLState) -> Literal["validate", "__end__"]:
    """generate 节点后的路由：如果生成了 SQL 则验证，否则结束"""
    generated_sql_list = state.get("generated_sql") or []
    if generated_sql_list and generated_sql_list[-1]:
        return "validate"
    return "__end__"


async def validate_sql(state: NL2SQLState) -> Dict[str, Any]:
    """
    validate_sql 节点：验证 SQL 语法和安全性。
    
    注意：子图不维护 messages，只更新业务字段。
    """
    generated_sql_list = state.get("generated_sql") or []
    sql = generated_sql_list[-1] if generated_sql_list else None
    validation_list = state.get("sql_validation_result") or []
    
    if not sql:
        logger.warning("validate_sql: no sql")
        return {
            "sql_validation_result": validation_list + [
                ValidationResult(is_sql_valid=False, issues=["没有可验证的 SQL"])
            ],
        }

    try:
        validation_result = await ExecutionDrivenNL2SQL.validate_sql(sql)
        
        if validation_result.is_sql_valid:
            logger.info("validate_sql ok")
        else:
            logger.warning("validate_sql fail: %s", validation_result.issues)
        
        return {
            "sql_validation_result": validation_list + [validation_result],
        }
    except Exception as e:
        logger.exception("validate_sql: %s", e)
        return {
            "sql_validation_result": validation_list + [
                ValidationResult(is_sql_valid=False, issues=[str(e)])
            ],
        }


def _route_after_validate(state: NL2SQLState) -> Literal["execute", "__end__"]:
    """validate 节点后的路由：如果验证通过则执行，否则结束"""
    validation_list = state.get("sql_validation_result") or []
    if validation_list and validation_list[-1].is_sql_valid:
        return "execute"
    return "__end__"


async def execute_sql(state: NL2SQLState, config: RunnableConfig) -> Dict[str, Any]:
    """
    execute_sql 节点：执行 SQL。
    
    注意：子图不维护 messages，只更新业务字段。
    执行结果通过 sql_execution_result 传递给主图。
    """
    from .state import ExecutionResult
    
    configuration = Configuration.from_runnable_config(config)
    datasource_id = configuration.datasource_id
    execution_list = state.get("sql_execution_result") or []
    
    if not datasource_id:
        logger.error("execute_sql: datasource_id required")
        return {
            "sql_execution_result": execution_list + [
                ExecutionResult(success=False, error="缺少 datasource_id")
            ],
        }

    generated_sql_list = state.get("generated_sql") or []
    sql = generated_sql_list[-1] if generated_sql_list else None
    
    if not sql:
        logger.warning("execute_sql: no sql")
        return {
            "sql_execution_result": execution_list + [
                ExecutionResult(success=False, error="没有可执行的 SQL")
            ],
        }

    try:
        execution_result = await ExecutionDrivenNL2SQL.execute_sql(datasource_id, sql)

        if execution_result.success:
            data_count = len(execution_result.data) if execution_result.data else 0
            logger.info("execute_sql ok rows=%d", data_count)
        else:
            logger.warning("execute_sql fail: %s", execution_result.error)
        
        return {
            "sql_execution_result": execution_list + [execution_result],
        }

    except Exception as e:
        logger.exception("execute_sql: %s", e)
        return {
            "sql_execution_result": execution_list + [
                ExecutionResult(success=False, error=str(e))
            ],
        }


def _build_sql_generator_subgraph():
    """
    sql_generator 子图：generate -> validate -> execute
    使用条件边实现动态路由
    """
    sub = StateGraph(NL2SQLState)
    
    # 添加节点
    sub.add_node("generate", generate_sql)
    sub.add_node("validate", validate_sql)
    sub.add_node("execute", execute_sql)
    
    # 配置边
    sub.add_edge(START, "generate")
    sub.add_conditional_edges("generate", _route_after_generate)
    sub.add_conditional_edges("validate", _route_after_validate)
    sub.add_edge("execute", END)
    
    return sub.compile() 

schema_linker_graph = _build_schema_linker_subgraph()
sql_generator_graph = _build_sql_generator_subgraph()