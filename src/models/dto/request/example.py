"""
示例请求 DTO（Data Transfer Object）
"""
from typing import Optional
from pydantic import BaseModel, Field


class ExampleCreate(BaseModel):
    """创建示例请求 DTO"""
    database_name: str = Field(max_length=255, description="数据库名称")
    query: str = Field(..., description="查询语句")
    sql: str = Field(..., description="SQL语句")


class ExampleUpdate(BaseModel):
    """更新示例请求 DTO"""
    database_name: Optional[str] = Field(default=None, max_length=255)
    query: Optional[str] = Field(default=None)
    sql: Optional[str] = Field(default=None)
