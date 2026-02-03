"""
Token 提取和清理工具
"""
import re
import json
import logging
from typing import List

logger = logging.getLogger(__name__)


def extract_tokens_from_response(content: str) -> List[str]:
    """
    从 LLM 响应中提取分词列表（tokens）。
    
    处理以下情况：
    1. JSON 数组格式：["token1", "token2", ...]
    2. Markdown 代码块格式：```json\n["token1", "token2"]\n```
    3. 纯文本列表格式：token1, token2, token3
    4. 包含解释性文字的响应
    
    Args:
        content: LLM 响应内容
        
    Returns:
        清理后的 token 列表
    """
    if not content:
        return []
    
    content = content.strip()
    
    # 1. 尝试提取 markdown 代码块中的 JSON
    json_code_block_pattern = r'```(?:json)?\s*\n?(.*?)```'
    matches = re.findall(json_code_block_pattern, content, re.DOTALL | re.IGNORECASE)
    
    if matches:
        # 取第一个匹配的代码块
        json_content = matches[0].strip()
        logger.debug("从 markdown 代码块中提取 JSON")
        try:
            tokens = json.loads(json_content)
            if isinstance(tokens, list):
                return _clean_tokens(tokens)
        except json.JSONDecodeError:
            logger.warning("无法解析 markdown 代码块中的 JSON，尝试其他方法")
    
    # 2. 尝试直接解析 JSON 数组
    # 查找 JSON 数组模式：[...]
    json_array_pattern = r'\[.*?\]'
    matches = re.findall(json_array_pattern, content, re.DOTALL)
    
    for match in matches:
        try:
            tokens = json.loads(match)
            if isinstance(tokens, list):
                logger.debug("从文本中提取 JSON 数组")
                return _clean_tokens(tokens)
        except json.JSONDecodeError:
            continue
    
    # 3. 尝试解析整个内容为 JSON
    try:
        tokens = json.loads(content)
        if isinstance(tokens, list):
            logger.debug("将整个内容解析为 JSON 数组")
            return _clean_tokens(tokens)
    except json.JSONDecodeError:
        pass
    
    # 4. 尝试从纯文本中提取（逗号分隔、换行分隔等）
    # 移除常见的解释性文字
    lines = content.split('\n')
    tokens = []
    for line in lines:
        line = line.strip()
        if not line or line.startswith('#') or line.startswith('//'):
            continue
        
        # 尝试按逗号分割
        if ',' in line:
            parts = [p.strip().strip('"\'[]') for p in line.split(',')]
            tokens.extend(parts)
        else:
            # 整行作为一个 token
            token = line.strip('"\'[]')
            if token:
                tokens.append(token)
    
    if tokens:
        logger.debug("从纯文本中提取 tokens")
        return _clean_tokens(tokens)
    
    # 5. 如果都没有找到，返回空列表
    logger.warning("未找到有效的 token 列表，返回空列表")
    return []


def _clean_tokens(tokens: List[str]) -> List[str]:
    """
    清理 token 列表。
    
    Args:
        tokens: 原始 token 列表
        
    Returns:
        清理后的 token 列表（去重、去空、去除引号等）
    """
    if not tokens:
        return []
    
    cleaned_tokens = []
    seen = set()
    
    for token in tokens:
        if not isinstance(token, str):
            # 如果不是字符串，转换为字符串
            token = str(token)
        
        # 清理 token
        token = token.strip().strip('"\'[]')
        
        # 跳过空字符串和重复项
        if token and token not in seen:
            cleaned_tokens.append(token)
            seen.add(token)
    
    return cleaned_tokens

