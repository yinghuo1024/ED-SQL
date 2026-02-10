"""
记忆请求 DTO（Data Transfer Object）
"""
from typing import Optional, Any
from pydantic import BaseModel, Field


class MemoryCreate(BaseModel):
    """创建记忆请求 DTO（记忆与用户绑定，user_id 由服务端从登录上下文获取，请求体可不传）"""
    user_id: Optional[int] = Field(None, description="用户ID（可选，不传时由服务端从登录上下文填充）")
    session_id: Optional[str] = Field(None, max_length=36, description="来源会话ID（可选）")
    memory_type: str = Field(..., max_length=50, description="记忆类型：fact/preference/summary/schema")
    content: str = Field(..., description="记忆内容")
    metadata: Optional[Any] = Field(None, description="元数据（JSON）")


class MemoryUpdate(BaseModel):
    """更新记忆请求 DTO"""
    user_id: Optional[int] = Field(None, description="用户ID（可选）")
    session_id: Optional[str] = Field(None, max_length=36, description="来源会话ID（可选）")
    memory_type: Optional[str] = Field(None, max_length=50, description="记忆类型")
    content: Optional[str] = Field(None, description="记忆内容")
    metadata: Optional[Any] = Field(None, description="元数据（JSON）")
