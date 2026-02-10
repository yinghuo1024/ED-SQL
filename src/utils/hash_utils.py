"""
哈希工具函数
"""
import hashlib

# 密码哈希使用的盐（可配置为环境变量以增强安全）
PASSWORD_SALT = "ed-sql-user-password-salt"


def hash_password(plain_password: str) -> str:
    """
    对明文密码进行哈希，用于存储或校验。
    使用 SHA256(盐 + 明文)，与 verify_password 配套使用。
    """
    return hashlib.sha256((PASSWORD_SALT + plain_password).encode()).hexdigest()


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    """校验明文密码与存储的哈希是否一致。"""
    if not password_hash:
        return False
    return hash_password(plain_password) == password_hash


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
