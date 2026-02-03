"""
列信息请求 DTO（Data Transfer Object）
"""
from typing import Optional
from pydantic import BaseModel, Field


class ColumnCreate(BaseModel):
    """创建列信息请求 DTO"""
    table_id: int = Field(..., description="所属数据源ID")
    name: str = Field(max_length=255, description="列名")
    name_cn: Optional[str] = Field(default=None, max_length=255, description="列中文名")
    data_type: Optional[str] = Field(default="text", max_length=100, description="数据类型")
    is_nullable: Optional[bool] = Field(default=True, description="是否可为空")
    is_primary_key: Optional[bool] = Field(default=False, description="是否为主键")
    is_foreign_key: Optional[bool] = Field(default=False, description="是否为外键")
    default_value: Optional[str] = Field(default=None, description="默认值")
    comment: Optional[str] = Field(default=None, description="列注释/说明")
    position: Optional[int] = Field(default=None, description="列位置顺序")


class ColumnUpdate(BaseModel):
    """更新列信息请求 DTO"""
    table_id: Optional[int] = Field(default=None)
    name: Optional[str] = Field(default=None, max_length=255)
    name_cn: Optional[str] = Field(default=None, max_length=255)
    data_type: Optional[str] = Field(default=None, max_length=100)
    is_nullable: Optional[bool] = Field(default=None)
    is_primary_key: Optional[bool] = Field(default=None)
    is_foreign_key: Optional[bool] = Field(default=None)
    default_value: Optional[str] = Field(default=None)
    comment: Optional[str] = Field(default=None)
    position: Optional[int] = Field(default=None)
