"""
示例实体模型（Domain Object）
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Column as SAColumn, Text


class Example(SQLModel, table=True):
    """示例实体"""
    __tablename__ = "examples"
    
    id: Optional[int] = Field(default=None, primary_key=True, description="示例ID")
    database_name: str = Field(max_length=255, description="数据库名称")
    query: str = Field(sa_column=SAColumn(Text), description="查询语句")
    sql: str = Field(sa_column=SAColumn(Text), description="SQL语句")
    created_at: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now),
        description="创建时间"
    )
    updated_at: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now, onupdate=datetime.now),
        description="更新时间"
    )
