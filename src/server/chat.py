"""
    两个任务：
    1. 子任务nl2sql的对话接口
    2. 对接数据库实现模式信息提取的接口
"""

from uuid import uuid4
from fastapi.responses import StreamingResponse
from fastapi import APIRouter, HTTPException, Depends

from src.agents.nl2sql_agent import Nl2SqlAgent
from src.models.dto.request.nl2sql import Nl2SqlRequest
from src.models.dto.response import GeneralResponse
from src.service.datasource_service import DataSourceService
from src.service.chat_session_service import ChatSessionService
from src.server.deps import get_current_user_id

router = APIRouter(prefix="/api/nl2sql", tags=["nl2sql - chat"])

nl2sql_agent = Nl2SqlAgent()

@router.post("/chat", response_model=GeneralResponse)
async def nl2sql_chat(
    body: Nl2SqlRequest,
    current_user_id: int = Depends(get_current_user_id),
):
    query = body.query
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")

    datasource_id = body.datasource_id
    thread_id = body.thread_id or str(uuid4())
    if not datasource_id and thread_id:
        session = ChatSessionService.get_by_id(thread_id, user_id=current_user_id)
        if session and session.datasource_id is not None:
            datasource_id = session.datasource_id
    if not datasource_id:
        raise HTTPException(status_code=400, detail="Datasource ID is required（请先选择数据源或打开已绑定数据源的会话）")

    if DataSourceService.get_by_id(datasource_id, user_id=current_user_id) is None:
        raise HTTPException(status_code=404, detail="数据源不存在或无权访问")
    result = await nl2sql_agent.run(
        query, thread_id, datasource_id, body.domain_knowledge,
        user_id=current_user_id, return_state_only=body.return_state_only,
        enable_clarification=body.enable_clarification,
    )
    data = result if isinstance(result, dict) else result.model_dump()
    return GeneralResponse(
        success=True,
        message="NL2SQL 查询成功",
        data=data,
    )

@router.post("/chat/stream", response_model=GeneralResponse)
async def nl2sql_stream(
    body: Nl2SqlRequest,
    current_user_id: int = Depends(get_current_user_id),
):
    query = body.query
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")

    datasource_id = body.datasource_id
    thread_id = body.thread_id or str(uuid4())
    if not datasource_id and thread_id:
        session = ChatSessionService.get_by_id(thread_id, user_id=current_user_id)
        if session and session.datasource_id is not None:
            datasource_id = session.datasource_id
    if not datasource_id:
        raise HTTPException(status_code=400, detail="Datasource ID is required（请先选择数据源或打开已绑定数据源的会话）")

    if DataSourceService.get_by_id(datasource_id, user_id=current_user_id) is None:
        raise HTTPException(status_code=404, detail="数据源不存在或无权访问")
    return StreamingResponse(
        nl2sql_agent.stream(
            query, body.domain_knowledge, thread_id, datasource_id,
            user_id=current_user_id, enable_clarification=body.enable_clarification,
        ),
        media_type="text/event-stream"
    )

    
