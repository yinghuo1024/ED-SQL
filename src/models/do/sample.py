"""
样本实体模型（Domain Object）
"""
import uuid
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Column as SAColumn, Text


class Sample(SQLModel, table=True):
    """样本实体"""
    __tablename__ = "samples"
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()), primary_key=True, description="样本ID（UUID字符串）")
    column_id: Optional[int] = Field(default=None, foreign_key="columns.id", description="所属列ID（列级样本）")
    sample_type: str = Field(max_length=50, description="样本类型: enum, random")
    sample_data: str = Field(sa_column=SAColumn(Text), description="样本数据")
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
