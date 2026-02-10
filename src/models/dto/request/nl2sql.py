"""
    NL2SQL 请求模型
"""

from pydantic import BaseModel, Field
from typing import Optional

class Nl2SqlRequest(BaseModel):
    query: str = Field(..., description="自然语言查询")
    datasource_id: int = Field(..., description="数据源ID")
    thread_id: Optional[str] = Field(None, description="会话ID，不传则服务端自动生成")
    user_id: Optional[int] = Field(None, description="用户ID，传入则会话与消息与该用户绑定")

class Nl2SqlResponse(BaseModel):
    success: bool = Field(..., description="是否成功")
    sql: Optional[str] = Field(default=None, description="SQL")
    answer: Optional[str] = Field(default=None, description="回答")
    error: Optional[str] = Field(default=None, description="错误信息")

class ReportRequest(BaseModel):
    query: str = Field(..., description="The query to be executed")
    database_name: str = Field(..., description="数据库名")
    enforce_report: bool = Field(default=False, description="是否开启报告模式")
    id: str = Field(..., description="问题ID")