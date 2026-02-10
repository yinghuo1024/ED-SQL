"""
全局认证中间件：除白名单外，所有请求必须先携带有效 JWT，否则返回 401。
"""
import logging
from typing import Callable, Set, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from src.core.auth import decode_token

logger = logging.getLogger(__name__)

# (path 或 path_prefix, method 或 None 表示任意) 白名单：无需认证即可访问
_AUTH_WHITELIST: Set[Tuple[str, str | None]] = {
    ("/health", None),
    ("/docs", None),
    ("/redoc", None),
    ("/openapi.json", None),
    ("/api/user/login", "POST"),
    ("/api/user", "POST"),  # 注册
}


def _is_whitelisted(path: str, method: str) -> bool:
    """判断 (path, method) 是否在白名单内。"""
    path = path.rstrip("/") or "/"
    for allowed_path, allowed_method in _AUTH_WHITELIST:
        allowed_path = allowed_path.rstrip("/") or "/"
        if path == allowed_path or path.startswith(allowed_path + "/"):
            if allowed_method is None or allowed_method.upper() == method.upper():
                return True
    return False


def _get_bearer_token(request: Request) -> str | None:
    """从 Authorization: Bearer <token> 或 header 中取出 token。"""
    auth = request.headers.get("Authorization")
    if not auth or not auth.startswith("Bearer "):
        return None
    return auth[7:].strip() or None


class GlobalAuthMiddleware(BaseHTTPMiddleware):
    """
    全局认证：非白名单请求必须携带有效 JWT，否则返回 401。
    校验通过后设置 request.state.user = {"id": int, "username": str}。
    """

    async def dispatch(self, request: Request, call_next: Callable):
        if request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path
        method = request.method
        if _is_whitelisted(path, method):
            return await call_next(request)

        token = _get_bearer_token(request)
        payload = decode_token(token) if token else None
        if not payload:
            return JSONResponse(
                status_code=401,
                content={
                    "success": False,
                    "message": "未登录或登录已过期，请先登录",
                    "data": None,
                },
            )

        try:
            user_id = int(payload["sub"])
        except (KeyError, TypeError, ValueError):
            return JSONResponse(
                status_code=401,
                content={
                    "success": False,
                    "message": "无效的登录凭证",
                    "data": None,
                },
            )
        username = payload.get("username") or ""

        request.state.user = {"id": user_id, "username": username}
        return await call_next(request)
