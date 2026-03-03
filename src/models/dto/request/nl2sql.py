"""
    NL2SQL 请求模型
"""

from pydantic import BaseModel, Field
from typing import Optional

class Nl2SqlRequest(BaseModel):
    query: str = Field(..., description="自然语言查询")
    domain_knowledge: str = Field(..., description="领域知识")
    datasource_id: int = Field(..., description="数据源ID")
    thread_id: Optional[str] = Field(None, description="会话ID，不传则服务端自动生成")
    return_state_only: bool = Field(False, description="为 true 时仅返回序列化后的 graph state，不做 NL2SQLResult 封装（仅非流式接口生效）")
    enable_clarification: bool = Field(True, description="是否启用意图澄清。启用后 coordinator 会分析意图并在不明确时向用户提问")

class Nl2SqlResponse(BaseModel):
    success: bool = Field(..., description="是否成功")
    sql: Optional[str] = Field(default=None, description="SQL")
    answer: Optional[str] = Field(default=None, description="回答")
    error: Optional[str] = Field(default=None, description="错误信息")