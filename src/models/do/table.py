"""
表信息实体模型（Domain Object）
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Column as SAColumn, Text, String


class Table(SQLModel, table=True):
    """表信息实体"""
    __tablename__ = "tables"
    
    id: Optional[int] = Field(default=None, primary_key=True, description="表ID")
    data_source_id: int = Field(foreign_key="datasource.id", description="所属数据源ID")
    name: str = Field(max_length=255, description="表名")
    name_cn: Optional[str] = Field(default=None, max_length=255, description="表中文名")
    table_schema: Optional[str] = Field(default=None, max_length=255, sa_column=SAColumn("schema", String(255)), description="表所属schema")
    comment: Optional[str] = Field(default=None, sa_column=SAColumn(Text), description="表注释/说明")
    row_count: Optional[int] = Field(default=None, description="行数（可选，用于统计）")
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
