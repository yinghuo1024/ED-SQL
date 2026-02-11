"""
FastAPI 依赖：从认证上下文获取当前用户信息。
认证中间件已保证非白名单请求均携带有效 JWT，并设置 request.state.user = {"id": int, "username": str}。
"""
from fastapi import Request


def get_current_user_id(request: Request) -> int:
    """从全局认证上下文中获取当前登录用户 ID，供各接口依赖注入使用。"""
    return request.state.user["id"]


def get_current_user(request: Request) -> dict:
    """从认证上下文中获取当前用户信息（id、username 等），供需要用户名等信息的接口复用。"""
    return request.state.user
