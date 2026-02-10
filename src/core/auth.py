"""
JWT 认证：创建与校验 token，供全局认证中间件和登录接口使用。
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import jwt
from src.core.loader import get_int_env, get_str_env

# 环境变量：密钥（必填，生产环境务必设置）、过期时间（秒，默认 7 天）
AUTH_SECRET = get_str_env("AUTH_SECRET", "")
AUTH_EXPIRE_SECONDS = get_int_env("AUTH_EXPIRE_SECONDS", 7 * 24 * 3600)
JWT_ALGORITHM = "HS256"


def create_token(user_id: int, username: str) -> str:
    """
    为已登录用户生成 JWT。
    payload 包含 sub（user_id）、username、exp、iat。
    """
    if not AUTH_SECRET:
        raise ValueError("AUTH_SECRET 未配置，无法签发 JWT")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "username": username,
        "iat": now,
        "exp": now + timedelta(seconds=AUTH_EXPIRE_SECONDS),
    }
    return jwt.encode(payload, AUTH_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> Optional[dict[str, Any]]:
    """
    校验并解码 JWT，成功返回 payload（含 sub、username），失败返回 None。
    """
    if not AUTH_SECRET or not token:
        return None
    try:
        payload = jwt.decode(token, AUTH_SECRET, algorithms=[JWT_ALGORITHM])
        if not isinstance(payload.get("sub"), (int, float)):
            return None
        return payload
    except jwt.PyJWTError:
        return None
