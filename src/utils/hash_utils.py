"""
哈希工具函数
"""
import hashlib


def hash_uri(uri: str) -> str:
    """
    对 URI 进行哈希处理，避免在缓存键中暴露敏感信息
    
    Args:
        uri: 数据库连接 URI 或其他需要哈希的 URI
        
    Returns:
        URI 的哈希值（16位十六进制字符串）
        
    Example:
        >>> hash_uri("postgresql://user:password@localhost:5432/dbname")
        'a1b2c3d4e5f6g7h8'
    """
    return hashlib.sha256(uri.encode()).hexdigest()[:16]
