"""
SQL 输出提取和清理工具
"""
import re
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def extract_sql_from_response(content: str) -> str:
    """
    从 LLM 响应中提取 SQL 语句。
    
    处理以下情况：
    1. Markdown 代码块格式：```sql ... ```
    2. 纯 SQL 语句（无格式）
    3. 包含解释性文字的响应
    4. 多个 SQL 语句（返回第一个）
    
    Args:
        content: LLM 响应内容
        
    Returns:
        清理后的 SQL 语句字符串
    """
    if not content:
        return ""
    
    content = content.strip()
    
    # 1. 尝试提取 markdown 代码块中的 SQL
    # 匹配 ```sql ... ``` 或 ``` ... ```
    sql_code_block_pattern = r'```(?:sql)?\s*\n?(.*?)```'
    matches = re.findall(sql_code_block_pattern, content, re.DOTALL | re.IGNORECASE)
    
    if matches:
        # 取第一个匹配的代码块
        sql = matches[0].strip()
        logger.debug("从 markdown 代码块中提取 SQL")
        return _clean_sql(sql)
    
    # 2. 如果没有代码块，尝试查找 SQL 语句
    # SQL 通常以 SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, ALTER 等开头
    sql_keywords = [
        r'SELECT\s+',
        r'INSERT\s+INTO\s+',
        r'UPDATE\s+',
        r'DELETE\s+FROM\s+',
        r'CREATE\s+',
        r'DROP\s+',
        r'ALTER\s+',
        r'WITH\s+',  # CTE
    ]
    
    for pattern in sql_keywords:
        match = re.search(pattern, content, re.IGNORECASE)
        if match:
            # 从匹配位置开始提取到分号或文件末尾
            start_pos = match.start()
            sql = content[start_pos:]
            
            # 尝试找到 SQL 语句的结束位置（分号或下一个 SQL 关键字之前）
            # 查找最后一个分号，或者如果没有分号，取到文本末尾
            semicolon_pos = sql.rfind(';')
            if semicolon_pos > 0:
                sql = sql[:semicolon_pos + 1]
            else:
                # 如果没有分号，尝试找到下一个 SQL 关键字或文本末尾
                next_sql_match = None
                for next_pattern in sql_keywords:
                    next_match = re.search(next_pattern, sql[1:], re.IGNORECASE)
                    if next_match:
                        if next_sql_match is None or next_match.start() < next_sql_match.start():
                            next_sql_match = next_match
                
                if next_sql_match:
                    sql = sql[:next_sql_match.start() + 1]
            
            logger.debug(f"从文本中提取 SQL（关键字: {pattern.strip()}）")
            return _clean_sql(sql)
    
    # 3. 如果都没有找到，返回清理后的原始内容
    logger.warning("未找到明确的 SQL 语句，返回清理后的原始内容")
    return _clean_sql(content)


def _clean_sql(sql: str) -> str:
    """
    清理 SQL 语句。
    
    Args:
        sql: 原始 SQL 字符串
        
    Returns:
        清理后的 SQL 字符串
    """
    if not sql:
        return ""
    
    # 移除前后空白
    sql = sql.strip()
    
    # 移除行首行尾的空白字符，但保留语句内部的格式
    lines = sql.split('\n')
    cleaned_lines = []
    
    for line in lines:
        cleaned_line = line.rstrip()  # 只移除行尾空白
        if cleaned_line:  # 保留非空行
            cleaned_lines.append(cleaned_line)
        elif cleaned_lines:  # 保留空行（用于分隔 SQL 子句）
            cleaned_lines.append('')
    
    sql = '\n'.join(cleaned_lines)
    
    # 移除多余的空行（连续的空行只保留一个）
    sql = re.sub(r'\n{3,}', '\n\n', sql)
    
    # 移除控制字符
    sql = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F-\x9F]', '', sql)
    
    return sql.strip()


def extract_multiple_sql_statements(content: str) -> list[str]:
    """
    从响应中提取多个 SQL 语句。
    
    Args:
        content: LLM 响应内容
        
    Returns:
        SQL 语句列表
    """
    if not content:
        return []
    
    # 先提取第一个 SQL
    first_sql = extract_sql_from_response(content)
    if not first_sql:
        return []
    
    # 如果第一个 SQL 包含分号，可能还有更多 SQL
    # 这里简化处理，只返回第一个
    # 如果需要支持多个 SQL，可以进一步实现
    
    return [first_sql]