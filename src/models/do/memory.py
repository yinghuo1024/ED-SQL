"""
记忆实体模型（Domain Object）
"""
from datetime import datetime
from typing import Optional, Dict, Any
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Column as SAColumn
from sqlalchemy.types import JSON


class Memory(SQLModel, table=True):
    """记忆实体"""
    __tablename__ = "memory"

    id: Optional[int] = Field(default=None, primary_key=True, description="记忆ID")
    user_id: int = Field(..., description="用户ID（关联 user 表）")
    session_id: Optional[str] = Field(default=None, max_length=36, description="来源会话ID（可选）")
    memory_type: str = Field(..., max_length=50, description="记忆类型：fact/preference/summary/schema")
    content: str = Field(..., description="记忆内容")
    memory_metadata: Optional[Dict[str, Any]] = Field(
        default=None,
        sa_column=SAColumn("metadata", JSON, nullable=True),
        description="元数据（JSON）",
    )
    create_time: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now),
        description="创建时间",
    )
    update_time: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now, onupdate=datetime.now),
        description="更新时间",
    )
