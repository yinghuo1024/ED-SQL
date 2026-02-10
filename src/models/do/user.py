"""
用户实体模型（Domain Object）
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Column as SAColumn


class User(SQLModel, table=True):
    """用户实体"""
    __tablename__ = "user"

    id: Optional[int] = Field(default=None, primary_key=True, description="用户ID")
    username: str = Field(..., max_length=64, description="用户名")
    email: Optional[str] = Field(default=None, max_length=255, description="邮箱")
    password_hash: Optional[str] = Field(default=None, max_length=255, description="密码哈希")
    status: str = Field(default="active", max_length=50, description="状态：active-正常，inactive-禁用")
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
