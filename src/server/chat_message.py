"""
聊天消息 CRUD 接口
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Path

from src.models.dto.request import ChatMessageCreate, ChatMessageUpdate
from src.models.dto.response import GeneralResponse
from src.service.chat_message_service import ChatMessageService

router = APIRouter(prefix="/api/chat/message", tags=["chat - message"])


@router.post("", response_model=GeneralResponse)
async def create_message(request: ChatMessageCreate):
    """
    创建聊天消息。
    - **session_id**: 会话 ID（必填）
    - **role**: 角色 user / assistant / system（必填）
    - **content**: 消息内容（必填）
    - **message_type**: 类型，默认 text
    - **message_metadata**: 元数据 JSON（可选）
    """
    try:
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


@router.get("/session/{session_id}", response_model=GeneralResponse)
async def list_messages_by_session(
    session_id: str = Path(..., description="会话ID"),
    limit: int = Query(100, description="每页数量", ge=1, le=500),
    offset: int = Query(0, description="偏移量", ge=0),
):
    """
    按会话 ID 获取消息列表（按创建时间正序）。
    - **session_id**: 会话 ID（路径参数）
    - **limit**: 每页数量，默认 100
    - **offset**: 偏移量，默认 0
    """
    try:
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
):
    """根据 ID 获取消息详情。"""
    message = ChatMessageService.get_by_id(message_id)
    if not message:
        raise HTTPException(status_code=404, detail=f"消息 {message_id} 不存在")
    return GeneralResponse(
        success=True,
        data=message,
        message="消息获取成功",
    )


@router.put("/{message_id}", response_model=GeneralResponse)
async def update_message(
    message_id: int = Path(..., description="消息ID", gt=0),
    request: ChatMessageUpdate = ...,
):
    """
    更新消息（只更新传入的字段）。
    - **role**: 角色（可选）
    - **content**: 内容（可选）
    - **message_type**: 类型（可选）
    - **message_metadata**: 元数据（可选）
    """
    try:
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
):
    """删除某会话下的全部消息。"""
    try:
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
):
    """删除单条消息。"""
    success = ChatMessageService.delete(message_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"消息 {message_id} 不存在")
    return GeneralResponse(
        success=True,
        message=f"消息 {message_id} 已删除",
    )
