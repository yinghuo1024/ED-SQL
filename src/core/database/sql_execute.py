import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from sqlalchemy import text

from .connection_pool import get_db_pool
from src.service.datasource_service import DataSourceService

logger = logging.getLogger(__name__)

@dataclass
class SQLExecutionResult:
    """SQL 执行结果"""
    success: bool
    data: Optional[List[Dict[str, Any]]] = None
    error: Optional[str] = None
    rowcount: Optional[int] = None


class SQLExecutor:
    def __init__(self, name: str, url: str):
        self.name = name
        self.url = url
        self.db_pool = get_db_pool(name, url)

    def execute(self, sql: str) -> SQLExecutionResult:
        """
        执行 SQL 语句
        
        Returns:
            SQLExecutionResult: 包含执行结果的对象
                - success: 是否执行成功
                - data: 查询结果数据（SELECT 查询时返回，格式为字典列表）
                - error: 错误信息（执行失败时返回）
                - rowcount: 受影响的行数（INSERT/UPDATE/DELETE 查询时返回）
        """
        if not sql or not sql.strip():
            return SQLExecutionResult(
                success=False,
                error="SQL 语句为空"
            )
        
        try:
            with self.db_pool.get_session() as session:
                # 执行 SQL
                result = session.execute(text(sql))
                
                # 判断 SQL 类型
                sql_upper = sql.strip().upper()
                is_select = sql_upper.startswith("SELECT")
                
                if is_select:
                    # SELECT 查询：获取所有结果
                    rows = result.fetchall()
                    
                    # 转换为字典列表
                    if rows:
                        # 获取列名
                        columns = result.keys()
                        # 将每行转换为字典
                        data = [dict(zip(columns, row)) for row in rows]
                    else:
                        data = []
                    
                    return SQLExecutionResult(
                        success=True,
                        data=data,
                        rowcount=len(data)
                    )
                else:
                    # INSERT/UPDATE/DELETE 等：返回受影响的行数
                    rowcount = result.rowcount
                    return SQLExecutionResult(
                        success=True,
                        data=None,
                        rowcount=rowcount
                    )
                    
        except Exception as e:
            logger.error(f"SQL 执行失败: {e}", exc_info=True)
            return SQLExecutionResult(
                success=False,
                error=f"SQL 执行失败: {str(e)}"
            )
def get_sql_executor(datasource_id: int) -> SQLExecutor:
    datasource = DataSourceService.get_by_id(datasource_id)
    if not datasource:
        raise ValueError(f"数据源不存在: {datasource_id}")
    sql_executor = SQLExecutor(datasource.database_name, datasource.connection_url)
    return sql_executor