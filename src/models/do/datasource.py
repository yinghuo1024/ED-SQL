"""
数据源实体模型（Domain Object）
"""
from datetime import datetime
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import DateTime, Column as SAColumn, Text


class DataSource(SQLModel, table=True):
    """数据源实体"""
    __tablename__ = "datasource"
    
    id: Optional[int] = Field(default=None, primary_key=True, description="数据源ID")
    name: str = Field(max_length=255, description="数据源名称")
    type: str = Field(max_length=50, description="数据源类型：mysql, postgresql, sqlite")
    host: str = Field(max_length=255, description="主机地址")
    port: int = Field(description="端口号")
    database_name: str = Field(max_length=255, description="数据库名称")
    username: str = Field(max_length=255, description="用户名")
    password: str = Field(max_length=255, description="密码（加密存储）")
    connection_url: Optional[str] = Field(default=None, max_length=1000, description="完整连接URL")
    status: str = Field(default="active", max_length=50, description="状态：active-启用，inactive-禁用")
    test_status: str = Field(default="unknown", max_length=50, description="连接测试状态：success-成功，failed-失败，unknown-未知")
    description: Optional[str] = Field(default=None, sa_column=SAColumn(Text), description="描述")
    user_id: Optional[int] = Field(default=None, description="所属用户ID（关联 user 表，用于多租户隔离）")
    creator_id: Optional[int] = Field(default=None, description="创建者ID")
    create_time: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now),
        description="创建时间"
    )
    update_time: Optional[datetime] = Field(
        default_factory=datetime.now,
        sa_column=SAColumn(DateTime, default=datetime.now, onupdate=datetime.now),
        description="更新时间"
    )
