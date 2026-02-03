"""
列信息实体模型（Domain Object）
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Boolean, Column as SAColumn, Text, ForeignKey


class Column(SQLModel, table=True):
    """列信息实体"""
    __tablename__ = "columns"
    
    id: Optional[int] = Field(default=None, primary_key=True, description="列ID")
    table_id: int = Field(foreign_key="tables.id", description="所属数据源ID")
    name: str = Field(max_length=255, description="列名")
    name_cn: Optional[str] = Field(default=None, max_length=255, description="列中文名")
    data_type: str = Field(max_length=100, description="数据类型")
    is_nullable: Optional[bool] = Field(default=None, sa_column=SAColumn(Boolean), description="是否可为空")
    is_primary_key: Optional[bool] = Field(default=None, sa_column=SAColumn(Boolean), description="是否为主键")
    is_foreign_key: Optional[bool] = Field(default=None, sa_column=SAColumn(Boolean), description="是否为外键")
    default_value: Optional[str] = Field(default=None, sa_column=SAColumn(Text), description="默认值")
    comment: Optional[str] = Field(default=None, sa_column=SAColumn(Text), description="列注释/说明")
    position: Optional[int] = Field(default=None, description="列位置顺序")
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
