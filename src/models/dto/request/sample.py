"""
样本请求 DTO（Data Transfer Object）
"""
from typing import Optional, Literal
from pydantic import BaseModel, Field


class SampleCreate(BaseModel):
    """创建样本请求 DTO"""
    column_id: int = Field(..., description="所属列ID（列级样本）", gt=0)
    sample_type: Literal["enum", "random"] = Field(..., description="样本类型: enum, random")
    sample_data: str = Field(..., description="样本数据", min_length=1)


class SampleUpdate(BaseModel):
    """更新样本请求 DTO"""
    column_id: Optional[int] = Field(default=None, description="所属列ID（列级样本）", gt=0)
    sample_type: Optional[Literal["enum", "random"]] = Field(default=None, description="样本类型: enum, random")
    sample_data: Optional[str] = Field(default=None, description="样本数据")
