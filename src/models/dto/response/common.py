"""
通用响应 DTO（Data Transfer Object）
"""
from typing import Optional, Any
from pydantic import BaseModel, Field


class GeneralResponse(BaseModel):
    """通用响应 DTO"""
    success: bool = Field(..., description="操作是否成功")
    message: str = Field(..., description="响应消息")
    data: Optional[Any] = Field(None, description="响应数据")
    error_details: Optional[str] = Field(None, description="错误详情（如果存在）")


# ---- OpenAI Chat Completions API 响应范式 ----
# 参考: https://platform.openai.com/docs/api-reference/chat/object


class OpenAIPromptTokensDetails(BaseModel):
    """Prompt tokens 明细"""
    cached_tokens: int = Field(0, description="缓存的 token 数")
    audio_tokens: int = Field(0, description="音频 token 数")


class OpenAICompletionTokensDetails(BaseModel):
    """Completion tokens 明细"""
    reasoning_tokens: int = Field(0, description="推理 token 数")
    audio_tokens: int = Field(0, description="音频 token 数")
    accepted_prediction_tokens: int = Field(0, description="接受的预测 token 数")
    rejected_prediction_tokens: int = Field(0, description="拒绝的预测 token 数")


class OpenAIUsage(BaseModel):
    """OpenAI Token 使用统计"""
    prompt_tokens: int = Field(..., description="输入 token 数")
    completion_tokens: int = Field(..., description="输出 token 数")
    total_tokens: int = Field(..., description="总 token 数")
    prompt_tokens_details: Optional[OpenAIPromptTokensDetails] = Field(
        None, description="输入 token 明细"
    )
    completion_tokens_details: Optional[OpenAICompletionTokensDetails] = Field(
        None, description="输出 token 明细"
    )


class OpenAIFunctionCall(BaseModel):
    """OpenAI 函数调用（已弃用，建议使用 tool_calls）"""
    name: str = Field(..., description="函数名称")
    arguments: str = Field(..., description="函数参数 JSON 字符串")


class OpenAIToolCallFunction(BaseModel):
    """Tool call 中的 function 部分"""
    name: str = Field(..., description="工具/函数名称")
    arguments: str = Field(..., description="参数 JSON 字符串")


class OpenAIToolCall(BaseModel):
    """OpenAI 工具调用"""
    id: str = Field(..., description="工具调用 ID")
    type: str = Field("function", description="类型，通常为 function")
    function: OpenAIToolCallFunction = Field(..., description="函数调用详情")


class OpenAIMessage(BaseModel):
    """OpenAI 消息 DTO"""
    role: str = Field(..., description="角色: system/user/assistant")
    content: Optional[str] = Field(None, description="消息文本内容")
    refusal: Optional[str] = Field(None, description="拒绝回复说明（安全过滤时）")
    annotations: Optional[list[Any]] = Field(default_factory=list, description="标注列表")
    tool_calls: Optional[list[OpenAIToolCall]] = Field(None, description="工具调用列表")
    function_call: Optional[OpenAIFunctionCall] = Field(
        None, description="函数调用（已弃用）"
    )


class OpenAIChoice(BaseModel):
    """OpenAI 选择 DTO"""
    index: int = Field(..., description="响应索引")
    message: OpenAIMessage = Field(..., description="响应消息")
    finish_reason: str = Field(
        ...,
        description="完成原因: stop/length/content_filter/tool_calls/null",
    )


class OpenAIResponse(BaseModel):
    """OpenAI Chat Completions 响应 DTO"""
    id: str = Field(..., description="响应唯一 ID")
    object: str = Field("chat.completion", description="对象类型")
    created: int = Field(..., description="创建时间戳（Unix 秒）")
    model: str = Field(..., description="使用的模型 ID")
    choices: list[OpenAIChoice] = Field(..., description="生成的候选回复列表")
    usage: OpenAIUsage = Field(..., description="Token 使用统计")