"""
聊天消息请求 DTO（Data Transfer Object）
"""
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field


class ChatMessageCreate(BaseModel):
    """创建聊天消息请求 DTO"""
    session_id: str = Field(..., max_length=36, description="会话ID")
    role: str = Field(..., max_length=20, description="角色：user-用户，assistant-助手，system-系统")
    content: str = Field(..., description="消息内容")
    message_type: str = Field(default="text", max_length=50, description="消息类型：text-文本，sql-SQL查询，result-查询结果，error-错误")
    message_metadata: Optional[Dict[str, Any]] = Field(default=None, description="元数据（JSON格式）")


class ChatMessageUpdate(BaseModel):
    """更新聊天消息请求 DTO"""
    role: Optional[str] = Field(default=None, max_length=20, description="角色")
    content: Optional[str] = Field(default=None, description="消息内容")
    message_type: Optional[str] = Field(default=None, max_length=50, description="消息类型")
    message_metadata: Optional[Dict[str, Any]] = Field(default=None, description="元数据（JSON格式）")
