"""
    模式探索工具

    提供列值验证和模式探索功能，用于 Planner 的 ReAct 工具调用。
"""
import logging
from typing import Optional

from langchain_core.tools import tool
from langchain_core.runnables.config import var_child_runnable_config

from src.core.database.sql_execute import SQLExecutor
from src.core.configuration import Configuration
from src.service.datasource_service import DataSourceService

logger = logging.getLogger(__name__)


def _get_datasource_id_from_config() -> Optional[int]:
    """从 LangChain 内置的 contextvar 中获取 datasource_id"""
    config = var_child_runnable_config.get()
    if not config:
        return None
    
    try:
        configurable = Configuration.from_runnable_config(config)
        datasource_id = configurable.datasource_id if configurable.datasource_id else None
        logger.debug(f"Get datasource_id from config: {datasource_id}")
        return datasource_id
    except Exception as e:
        logger.warning(f"Failed to get datasource_id from config: {e}")
        return None


def _get_sql_executor(datasource_id: int) -> Optional[SQLExecutor]:
    """根据 datasource_id 获取 SQL 执行器"""
    datasource = DataSourceService.get_by_id(datasource_id)
    if not datasource:
        logger.error(f"Datasource not found: {datasource_id}")
        return None
    return SQLExecutor(name=datasource.database_name, url=datasource.connection_url)


def _escape_sql_value(value: str) -> str:
    """转义 SQL 字符串中的特殊字符，防止 SQL 注入"""
    return value.replace("'", "''")


def _escape_like_pattern(value: str) -> str:
    """转义 LIKE 模式中的特殊字符"""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_").replace("'", "''")


@tool
def explore_column_values(
    table_name: str, 
    column_name: str, 
    search_value: Optional[str] = None
) -> str:
    """
    探索指定表列的值。可用于：
    1. 查看某列有哪些不同的值（不传 search_value）
    2. 验证某个值是否存在于该列中（传 search_value）
    3. 查找与某个值相似的实际值（传 search_value，如"北京"可能匹配到"北京市"）
    
    使用场景：
    - SQL 执行返回空结果时，检查 WHERE 条件中的值是否正确
    - 不确定某列有哪些可选值时，查看样本值
    
    Args:
        table_name: 表名
        column_name: 列名
        search_value: 可选，要查找/验证的值。为空时返回该列的样本值。
    
    Returns:
        验证结果描述，包含该列的样本值和匹配情况
    """
    logger.info(f"explore_column_values: table={table_name}, column={column_name}, search={search_value}")
    
    try:
        # 获取 datasource_id
        datasource_id = _get_datasource_id_from_config()
        if not datasource_id:
            return "错误：无法获取数据源 ID，请确保已配置数据源"
        
        # 获取 SQL 执行器
        executor = _get_sql_executor(datasource_id)
        if not executor:
            return f"错误：无法连接到数据源 (ID: {datasource_id})"
        
        result_parts = [f"表 `{table_name}` 列 `{column_name}` 探索结果："]
        
        if search_value:
            # 有搜索值时：在数据库层面进行匹配
            escaped_value = _escape_sql_value(search_value)
            
            # 1. 精确匹配查询
            exact_sql = f"SELECT 1 FROM `{table_name}` WHERE `{column_name}` = '{escaped_value}' LIMIT 1"
            exact_result = executor.execute(exact_sql)
            
            if exact_result.success and exact_result.data:
                result_parts.append(f"✓ 值 '{search_value}' 存在")
            else:
                # 2. 模糊匹配查询相似值
                escaped_pattern = _escape_like_pattern(search_value)
                like_sql = f"SELECT DISTINCT `{column_name}` FROM `{table_name}` WHERE `{column_name}` LIKE '%{escaped_pattern}%' LIMIT 10"
                like_result = executor.execute(like_sql)
                
                similar_values = []
                if like_result.success and like_result.data:
                    similar_values = [
                        str(row.get(column_name, "")) 
                        for row in like_result.data 
                        if row.get(column_name) is not None
                    ]
                
                if similar_values:
                    result_parts.append(f"✗ 值 '{search_value}' 不存在，相似值: {similar_values}")
                else:
                    result_parts.append(f"✗ 值 '{search_value}' 不存在，无相似值")
            
            # 3. 获取少量样本值供参考
            sample_sql = f"SELECT DISTINCT `{column_name}` FROM `{table_name}` LIMIT 20"
        else:
            # 无搜索值时：只返回样本值
            sample_sql = f"SELECT DISTINCT `{column_name}` FROM `{table_name}` LIMIT 20"
        
        # 执行样本查询
        sample_result = executor.execute(sample_sql)
        if sample_result.success and sample_result.data:
            sample_values = [
                str(row.get(column_name, "")) 
                for row in sample_result.data 
                if row.get(column_name) is not None
            ]
            result_parts.append(f"样本值: {sample_values}")
        elif not search_value:
            # 只有在无搜索值且无数据时才报告
            return f"表 `{table_name}` 的 `{column_name}` 列没有数据"
        
        return "\n".join(result_parts)
        
    except Exception as e:
        logger.error(f"explore_column_values error: {e}", exc_info=True)
        return f"执行失败: {e}"
