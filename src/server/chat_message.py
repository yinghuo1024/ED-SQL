"""
聊天消息 CRUD 接口（当前用户 ID 从认证上下文获取，按会话归属校验）
"""
from fastapi import APIRouter, HTTPException, Query, Path, Depends

from src.models.dto.request import ChatMessageCreate, ChatMessageUpdate
from src.models.dto.response import GeneralResponse
from src.service.chat_message_service import ChatMessageService
from src.service.chat_session_service import ChatSessionService
from src.server.deps import get_current_user_id

router = APIRouter(prefix="/api/chat/message", tags=["chat - message"])


def _check_session_owner(session_id: str, user_id: int) -> None:
    """校验会话归属：要求会话属于该用户，否则抛 403（历史未绑定用户的会话放行）。"""
    session = ChatSessionService.get_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail=f"会话 {session_id} 不存在")
    if session.user_id is None:
        return  # 历史会话未绑定用户，放行
    if session.user_id != user_id:
        raise HTTPException(status_code=403, detail="无权操作该会话下的资源")


@router.post("", response_model=GeneralResponse)
async def create_message(
    request: ChatMessageCreate,
    current_user_id: int = Depends(get_current_user_id),
):
    """
    创建聊天消息，须为当前用户所属会话。user_id 从登录上下文获取。
    - **session_id**: 会话 ID（必填）
    - **role**: 角色 user / assistant / system（必填）
    - **content**: 消息内容（必填）
    - **message_type**: 类型，默认 text
    - **message_metadata**: 元数据 JSON（可选）
    """
    try:
        _check_session_owner(request.session_id, current_user_id)
        message = ChatMessageService.create(request)
        return GeneralResponse(
            success=True,
            data=message,
            message="消息创建成功",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建消息失败: {str(e)}")


@router.get("/search", response_model=GeneralResponse)
async def search_messages(
    keyword: str = Query(..., description="搜索关键词", min_length=1),
    limit: int = Query(50, description="每页数量", ge=1, le=100),
    offset: int = Query(0, description="偏移量", ge=0),
    current_user_id: int = Depends(get_current_user_id),
):
    """
    按消息内容关键词搜索对话（只搜索 message.content）。
    仅返回当前用户所属会话或未绑定用户的会话中的消息。
    返回每条匹配消息及所属会话标题，按消息创建时间倒序。
    """
    try:
        rows = ChatMessageService.search_by_content(
            keyword=keyword, user_id=current_user_id, limit=limit, offset=offset
        )
        total = ChatMessageService.count_search_by_content(keyword=keyword, user_id=current_user_id)
        items = [
            {
                "message": msg.model_dump(mode="json"),
                "session_id": session.id,
                "session_title": session.title,
            }
            for msg, session in rows
        ]
        return GeneralResponse(
            success=True,
            data={"items": items, "total": total},
            message="搜索成功",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"搜索消息失败: {str(e)}")


@router.get("/session/{session_id}", response_model=GeneralResponse)
async def list_messages_by_session(
    session_id: str = Path(..., description="会话ID"),
    limit: int = Query(100, description="每页数量", ge=1, le=500),
    offset: int = Query(0, description="偏移量", ge=0),
    current_user_id: int = Depends(get_current_user_id),
):
    """
    按会话 ID 获取消息列表（按创建时间正序），仅允许访问当前用户所属会话。user_id 从登录上下文获取。
    - **session_id**: 会话 ID（路径参数）
    - **limit**: 每页数量，默认 100
    - **offset**: 偏移量，默认 0
    """
    try:
        _check_session_owner(session_id, current_user_id)
        messages = ChatMessageService.get_by_session_id(
            session_id=session_id, limit=limit, offset=offset
        )
        total = ChatMessageService.count_by_session_id(session_id)
        return GeneralResponse(
            success=True,
            data={"items": messages, "total": total},
            message="消息列表获取成功",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取消息列表失败: {str(e)}")


@router.get("/{message_id}", response_model=GeneralResponse)
async def get_message(
    message_id: int = Path(..., description="消息ID", gt=0),
    current_user_id: int = Depends(get_current_user_id),
):
    """根据 ID 获取消息详情，仅允许访问当前用户所属会话的消息。user_id 从登录上下文获取。"""
    message = ChatMessageService.get_by_id(message_id)
    if not message:
        raise HTTPException(status_code=404, detail=f"消息 {message_id} 不存在")
    _check_session_owner(message.session_id, current_user_id)
    return GeneralResponse(
        success=True,
        data=message,
        message="消息获取成功",
    )


@router.put("/{message_id}", response_model=GeneralResponse)
async def update_message(
    message_id: int = Path(..., description="消息ID", gt=0),
    request: ChatMessageUpdate = ...,
    current_user_id: int = Depends(get_current_user_id),
):
    """
    更新消息（只更新传入的字段），仅允许更新当前用户所属会话的消息。user_id 从登录上下文获取。
    - **role**: 角色（可选）
    - **content**: 内容（可选）
    - **message_type**: 类型（可选）
    - **message_metadata**: 元数据（可选）
    """
    try:
        message = ChatMessageService.get_by_id(message_id)
        if not message:
            raise HTTPException(status_code=404, detail=f"消息 {message_id} 不存在")
        _check_session_owner(message.session_id, current_user_id)
        message = ChatMessageService.update(message_id, request)
        if not message:
            raise HTTPException(status_code=404, detail=f"消息 {message_id} 不存在")
        return GeneralResponse(
            success=True,
            data=message,
            message="消息更新成功",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新消息失败: {str(e)}")


@router.delete("/session/{session_id}", response_model=GeneralResponse)
async def delete_messages_by_session(
    session_id: str = Path(..., description="会话ID"),
    current_user_id: int = Depends(get_current_user_id),
):
    """删除某会话下的全部消息，仅允许操作当前用户所属会话。user_id 从登录上下文获取。"""
    try:
        _check_session_owner(session_id, current_user_id)
        count = ChatMessageService.delete_by_session_id(session_id)
        return GeneralResponse(
            success=True,
            data={"deleted_count": count},
            message=f"已删除该会话下 {count} 条消息",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除消息失败: {str(e)}")


@router.delete("/{message_id}", response_model=GeneralResponse)
async def delete_message(
    message_id: int = Path(..., description="消息ID", gt=0),
    current_user_id: int = Depends(get_current_user_id),
):
    """删除单条消息，仅允许删除当前用户所属会话的消息。user_id 从登录上下文获取。"""
    message = ChatMessageService.get_by_id(message_id)
    if message:
        _check_session_owner(message.session_id, current_user_id)
    success = ChatMessageService.delete(message_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"消息 {message_id} 不存在")
    return GeneralResponse(
        success=True,
        message=f"消息 {message_id} 已删除",
    )
