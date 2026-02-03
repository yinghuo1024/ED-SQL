"""
Response DTO 模块
响应数据传输对象
"""
from .common import (
    GeneralResponse,
    OpenAIResponse,
    OpenAIChoice,
    OpenAIMessage,
    OpenAIUsage,
    OpenAIToolCall,
    OpenAIFunctionCall,
)
from .openai_adapter import message_to_openai_response, messages_to_openai_response

__all__ = [
    "GeneralResponse",
    "OpenAIResponse",
    "OpenAIChoice",
    "OpenAIMessage",
    "OpenAIUsage",
    "OpenAIToolCall",
    "OpenAIFunctionCall",
    "message_to_openai_response",
    "messages_to_openai_response",
]
