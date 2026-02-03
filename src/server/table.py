"""
    提供表的 CRUD 操作
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Path

from src.models.dto.request import TableCreate, TableUpdate
from src.service.table_service import TableService
from src.models.dto.request import TableCreate, TableUpdate
from src.models.dto.response import GeneralResponse

router = APIRouter(prefix="/api/nl2sql/schema/table", tags=["nl2sql - schema - table"])

@router.post("/create", response_model=GeneralResponse)
async def create_table(request: TableCreate):
    """
    创建表信息
    
    - **data_source_id**: 所属数据源ID（必填）
    - **name**: 表名（必填）
    - **name_cn**: 表中文名（可选）
    - **table_schema**: 表所属schema（可选）
    - **comment**: 表注释/说明（可选）
    - **row_count**: 行数（可选）
    """
    try:
        # 将请求模型转换为服务层模型
        table_create = TableCreate(**request.model_dump())
        table = TableService.create(table_create)
        return GeneralResponse(
            success=True, 
            data=table,
            message=f"表 {table.id} 创建成功"
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建表失败: {str(e)}")


@router.get("/{table_id}", response_model=GeneralResponse)
async def get_table(
    table_id: int = Path(..., description="表ID", gt=0)
):
    """
    根据ID获取表详情
    
    - **table_id**: 表ID（路径参数）
    """
    table = TableService.get_by_id(table_id)
    if not table:
        raise HTTPException(status_code=404, detail=f"表 {table_id} 不存在")
    return GeneralResponse(
        success=True, 
        data=table,
        message=f"表 {table.id} 获取成功"
    )


@router.get("", response_model=GeneralResponse)
async def list_tables(
    limit: int = Query(100, description="每页数量", ge=1, le=1000),
    offset: int = Query(0, description="偏移量", ge=0),
    data_source_id: Optional[int] = Query(None, description="数据源ID筛选", gt=0),
):
    """
    获取表信息列表
    
    - **limit**: 每页数量，默认100，最大1000
    - **offset**: 偏移量，默认0
    - **data_source_id**: 数据源ID筛选（可选）
    """
    try:
        tables = TableService.get_all(limit=limit, offset=offset, data_source_id=data_source_id)
        total = TableService.count(data_source_id=data_source_id)
        
        return GeneralResponse(
            success=True, 
            data=tables,
            message=f"表列表获取成功"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取表列表失败: {str(e)}")


@router.put("/{table_id}", response_model=GeneralResponse)
async def update_table(
    table_id: int = Path(..., description="表ID", gt=0),
    request: TableUpdate = ...,
):
    """
    更新表信息
    
    - **table_id**: 表ID（路径参数）
    - 其他字段为可选，只更新提供的字段
    """
    try:
        # 将请求模型转换为服务层模型
        table_update = TableUpdate(**request.model_dump(exclude_unset=True))
        table = TableService.update(table_id, table_update)
        if not table:
            raise HTTPException(status_code=404, detail=f"表 {table_id} 不存在")
        return GeneralResponse(
            success=True, 
            data=table,
            message=f"表 {table.id} 更新成功"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新表失败: {str(e)}")


@router.delete("/{table_id}")
async def delete_table(
    table_id: int = Path(..., description="表ID", gt=0)
):
    """
    删除表信息
    
    - **table_id**: 表ID（路径参数）
    """
    try:
        success = TableService.delete(table_id)
        if not success:
            raise HTTPException(status_code=404, detail=f"表 {table_id} 不存在")
        return GeneralResponse(
            success=True, 
            message=f"表 {table_id} 已删除"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除表失败: {str(e)}")