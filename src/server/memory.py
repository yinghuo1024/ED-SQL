"""
记忆管理 CRUD 接口（当前用户 ID 从认证上下文获取，无需显式传入）
"""
from typing import Optional, Any
from fastapi import APIRouter, HTTPException, Query, Path, Depends

from src.models.do import Memory
from src.models.dto.request import MemoryCreate, MemoryUpdate
from src.models.dto.response import GeneralResponse
from src.service.memory_service import MemoryService
from src.server.deps import get_current_user_id

router = APIRouter(prefix="/api/memory", tags=["memory"])


def _memory_to_response(m: Memory) -> dict[str, Any]:
    """将 Memory 转为响应 dict，统一使用 metadata 字段名"""
    d = m.model_dump()
    d["metadata"] = d.pop("memory_metadata", None)
    return d


@router.post("", response_model=GeneralResponse)
async def create_memory(
    request: MemoryCreate,
    current_user_id: int = Depends(get_current_user_id),
):
    """
    创建记忆（归属当前登录用户，user_id 由服务端从上下文获取）。
    - **session_id**: 可选，来源会话ID
    - **memory_type**: 记忆类型（fact/preference/summary/schema）
    - **content**: 记忆内容
    - **metadata**: 可选元数据
    """
    try:
        # 从上下文注入 user_id，请求体中的 user_id 不再使用
        create_data = request.model_dump(exclude={"user_id"})
        create_data["user_id"] = current_user_id
        memory = MemoryService.create(MemoryCreate(**create_data))
        return GeneralResponse(
            success=True,
            data=_memory_to_response(memory),
            message="记忆创建成功",
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建记忆失败: {str(e)}")


@router.get("", response_model=GeneralResponse)
async def list_memories(
    limit: int = Query(100, description="每页数量", ge=1, le=500),
    offset: int = Query(0, description="偏移量", ge=0),
    session_id: Optional[str] = Query(None, description="按会话ID筛选"),
    memory_type: Optional[str] = Query(None, description="按记忆类型筛选"),
    current_user_id: int = Depends(get_current_user_id),
):
    """
    获取当前用户的记忆列表（按更新时间倒序）。user_id 从登录上下文获取。
    """
    try:
        items = MemoryService.get_all(
            limit=limit,
            offset=offset,
            session_id=session_id,
            user_id=current_user_id,
            memory_type=memory_type,
        )
        total = MemoryService.count(
            session_id=session_id,
            user_id=current_user_id,
            memory_type=memory_type,
        )
        return GeneralResponse(
            success=True,
            data={"items": [_memory_to_response(m) for m in items], "total": total},
            message="记忆列表获取成功",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取记忆列表失败: {str(e)}")


@router.get("/{memory_id}", response_model=GeneralResponse)
async def get_memory(
    memory_id: int = Path(..., description="记忆ID"),
):
    """根据 ID 获取记忆详情。"""
    memory = MemoryService.get_by_id(memory_id)
    if not memory:
        raise HTTPException(status_code=404, detail=f"记忆 {memory_id} 不存在")
    return GeneralResponse(
        success=True,
        data=_memory_to_response(memory),
        message="记忆获取成功",
    )


@router.put("/{memory_id}", response_model=GeneralResponse)
async def update_memory(
    memory_id: int = Path(..., description="记忆ID"),
    request: MemoryUpdate = ...,
):
    """
    更新记忆（只更新传入的字段）。
    """
    try:
        memory = MemoryService.update(memory_id, request)
        if not memory:
            raise HTTPException(status_code=404, detail=f"记忆 {memory_id} 不存在")
        return GeneralResponse(
            success=True,
            data=_memory_to_response(memory),
            message="记忆更新成功",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新记忆失败: {str(e)}")


@router.delete("/{memory_id}", response_model=GeneralResponse)
async def delete_memory(
    memory_id: int = Path(..., description="记忆ID"),
):
    """删除记忆。"""
    success = MemoryService.delete(memory_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"记忆 {memory_id} 不存在")
    return GeneralResponse(
        success=True,
        message=f"记忆 {memory_id} 已删除",
    )
