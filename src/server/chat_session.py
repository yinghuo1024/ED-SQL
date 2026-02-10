"""
聊天会话 CRUD 接口
"""
from uuid import uuid4
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Path

from src.models.dto.request import ChatSessionCreate, ChatSessionUpdate
from src.models.dto.response import GeneralResponse
from src.service.chat_session_service import ChatSessionService

router = APIRouter(prefix="/api/chat/session", tags=["chat - session"])


@router.post("", response_model=GeneralResponse)
async def create_session(request: ChatSessionCreate):
    """
    创建聊天会话（会话与用户绑定，须传 user_id）。
    - **id**: 可选，不传则服务端自动生成 UUID
    - **title**: 会话标题，默认「新对话」
    - **status**: 状态，默认 active
    - **is_pinned**: 是否置顶，默认 0
    - **user_id**: 用户 ID（必填，用于多租户绑定）
    """
    try:
        if request.user_id is None:
            raise HTTPException(status_code=400, detail="创建会话必须提供 user_id（用户ID）")
        data = request.model_dump()
        if not data.get("id"):
            data["id"] = str(uuid4())
        session_create = ChatSessionCreate(**data)
        session = ChatSessionService.create(session_create)
        return GeneralResponse(
            success=True,
            data=session,
            message="会话创建成功",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")


@router.get("", response_model=GeneralResponse)
async def list_sessions(
    limit: int = Query(100, description="每页数量", ge=1, le=500),
    offset: int = Query(0, description="偏移量", ge=0),
    user_id: Optional[int] = Query(None, description="按用户ID筛选", gt=0),
):
    """
    获取会话列表（按更新时间倒序）。
    - **limit**: 每页数量，默认 100
    - **offset**: 偏移量，默认 0
    - **user_id**: 可选，按用户筛选
    """
    try:
        sessions = ChatSessionService.get_all(limit=limit, offset=offset, user_id=user_id)
        total = ChatSessionService.count(user_id=user_id)
        return GeneralResponse(
            success=True,
            data={"items": sessions, "total": total},
            message="会话列表获取成功",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取会话列表失败: {str(e)}")


@router.get("/pinned", response_model=GeneralResponse)
async def list_pinned_sessions(
    user_id: Optional[int] = Query(None, description="按用户ID筛选", gt=0),
):
    """获取置顶会话列表。"""
    try:
        sessions = ChatSessionService.get_pinned(user_id=user_id)
        return GeneralResponse(
            success=True,
            data=sessions,
            message="置顶会话列表获取成功",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取置顶会话失败: {str(e)}")


@router.get("/{session_id}", response_model=GeneralResponse)
async def get_session(
    session_id: str = Path(..., description="会话ID"),
    user_id: Optional[int] = Query(None, description="当前用户ID，传入则校验会话归属", gt=0),
):
    """根据 ID 获取会话详情。传入 user_id 时仅返回该用户所属的会话。"""
    session = ChatSessionService.get_by_id(session_id, user_id=user_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
    return GeneralResponse(
        success=True,
        data=session,
        message="会话获取成功",
    )


@router.put("/{session_id}", response_model=GeneralResponse)
async def update_session(
    session_id: str = Path(..., description="会话ID"),
    request: ChatSessionUpdate = ...,
    user_id: Optional[int] = Query(None, description="当前用户ID，传入则校验会话归属", gt=0),
):
    """
    更新会话（只更新传入的字段）。传入 user_id 时仅允许更新该用户所属的会话。
    - **title**: 标题（可选）
    - **status**: 状态（可选）
    - **is_pinned**: 是否置顶（可选）
    """
    try:
        session = ChatSessionService.update(session_id, request, user_id=user_id)
        if not session:
            raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
        return GeneralResponse(
            success=True,
            data=session,
            message="会话更新成功",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新会话失败: {str(e)}")


@router.delete("/{session_id}", response_model=GeneralResponse)
async def delete_session(
    session_id: str = Path(..., description="会话ID"),
    user_id: Optional[int] = Query(None, description="当前用户ID，传入则校验会话归属", gt=0),
):
    """删除会话。传入 user_id 时仅允许删除该用户所属的会话。"""
    success = ChatSessionService.delete(session_id, user_id=user_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
    return GeneralResponse(
        success=True,
        message=f"会话 {session_id} 已删除",
    )


@router.post("/{session_id}/archive", response_model=GeneralResponse)
async def archive_session(
    session_id: str = Path(..., description="会话ID"),
    user_id: Optional[int] = Query(None, description="当前用户ID，传入则校验会话归属", gt=0),
):
    """将会话归档。传入 user_id 时仅允许归档该用户所属的会话。"""
    session = ChatSessionService.archive(session_id, user_id=user_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
    return GeneralResponse(
        success=True,
        data=session,
        message="会话已归档",
    )
