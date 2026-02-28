"""
对比实验接口，提供三个 NL2SQL 框架的入口方法：
1. AllSchemaNL2SQL - 使用数据库全部模式信息，不做检索
2. HybridNL2SQL - 混合检索（稠密+稀疏）后生成 SQL
3. ERESLNL2SQL - 当前主流程（Query-centric + Evidence-guided + 执行驱动）

请求/响应与 /api/nl2sql/chat 保持一致，便于前端复用。
"""
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Depends

from src.nl2sql.all_schema_nl2sql import AllSchemaNL2SQL
from src.nl2sql.hybrid_retrieval_nl2sql import HybridRetrievalNL2SQL
from src.models.dto.request.nl2sql import Nl2SqlRequest
from src.models.dto.response import GeneralResponse
from src.service.datasource_service import DataSourceService
from src.server.deps import get_current_user_id

router = APIRouter(prefix="/api/car", tags=["nl2sql - car experiment"])


def _runner_result_to_state_like(
    query: str,
    result: Dict[str, Any],
) -> Dict[str, Any]:
    """将 AllSchemaNL2SQL.run() 的返回转为与 nl2sql/chat 一致的 state 形态。"""
    sql = result.get("sql") or result.get("generated_sql")
    usage = result.get("usage")
    err = result.get("error")
    usage_dict = None
    if usage is not None and hasattr(usage, "model_dump"):
        usage_dict = usage.model_dump()
    elif isinstance(usage, dict):
        usage_dict = usage

    return {
        "query": query,
        "generated_sql": [sql] if sql else [],
        "schema_candidates": result.get("schema_candidates", []),
        "M_schema_str": result.get("M_schema_str", ""),
        "usage": usage_dict or {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        "sql_execution_result": [],
        "sql_validation_result": [],
        "error": err,
        "success": err is None,
    }


@router.post("/all", response_model=GeneralResponse)
async def run_all_schema_nl2sql(
    body: Nl2SqlRequest,
    current_user_id: int = Depends(get_current_user_id),
):
    """
    运行全量模式 NL2SQL：根据 datasource_id 加载全量表列构建 M-Schema，再生成 SQL。
    请求体、响应格式与 /api/nl2sql/chat 一致，用于对比实验（baseline：不使用 schema 检索）。
    """
    query = body.query
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")

    datasource_id = body.datasource_id
    if not datasource_id:
        raise HTTPException(
            status_code=400,
            detail="Datasource ID is required（请先选择数据源）",
        )

    if DataSourceService.get_by_id(datasource_id, user_id=current_user_id) is None:
        raise HTTPException(status_code=404, detail="数据源不存在或无权访问")

    runner = AllSchemaNL2SQL(
        question=query,
        datasource_id=datasource_id,
        knowledge=body.domain_knowledge or "",
    )
    result = await runner.run()
    data = _runner_result_to_state_like(query, result)
    return GeneralResponse(
        success=True,
        message="NL2SQL 查询成功",
        data=data,
    )


@router.post("/hybrid", response_model=GeneralResponse)
async def run_hybrid_nl2sql(
    body: Nl2SqlRequest,
    current_user_id: int = Depends(get_current_user_id),
):
    """
    运行混合检索 NL2SQL：先根据 query 做稠密+稀疏 schema 检索，再生成 SQL。
    请求体、响应格式与 /api/nl2sql/chat 一致，用于对比实验。
    """
    query = body.query
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")

    datasource_id = body.datasource_id
    if not datasource_id:
        raise HTTPException(
            status_code=400,
            detail="Datasource ID is required（请先选择数据源）",
        )

    if DataSourceService.get_by_id(datasource_id, user_id=current_user_id) is None:
        raise HTTPException(status_code=404, detail="数据源不存在或无权访问")

    runner = HybridRetrievalNL2SQL(
        question=query,
        datasource_id=datasource_id,
        knowledge=body.domain_knowledge or "",
    )
    result = await runner.run()
    data = _runner_result_to_state_like(query, result)
    return GeneralResponse(
        success=True,
        message="NL2SQL 查询成功",
        data=data,
    )


async def run_eresl_nl2sql(
    question: str,
    datasource_id: int,
    knowledge: str = "",
) -> Dict[str, Any]:
    """
    运行 ERESL（Query-centric + Evidence-guided + 执行驱动）主流程。
    预留接口，待实现时与主图 invoke 对接。
    """
    raise NotImplementedError("ERESLNL2SQL 对比实验接口待实现")
