"""
数据源请求 DTO（Data Transfer Object）
"""
from typing import Optional
from pydantic import BaseModel, Field


class DataSourceCreate(BaseModel):
    """创建数据源请求 DTO"""
    name: str = Field(max_length=255, description="数据源名称")
    type: str = Field(default="mysql", max_length=50, description="数据源类型：mysql, postgresql, sqlite")
    host: str = Field(default="127.0.0.1", max_length=255, description="主机地址（SQLite 可忽略）")
    port: int = Field(default=3306, description="端口号（SQLite 可忽略）")
    database_name: str = Field(max_length=255, description="数据库名称；SQLite 时为数据库文件路径，如 ./data.db 或 /path/to.db")
    username: str = Field(default="root", max_length=255, description="用户名")
    password: str = Field(default="123456", max_length=255, description="密码（加密存储）")
    connection_url: Optional[str] = Field(default=None, max_length=1000, description="完整连接URL")
    status: str = Field(default="active", max_length=50, description="状态：active-启用，inactive-禁用")
    test_status: str = Field(default="unknown", max_length=50, description="连接测试状态：success-成功，failed-失败，unknown-未知")
    description: Optional[str] = Field(default=None, description="描述")
    user_id: Optional[int] = Field(default=None, description="所属用户ID（API 创建时必填，关联 user 表）")
    creator_id: Optional[int] = Field(default=None, description="创建者ID")


class DataSourceUpdate(BaseModel):
    """更新数据源请求 DTO"""
    name: Optional[str] = Field(default=None, max_length=255)
    type: Optional[str] = Field(default=None, max_length=50)
    host: Optional[str] = Field(default=None, max_length=255)
    port: Optional[int] = Field(default=None)
    database_name: Optional[str] = Field(default=None, max_length=255)
    username: Optional[str] = Field(default=None, max_length=255)
    password: Optional[str] = Field(default=None, max_length=255)
    connection_url: Optional[str] = Field(default=None, max_length=1000)
    status: Optional[str] = Field(default=None, max_length=50)
    test_status: Optional[str] = Field(default=None, max_length=50)
    description: Optional[str] = Field(default=None)
    user_id: Optional[int] = Field(default=None, description="所属用户ID")
    creator_id: Optional[int] = Field(default=None)
