"""
聊天会话 CRUD 接口（当前用户 ID 从认证上下文获取，无需显式传入）
"""
from uuid import uuid4
from fastapi import APIRouter, HTTPException, Query, Path, Depends

from src.models.dto.request import ChatSessionCreate, ChatSessionUpdate
from src.models.dto.response import GeneralResponse
from src.service.chat_session_service import ChatSessionService
from src.server.deps import get_current_user_id

router = APIRouter(prefix="/api/chat/session", tags=["chat - session"])


@router.post("", response_model=GeneralResponse)
async def create_session(
    request: ChatSessionCreate,
    current_user_id: int = Depends(get_current_user_id),
):
    """
    创建聊天会话（会话归属当前登录用户，user_id 由服务端从上下文获取）。
    - **id**: 可选，不传则服务端自动生成 UUID
    - **title**: 会话标题，默认「新对话」
    - **status**: 状态，默认 active
    - **is_pinned**: 是否置顶，默认 0
    """
    try:
        data = request.model_dump(exclude={"user_id"})
        if not data.get("id"):
            data["id"] = str(uuid4())
        data["user_id"] = current_user_id
        session_create = ChatSessionCreate(**data)
        session = ChatSessionService.create(session_create)
        return GeneralResponse(
            success=True,
            data=session.model_dump(mode="json"),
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
    current_user_id: int = Depends(get_current_user_id),
):
    """
    获取当前用户的会话列表（按更新时间倒序）。user_id 从登录上下文获取。
    - **limit**: 每页数量，默认 100
    - **offset**: 偏移量，默认 0
    """
    try:
        sessions = ChatSessionService.get_all(limit=limit, offset=offset, user_id=current_user_id)
        total = ChatSessionService.count(user_id=current_user_id)
        # 转为可 JSON 序列化的 dict，避免 ORM/datetime 序列化异常
        items = [s.model_dump(mode="json") for s in sessions]
        return GeneralResponse(
            success=True,
            data={"items": items, "total": total},
            message="会话列表获取成功",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取会话列表失败: {str(e)}")


@router.get("/pinned", response_model=GeneralResponse)
async def list_pinned_sessions(
    current_user_id: int = Depends(get_current_user_id),
):
    """获取当前用户的置顶会话列表。user_id 从登录上下文获取。"""
    try:
        sessions = ChatSessionService.get_pinned(user_id=current_user_id)
        items = [s.model_dump(mode="json") for s in sessions]
        return GeneralResponse(
            success=True,
            data=items,
            message="置顶会话列表获取成功",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取置顶会话失败: {str(e)}")


@router.get("/{session_id}", response_model=GeneralResponse)
async def get_session(
    session_id: str = Path(..., description="会话ID"),
    current_user_id: int = Depends(get_current_user_id),
):
    """根据 ID 获取会话详情，仅返回当前用户所属的会话。user_id 从登录上下文获取。"""
    session = ChatSessionService.get_by_id(session_id, user_id=current_user_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
    return GeneralResponse(
        success=True,
        data=session.model_dump(mode="json"),
        message="会话获取成功",
    )


@router.put("/{session_id}", response_model=GeneralResponse)
async def update_session(
    session_id: str = Path(..., description="会话ID"),
    request: ChatSessionUpdate = ...,
    current_user_id: int = Depends(get_current_user_id),
):
    """
    更新会话（只更新传入的字段），仅允许更新当前用户所属的会话。user_id 从登录上下文获取。
    - **title**: 标题（可选）
    - **status**: 状态（可选）
    - **is_pinned**: 是否置顶（可选）
    """
    try:
        session = ChatSessionService.update(session_id, request, user_id=current_user_id)
        if not session:
            raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
        return GeneralResponse(
            success=True,
            data=session.model_dump(mode="json"),
            message="会话更新成功",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新会话失败: {str(e)}")


@router.delete("/{session_id}", response_model=GeneralResponse)
async def delete_session(
    session_id: str = Path(..., description="会话ID"),
    current_user_id: int = Depends(get_current_user_id),
):
    """删除会话，仅允许删除当前用户所属的会话。user_id 从登录上下文获取。"""
    success = ChatSessionService.delete(session_id, user_id=current_user_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
    return GeneralResponse(
        success=True,
        message=f"会话 {session_id} 已删除",
    )


@router.post("/{session_id}/archive", response_model=GeneralResponse)
async def archive_session(
    session_id: str = Path(..., description="会话ID"),
    current_user_id: int = Depends(get_current_user_id),
):
    """将会话归档，仅允许归档当前用户所属的会话。user_id 从登录上下文获取。"""
    session = ChatSessionService.archive(session_id, user_id=current_user_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
    return GeneralResponse(
        success=True,
        data=session.model_dump(mode="json"),
        message="会话已归档",
    )
