"""
聊天会话请求 DTO（Data Transfer Object）
"""
from typing import Optional
from pydantic import BaseModel, Field


class ChatSessionCreate(BaseModel):
    """创建聊天会话请求 DTO（会话与用户绑定，user_id 由服务端从登录上下文获取，请求体可不传）"""
    id: Optional[str] = Field(None, max_length=36, description="会话ID（UUID），不传则服务端自动生成")
    title: str = Field(default="新对话", max_length=255, description="会话标题")
    status: str = Field(default="active", max_length=50, description="状态：active-活跃，archived-归档，deleted-已删除")
    is_pinned: int = Field(default=0, description="是否置顶：0-否，1-是")
    user_id: Optional[int] = Field(default=None, description="用户ID（可选，不传时由服务端从登录上下文填充）")
    datasource_id: Optional[int] = Field(default=None, description="绑定数据源ID（该会话下的 NL2SQL 均针对此数据源）")


class ChatSessionUpdate(BaseModel):
    """更新聊天会话请求 DTO"""
    title: Optional[str] = Field(default=None, max_length=255, description="会话标题")
    status: Optional[str] = Field(default=None, max_length=50, description="状态")
    is_pinned: Optional[int] = Field(default=None, description="是否置顶")
    user_id: Optional[int] = Field(default=None, description="用户ID")
    datasource_id: Optional[int] = Field(default=None, description="绑定数据源ID")
