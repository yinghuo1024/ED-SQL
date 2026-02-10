"""
提供数据源的 CRUD 操作
"""
import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, Query, Path

from src.service.datasource_service import DataSourceService
from src.models.dto.request import DataSourceCreate, DataSourceUpdate
from src.models.dto.response import GeneralResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/nl2sql/schema/datasource", tags=["nl2sql - schema - datasource"])

@router.post("/create", response_model=GeneralResponse)
async def create_datasource(request: DataSourceCreate):
    """
    创建数据源
    
    - **name**: 数据源名称（必填）
    - **type**: 数据源类型：mysql, postgresql, sqlite（必填）
    - **host**: 主机地址（SQLite 可忽略）
    - **port**: 端口号（SQLite 可忽略）
    - **database_name**: 数据库名称（必填）；**SQLite 时填数据库文件路径**，如 ``./data.db``、``/path/to/app.db``
    - **username** / **password**: 用户名与密码（SQLite 可忽略）
    - **connection_url**: 完整连接 URL（可选，一般由系统根据 type 等自动生成）
    - **status**: 状态，默认为 active（可选）
    - **description**: 数据源描述（可选）
    - **user_id**: 所属用户ID（必填，与用户绑定）
    - **creator_id**: 创建者 ID（可选）
    """
    try:
        if request.user_id is None:
            raise HTTPException(status_code=400, detail="创建数据源必须提供 user_id（所属用户ID）")
        # 将请求模型转换为服务层模型
        datasource_create = DataSourceCreate(**request.model_dump())
        datasource = DataSourceService.create(datasource_create)
        return GeneralResponse(
            success=True, 
            data=datasource,
            message=f"数据源 {datasource.id} 创建成功"
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建数据源失败: {str(e)}")


@router.get("/{datasource_id}", response_model=GeneralResponse)
async def get_datasource(
    datasource_id: int = Path(..., description="数据源ID", gt=0),
    user_id: Optional[int] = Query(None, description="当前用户ID，传入则校验数据源归属", gt=0),
):
    """
    根据ID获取数据源详情。传入 user_id 时仅允许访问该用户所属的数据源。
    
    - **datasource_id**: 数据源ID（路径参数）
    - **user_id**: 可选，传入则校验归属
    """
    datasource = DataSourceService.get_by_id(datasource_id, user_id=user_id)
    if not datasource:
        raise HTTPException(status_code=404, detail=f"数据源 {datasource_id} 不存在")
    return GeneralResponse(
        success=True, 
        data=datasource,
        message=f"数据源 {datasource.id} 获取成功"
    )


@router.get("", response_model=GeneralResponse)
async def list_datasources(
    limit: int = Query(100, description="每页数量", ge=1, le=1000),
    offset: int = Query(0, description="页数", ge=0),
    status: Optional[str] = Query(None, description="状态筛选：active-启用，inactive-禁用"),
    user_id: Optional[int] = Query(None, description="按用户ID筛选，仅返回该用户的数据源", gt=0),
):
    """
    获取数据源列表。建议传 user_id 以按用户隔离。
    
    - **limit**: 每页数量，默认100，最大1000
    - **offset**: 偏移量，默认0
    - **status**: 状态筛选（可选）
    - **user_id**: 按用户筛选（可选）
    """
    try:
        datasources = DataSourceService.get_all(limit=limit, offset=offset, status=status, user_id=user_id)
        total = DataSourceService.count(status=status, user_id=user_id)
        
        return GeneralResponse(
            success=True, 
            data=datasources,
            message=f"数据源列表获取成功"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取数据源列表失败: {str(e)}")


@router.put("/{datasource_id}", response_model=GeneralResponse)
async def update_datasource(
    datasource_id: int = Path(..., description="数据源ID", gt=0),
    request: DataSourceUpdate = ...,
    user_id: Optional[int] = Query(None, description="当前用户ID，传入则校验数据源归属", gt=0),
):
    """
    更新数据源。传入 user_id 时仅允许更新该用户所属的数据源。
    
    - **datasource_id**: 数据源ID（路径参数）
    - **user_id**: 可选，传入则校验归属
    - 其他字段为可选，只更新提供的字段
    """
    try:
        datasource_update = DataSourceUpdate(**request.model_dump(exclude_unset=True))
        datasource = DataSourceService.update(datasource_id, datasource_update, user_id=user_id)
        if not datasource:
            raise HTTPException(status_code=404, detail=f"数据源 {datasource_id} 不存在")
        return GeneralResponse(
            success=True, 
            data=datasource,
            message=f"数据源 {datasource.id} 更新成功"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新数据源失败: {str(e)}")


@router.delete("/{datasource_id}")
async def delete_datasource(
    datasource_id: int = Path(..., description="数据源ID", gt=0),
    user_id: Optional[int] = Query(None, description="当前用户ID，传入则校验数据源归属", gt=0),
):
    """
    删除数据源。传入 user_id 时仅允许删除该用户所属的数据源。
    
    - **datasource_id**: 数据源ID（路径参数）
    - **user_id**: 可选，传入则校验归属
    """
    try:
        success = DataSourceService.delete(datasource_id, user_id=user_id)
        if not success:
            raise HTTPException(status_code=404, detail=f"数据源 {datasource_id} 不存在")
        return GeneralResponse(
            success=True, 
            message=f"数据源 {datasource_id} 已删除"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"删除数据源失败: {str(e)}")


@router.post("/{datasource_id}/test-connection", response_model=GeneralResponse)
async def test_connection(
    datasource_id: int = Path(..., description="数据源ID", gt=0),
    user_id: Optional[int] = Query(None, description="当前用户ID，传入则校验数据源归属", gt=0),
):
    """
    测试数据源连接。传入 user_id 时仅允许测试该用户所属的数据源。
    
    - **datasource_id**: 数据源ID（路径参数）
    - **user_id**: 可选，传入则校验归属
    - 测试结果会更新到数据源的 `test_status` 字段：success / failed / unknown
    """
    try:
        datasource = DataSourceService.get_by_id(datasource_id, user_id=user_id)
        if not datasource:
            raise HTTPException(status_code=404, detail=f"数据源 {datasource_id} 不存在")
        
        # 调用测试连接方法，该方法已经处理了所有异常并返回结果字典
        result = DataSourceService.test_connection(datasource)
        
        # 无论成功还是失败，都返回结果（不抛出异常）
        # 这样前端可以根据 success 字段判断结果
        return GeneralResponse(
            success=result["success"],
            data=result,
            message=result["message"]
        )
    except HTTPException:
        # 重新抛出 HTTP 异常（如 404）
        raise
    except Exception as e:
        # 记录未预期的错误，但返回友好的错误响应
        logger.error(f"测试连接时发生未预期的错误: {str(e)}", exc_info=True)
        # 返回错误响应而不是抛出500异常
        return GeneralResponse(
            success=False,
            data=None,
            message=f"测试连接时发生错误: {str(e)}"
        )