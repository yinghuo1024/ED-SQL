"""
表信息请求 DTO（Data Transfer Object）
"""
from typing import Optional
from pydantic import BaseModel, Field


class TableCreate(BaseModel):
    """创建表信息请求 DTO"""
    data_source_id: int = Field(..., description="所属数据源ID")
    name: str = Field(max_length=255, description="表名")
    name_cn: Optional[str] = Field(default=None, max_length=255, description="表中文名")
    table_schema: Optional[str] = Field(default=None, max_length=255, description="表所属schema")
    comment: Optional[str] = Field(default=None, description="表注释/说明")
    row_count: Optional[int] = Field(default=None, description="行数（可选，用于统计）")


class TableUpdate(BaseModel):
    """更新表信息请求 DTO"""
    data_source_id: Optional[int] = Field(default=None)
    name: Optional[str] = Field(default=None, max_length=255)
    name_cn: Optional[str] = Field(default=None, max_length=255)
    table_schema: Optional[str] = Field(default=None, max_length=255, alias="schema")
    comment: Optional[str] = Field(default=None)
    row_count: Optional[int] = Field(default=None)
