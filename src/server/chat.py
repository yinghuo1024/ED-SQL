"""
    两个任务：
    1. 子任务nl2sql的对话接口
    2. 对接数据库实现模式信息提取的接口
"""

from uuid import uuid4
from fastapi.responses import StreamingResponse
from fastapi import APIRouter, HTTPException

from src.agents.nl2sql_agent import Nl2SqlAgent
from src.models.dto.request.nl2sql import Nl2SqlRequest
from src.models.dto.response import OpenAIResponse

router = APIRouter(prefix="/api/nl2sql", tags=["nl2sql - chat"])

nl2sql_agent = Nl2SqlAgent()

@router.post("/chat", response_model=OpenAIResponse)
async def nl2sql_chat(request: Nl2SqlRequest):
    query = request.query
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")

    datasource_id = request.datasource_id
    if not datasource_id:
        raise HTTPException(status_code=400, detail="Datasource ID is required")

    thread_id = request.thread_id
    if not thread_id:
        thread_id = str(uuid4())

    return await nl2sql_agent.run(query, thread_id, datasource_id)

@router.post("/chat/stream")
async def nl2sql_stream(request: Nl2SqlRequest):

    query = request.query
    if not query:
        raise HTTPException(status_code=400, detail="Query is required")

    datasource_id = request.datasource_id
    if not datasource_id:
        raise HTTPException(status_code=400, detail="Datasource ID is required")

    thread_id = request.thread_id
    if not thread_id:
        thread_id = str(uuid4())

    return StreamingResponse(
        nl2sql_agent.stream(query, thread_id, datasource_id),
        media_type="text/event-stream"
    )

    
