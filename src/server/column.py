"""
    提供列的 CRUD 操作
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Path

from src.models.dto.request import ColumnCreate, ColumnUpdate
from src.models.dto.response import GeneralResponse
from src.service.column_service import ColumnService

router = APIRouter(prefix="/api/nl2sql/schema/column", tags=["nl2sql - schema - column"])


@router.post("/create", response_model=GeneralResponse)
async def create_column(request: ColumnCreate):
    """
    创建列信息
    
    - **table_id**: 所属表ID（必填）
    - **name**: 列名（必填）
    - **name_cn**: 列中文名（可选）
    - **data_type**: 数据类型（必填）
    - **is_nullable**: 是否可为空（可选）
    - **is_primary_key**: 是否为主键（可选）
    - **is_foreign_key**: 是否为外键（可选）
    - **default_value**: 默认值（可选）
    - **comment**: 列注释/说明（可选）
    - **position**: 列位置顺序（可选）
    """
    try:
        # 将请求模型转换为服务层模型
        column_create = ColumnCreate(**request.model_dump())
        column = ColumnService.create(column_create)
        return GeneralResponse(
            success=True, 
            data=column,
            message=f"列 {column.id} 创建成功"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建列失败: {str(e)}")


@router.get("/{column_id}", response_model=GeneralResponse)
async def get_column(
    column_id: int = Path(..., description="列ID", gt=0)
):
    """
    根据ID获取列详情
    
    - **column_id**: 列ID（路径参数）
    """
    column = ColumnService.get_by_id(column_id)
    if not column:
        raise HTTPException(status_code=404, detail=f"列 {column_id} 不存在")
    return GeneralResponse(
        success=True, 
        data=column,
        message=f"列 {column.id} 获取成功"
    )


@router.get("", response_model=GeneralResponse)
async def list_columns(
    limit: int = Query(100, description="每页数量", ge=1, le=1000),
    offset: int = Query(0, description="偏移量", ge=0),
    table_id: Optional[int] = Query(None, description="表ID筛选", gt=0),
):
    """
    获取列信息列表
    
    - **limit**: 每页数量，默认100，最大1000
    - **offset**: 偏移量，默认0
    - **table_id**: 表ID筛选（可选）
    """
    try:
        columns = ColumnService.get_all(limit=limit, offset=offset, table_id=table_id)
        total = ColumnService.count(table_id=table_id)
        
        return GeneralResponse(
            success=True, 
            data=columns,
            message=f"列列表获取成功"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取列列表失败: {str(e)}")


@router.put("/{column_id}", response_model=GeneralResponse)
async def update_column(
    column_id: int = Path(..., description="列ID", gt=0),
    request: ColumnUpdate = ...,
):
    """
    更新列信息
    
    - **column_id**: 列ID（路径参数）
    - 其他字段为可选，只更新提供的字段
    """
    try:
        # 将请求模型转换为服务层模型
        column_update = ColumnUpdate(**request.model_dump(exclude_unset=True))
        column = ColumnService.update(column_id, column_update)
        if not column:
            raise HTTPException(status_code=404, detail=f"列 {column_id} 不存在")
        return GeneralResponse(
            success=True, 
            data=column,
            message=f"列 {column.id} 更新成功"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新列失败: {str(e)}")


@router.delete("/{column_id}")
async def delete_column(
    column_id: int = Path(..., description="列ID", gt=0)
):
    """
    删除列信息
    
    - **column_id**: 列ID（路径参数）
    """
    try:
        success = ColumnService.delete(column_id)
        if not success:
            raise HTTPException(status_code=404, detail=f"列 {column_id} 不存在")
        return GeneralResponse(
            success=True, 
            message=f"列 {column_id} 已删除"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除列失败: {str(e)}")