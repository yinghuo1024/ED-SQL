"""
聊天会话实体模型（Domain Object）
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Column as SAColumn


class ChatSession(SQLModel, table=True):
    """聊天会话实体"""
    __tablename__ = "chat_session"
    
    id: str = Field(primary_key=True, max_length=36, description="会话ID（UUID）")
    title: str = Field(default="新对话", max_length=255, description="会话标题")
    status: str = Field(default="active", max_length=50, description="状态：active-活跃，archived-归档，deleted-已删除")
    is_pinned: int = Field(default=0, description="是否置顶：0-否，1-是")
    user_id: Optional[int] = Field(default=None, description="用户ID（关联 user 表，用于多租户隔离）")
    datasource_id: Optional[int] = Field(default=None, description="绑定数据源ID（该会话下的 NL2SQL 均针对此数据源）")
    create_time: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now),
        description="创建时间"
    )
    update_time: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now, onupdate=datetime.now),
        description="更新时间"
    )
