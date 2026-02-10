"""
用户请求 DTO（Data Transfer Object）
"""
from typing import Optional
from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    """创建用户请求 DTO"""
    username: str = Field(..., max_length=64, description="用户名")
    email: Optional[str] = Field(None, max_length=255, description="邮箱")
    password: Optional[str] = Field(None, min_length=1, description="明文密码（若提供则哈希后存储，与 password_hash 二选一）")
    password_hash: Optional[str] = Field(None, max_length=255, description="密码哈希（与 password 二选一）")
    status: str = Field(default="active", max_length=50, description="状态：active-正常，inactive-禁用")


class UserLogin(BaseModel):
    """用户登录请求 DTO"""
    username: str = Field(..., max_length=64, description="用户名")
    password: str = Field(..., min_length=1, description="明文密码")


class UserUpdate(BaseModel):
    """更新用户请求 DTO"""
    username: Optional[str] = Field(None, max_length=64, description="用户名")
    email: Optional[str] = Field(None, max_length=255, description="邮箱")
    password: Optional[str] = Field(None, min_length=1, description="新明文密码（若提供则哈希后更新）")
    password_hash: Optional[str] = Field(None, max_length=255, description="密码哈希")
    status: Optional[str] = Field(None, max_length=50, description="状态")
