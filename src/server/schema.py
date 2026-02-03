"""
Schema 管理相关的 API 接口
提供基于 Excel 向量化数据库模式信息到向量数据库的操作
"""
import io
import pandas as pd
import logging
from typing import Dict

from fastapi import HTTPException, File, UploadFile, Form
from fastapi import APIRouter
from fastapi.params import Path
from fastapi.responses import FileResponse

from src.core.config import get_config
from src.models.dto.response import GeneralResponse
from src.service import SchemaService
from src.schema_linking import TokenExploratorySchemaLinking

schema_service = SchemaService()
logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/nl2sql/schema", tags=["nl2sql - schema"])

@router.post("/sync/{datasource_id}", response_model=GeneralResponse)
async def schema_sync(
    datasource_id: int = Path(..., description="数据源ID", gt=0),
):
    """
        数据库模式信息同步，通过数据源进行连接，然后获取数据库模式信息，并存储到Mysql数据库中，并进行向量化
        
        - **datasource_id**: 数据源ID（路径参数）
    """
    try:
        # 初始化模式信息
        schema_service.init(datasource_id)
        
        return GeneralResponse(
            success=True,
            message="数据库模式信息初始化成功"
        )
        
    except Exception as e:
        logger.error(f"数据库模式信息初始化失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"数据库模式信息初始化失败: {str(e)}")

@router.post("/vectorize/{datasource_id}", response_model=GeneralResponse)
async def vectorize(
    datasource_id: int = Path(..., description="数据源ID", gt=0),
):
    """
    向量化数据源
    
    - **datasource_id**: 数据源ID（路径参数）
    """
    try:
        schema_service.dense_vectorize(datasource_id)
        schema_service.sparse_vectorize(datasource_id)

        return GeneralResponse(
            success=True,
            message="数据源同步向量化成功"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"向量化数据源失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"向量化数据源失败: {str(e)}") from e


@router.post("/link/{datasource_id}", response_model=GeneralResponse)
async def link(
    datasource_id: int = Path(..., description="数据源ID", gt=0),
    query: str = Form(..., description="查询语句"),
):
    """
    模式链接
    """
    try:
        linker = TokenExploratorySchemaLinking(datasource_id)
        result = await linker.link(query)
        return GeneralResponse(
            success=True,
            data=result,
            message="模式链接成功"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"模式链接失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"模式链接失败: {str(e)}") from e

# ========== 下载模板 =============
@router.get("/template")
async def download_template():
    """
    下载Excel模板文件
    
    返回 data/数据表结构.xlsx 模板文件，用于批量导入数据库表结构信息
    """
    try:
        project_root = get_config().project_root
        template_path = project_root / "data" / "数据表结构模板.xlsx"
        
        # 检查文件是否存在
        if not template_path.exists():
            raise HTTPException(
                status_code=404, 
                detail=f"模板文件不存在: {template_path}"
            )
        
        # 返回文件
        return FileResponse(
            path=str(template_path),
            filename="数据表结构模板.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"下载模板文件失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"下载模板文件失败: {str(e)}")

# ========== 基于 excel 向量化 =============
@router.post("/excel", response_model=GeneralResponse)
async def vectorize_from_excel(
    file: UploadFile = File(..., description="Excel文件")
):
    """
    从Excel文件直接向量化数据表结构到Milvus（不创建数据源、表、列等中间记录）
    
    支持的Excel格式（参考 data/数据表结构.xlsx）：
    - 列名：库名中文、库名英文、表英文、表中文、表描述、字段英文名、字段中文名、中文注释
    - 每行代表一个列的定义
    - 相同表名的列会被归类到同一张表
    - 支持多个数据库：Excel中可以包含多个数据库的数据，系统会自动按数据库分组处理
    
    处理逻辑：
    1. 按数据库名分组（从"库名英文"列提取）
    2. 每个数据库独立向量化
    3. 返回所有数据库的处理结果
    """
    try:
        # 验证文件类型
        if not file.filename.endswith(('.xlsx', '.xls')):
            raise HTTPException(status_code=400, detail="只支持 .xlsx 或 .xls 格式的Excel文件")
        
        # 读取Excel
        contents = await file.read()
        try:
            df = pd.read_excel(io.BytesIO(contents), engine='openpyxl' if file.filename.endswith('.xlsx') else None)
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"读取Excel文件失败: {str(e)}")
        
        # 验证必要的列
        column_mapping = _get_column_mapping()
        required_columns = ['database_name', 'table_name', 'column_name']
        missing_columns = [col for col in required_columns if column_mapping[col] not in df.columns]
        if missing_columns:
            missing_names = [column_mapping[col] for col in missing_columns]
            raise HTTPException(
                status_code=400,
                detail=f"Excel文件缺少必要的列: {', '.join(missing_names)}"
            )
        
        # 将DataFrame转换为schema_info_dict格式
        schema_info_dict = _df_to_schema_dict(df, column_mapping)
        
        if not schema_info_dict:
            raise HTTPException(status_code=400, detail="无法从Excel中提取数据库数据，请确保'库名英文'列有有效值")
        
        logger.info(f"📊 检测到 {len(schema_info_dict)} 个数据库: {', '.join(schema_info_dict.keys())}")
        
        # 解析Excel数据并向量化
        schema_service.sync_schema_from_excel(schema_info_dict)
        
        # 统计信息
        total_tables = 0
        total_columns = 0
        
        for database_name, records in schema_info_dict.items():
            # 统计每个数据库的表和列数量
            tables = set(record['table_name'] for record in records)
            db_tables_count = len(tables)
            db_columns_count = len(records)
            
            total_tables += db_tables_count
            total_columns += db_columns_count
        
        message = f"成功从Excel文件向量化 {len(schema_info_dict)} 个数据库，共 {total_tables} 张表和 {total_columns} 个列"
        
        return GeneralResponse(
            success=True,
            message=message,
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"从Excel向量化失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"从Excel向量化失败: {str(e)}")

def _get_column_mapping():
    """列名映射配置"""
    return {
        'database_name_cn': '库名中文',
        'database_name': '库名英文',
        'table_name': '表英文',
        'table_name_cn': '表中文',
        'table_comment': '表描述',
        'column_name': '字段英文名',
        'column_name_cn': '字段中文名',
        'column_comment': '中文注释',
    }

def _get_cell_value(row, col_name, default=''):
    """安全获取单元格值"""
    if col_name not in row.index or pd.isna(row[col_name]):
        return default
    value = str(row[col_name]).strip()
    return value if value and value != 'nan' else default

def _df_to_schema_dict(df: pd.DataFrame, column_mapping: Dict[str, str]) -> Dict[str, list]:
    """
    将DataFrame转换为sync_schema_from_excel需要的格式
    
    Args:
        df: Excel读取的DataFrame
        column_mapping: 列名映射
        
    Returns:
        Dict[str, List[Dict]]: {
            "database_name": [
                {
                    "database_name": "数据库名",
                    "table_name": "表名",
                    "column_name": "列名",
                    ...
                }
            ]
        }
    """
    schema_info_dict: Dict[str, list] = {}
    
    for _, row in df.iterrows():
        # 提取必要字段
        database_name = _get_cell_value(row, column_mapping['database_name'])
        table_name = _get_cell_value(row, column_mapping['table_name'])
        column_name = _get_cell_value(row, column_mapping['column_name'])
        
        # 跳过无效行
        if not database_name or not table_name or not column_name:
            continue
        
        # 提取可选字段
        record = {
            'database_name': database_name,
            'table_name': table_name,
            'column_name': column_name,
            'table_name_cn': _get_cell_value(row, column_mapping.get('table_name_cn', '')),
            'column_name_cn': _get_cell_value(row, column_mapping.get('column_name_cn', '')),
            'table_comment': _get_cell_value(row, column_mapping.get('table_comment', '')),
            'column_comment': _get_cell_value(row, column_mapping.get('column_comment', '')),
            'database_name_cn': _get_cell_value(row, column_mapping.get('database_name_cn', '')),
        }
        
        # 按数据库分组
        if database_name not in schema_info_dict:
            schema_info_dict[database_name] = []
        schema_info_dict[database_name].append(record)
    
    return schema_info_dict