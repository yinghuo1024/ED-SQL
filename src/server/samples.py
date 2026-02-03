"""
    提供样本的 CRUD 操作
"""
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Path

from src.service.sample_service import SampleService
from src.models.dto.request import SampleCreate, SampleUpdate
from src.models.dto.response import GeneralResponse

router = APIRouter(prefix="/api/nl2sql/samples", tags=["nl2sql - samples"])

@router.post("/create", response_model=GeneralResponse)
async def create_sample(request: SampleCreate):
    """
    创建样本信息
    
    - **column_id**: 所属列ID（列级样本，必填）
    - **sample_type**: 样本类型: enum, random（必填）
    - **sample_data**: 样本数据（字符串，必填）
    """
    try:
        # 将请求模型转换为服务层模型
        sample_create = SampleCreate(**request.model_dump())
        sample = SampleService.create(sample_create)
        return GeneralResponse(
            success=True, 
            data=sample,
            message=f"样本 {sample.id} 创建成功")
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建样本失败: {str(e)}")

@router.post("/upsert", response_model=GeneralResponse)
async def upsert_sample(request: SampleCreate):
    """
    创建或更新样本信息（按 column_id + sample_type 幂等）
    
    - **column_id**: 所属列ID
    - **sample_type**: enum / random
    - **sample_data**: 样本数据（字符串）
    """
    try:
        sample_create = SampleCreate(**request.model_dump())
        sample = SampleService.create_or_update(sample_create)
        return GeneralResponse(
            success=True, 
            data=sample,
            message=f"样本 {sample.id} 创建或更新成功"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Upsert 样本失败: {str(e)}")


@router.get("/{sample_id}", response_model=GeneralResponse)
async def get_sample(
    sample_id: str = Path(..., description="样本ID（UUID字符串）", min_length=1)
):
    """
    根据ID获取样本详情
    
    - **sample_id**: 样本ID（路径参数）
    """
    sample = SampleService.get_by_id(sample_id)
    if not sample:
        raise HTTPException(status_code=404, detail=f"样本 {sample_id} 不存在")
    return GeneralResponse(
        success=True, 
        data=sample,
        message=f"样本 {sample.id} 获取成功"
    )


@router.get("", response_model=GeneralResponse)
async def list_samples(
    limit: int = Query(100, description="每页数量", ge=1, le=1000),
    offset: int = Query(0, description="偏移量", ge=0),
    table_id: Optional[int] = Query(None, description="表ID筛选", gt=0),
    column_id: Optional[int] = Query(None, description="列ID筛选", gt=0),
    sample_type: Optional[str] = Query(None, description="样本类型筛选: enum, random"),
):
    """
    获取样本信息列表
    
    - **limit**: 每页数量，默认100，最大1000
    - **offset**: 偏移量，默认0
    - **table_id**: 表ID筛选（可选）
    - **column_id**: 列ID筛选（可选）
    - **sample_type**: 样本类型筛选（可选）
    """
    try:
        samples = SampleService.get_all(
            limit=limit, 
            offset=offset, 
            table_id=table_id, 
            column_id=column_id, 
            sample_type=sample_type
        )
        total = SampleService.count(table_id=table_id, column_id=column_id, sample_type=sample_type)
        
        return GeneralResponse(
            success=True, 
            data=samples,
            message=f"样本列表获取成功")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取样本列表失败: {str(e)}")


@router.put("/{sample_id}", response_model=GeneralResponse)
async def update_sample(
    sample_id: str = Path(..., description="样本ID（UUID字符串）", min_length=1),
    request: SampleUpdate = ...,
):
    """
    更新样本信息
    
    - **sample_id**: 样本ID（路径参数）
    - 其他字段为可选，只更新提供的字段
    """
    try:
        # 将请求模型转换为服务层模型
        sample_update = SampleUpdate(**request.model_dump(exclude_unset=True))
        sample = SampleService.update(sample_id, sample_update)
        if not sample:
            raise HTTPException(status_code=404, detail=f"样本 {sample_id} 不存在")
        return GeneralResponse(
            success=True, 
            data=sample,
            message=f"样本 {sample.id} 更新成功")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新样本失败: {str(e)}")


@router.delete("/{sample_id}")
async def delete_sample(
    sample_id: str = Path(..., description="样本ID（UUID字符串）", min_length=1)
):
    """
    删除样本信息
    
    - **sample_id**: 样本ID（路径参数）
    """
    try:
        success = SampleService.delete(sample_id)
        if not success:
            raise HTTPException(status_code=404, detail=f"样本 {sample_id} 不存在")
        return GeneralResponse(
            success=True, 
            message=f"样本 {sample_id} 已删除"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除样本失败: {str(e)}")


@router.delete("/by_table/{table_id}")
async def delete_samples_by_table(
    table_id: int = Path(..., description="表ID", gt=0)
):
    """根据表ID删除该表下所有样本"""
    try:
        deleted = SampleService.delete_by_table_id(table_id)
        return GeneralResponse(
            success=True, 
            data=deleted,
            message=f"按表删除样本成功"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"按表删除样本失败: {str(e)}")


@router.delete("/by_column/{column_id}")
async def delete_samples_by_column(
    column_id: int = Path(..., description="列ID", gt=0)
):
    """根据列ID删除该列下所有样本"""
    try:
        deleted = SampleService.delete_by_column_id(column_id)
        return GeneralResponse(
            success=True, 
            data=deleted,
            message=f"按列删除样本成功"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"按列删除样本失败: {str(e)}")