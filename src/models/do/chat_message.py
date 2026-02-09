"""
聊天消息实体模型（Domain Object）
"""
from datetime import datetime
from typing import Optional, Dict, Any
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Column as SAColumn, Text
from sqlalchemy.types import JSON


class ChatMessage(SQLModel, table=True):
    """聊天消息实体"""
    __tablename__ = "chat_message"
    
    id: Optional[int] = Field(default=None, primary_key=True, description="消息ID")
    session_id: str = Field(max_length=36, description="会话ID")
    role: str = Field(max_length=20, description="角色：user-用户，assistant-助手，system-系统")
    content: str = Field(sa_column=SAColumn(Text), description="消息内容")
    message_type: str = Field(default="text", max_length=50, description="消息类型：text-文本，sql-SQL查询，result-查询结果，error-错误")
    message_metadata: Optional[Dict[str, Any]] = Field(default=None, sa_column=SAColumn("metadata", JSON), description="元数据（JSON格式）")
    create_time: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now),
        description="创建时间"
    )
