"""
LangChain/LangGraph 消息到 OpenAI Chat Completions 范式的转换适配器

用于将非 LLM 生成的消息（如 ToolMessage、自定义节点输出等）封装为 OpenAI 响应格式，
便于对外提供兼容 OpenAI API 的接口。
"""
import json
import time
import uuid
from typing import Any

from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

from .common import (
    OpenAIChoice,
    OpenAIFunctionCall,
    OpenAIMessage,
    OpenAIResponse,
    OpenAIToolCall,
    OpenAIToolCallFunction,
    OpenAIUsage,
)


def _extract_content(message: BaseMessage) -> str | None:
    """从消息中提取字符串形式的 content。"""
    content = getattr(message, "content", None)
    if content is None:
        return None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        # 处理多模态 content（如 vision）
        parts = []
        for item in content:
            if isinstance(item, dict):
                if item.get("type") == "text":
                    parts.append(item.get("text", ""))
                else:
                    parts.append(json.dumps(item, ensure_ascii=False))
            else:
                parts.append(str(item))
        return "\n".join(parts) if parts else None
    return str(content)


def _langchain_tool_calls_to_openai(tool_calls: list[dict[str, Any]]) -> list[OpenAIToolCall]:
    """将 LangChain 的 tool_calls 转为 OpenAI 格式。"""
    result = []
    for tc in tool_calls or []:
        name = tc.get("name") or ""
        args = tc.get("args")
        if isinstance(args, dict):
            args_str = json.dumps(args, ensure_ascii=False)
        elif isinstance(args, str):
            args_str = args
        else:
            args_str = str(args) if args else "{}"
        result.append(
            OpenAIToolCall(
                id=tc.get("id") or str(uuid.uuid4()),
                type=tc.get("type", "function"),
                function=OpenAIToolCallFunction(name=name, arguments=args_str),
            )
        )
    return result


def _get_usage_from_message(message: BaseMessage) -> OpenAIUsage:
    """从 LangChain 消息的 usage_metadata 提取 Usage，若无则返回零值。"""
    usage_meta = getattr(message, "usage_metadata", None)
    if usage_meta:
        input_tokens = getattr(usage_meta, "input_tokens", None) or 0
        output_tokens = getattr(usage_meta, "output_tokens", None) or 0
        total = getattr(usage_meta, "total_tokens", None) or (input_tokens + output_tokens)
        return OpenAIUsage(
            prompt_tokens=input_tokens,
            completion_tokens=output_tokens,
            total_tokens=total,
        )
    return OpenAIUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)


def _get_finish_reason(message: BaseMessage) -> str:
    """从消息中获取 finish_reason。"""
    meta = getattr(message, "response_metadata", None) or {}
    reason = meta.get("finish_reason") or meta.get("finish_reason_parameter")
    if reason:
        return str(reason)
    tool_calls = getattr(message, "tool_calls", None) or []
    if tool_calls:
        return "tool_calls"
    return "stop"


def message_to_openai_response(
    message: BaseMessage,
    *,
    response_id: str | None = None,
    model: str = "gpt-4",
    created: int | None = None,
) -> OpenAIResponse:
    """
    将 LangChain/LangGraph 消息封装为 OpenAI Chat Completions 范式响应。

    支持的消息类型：
    - AIMessage / AIMessageChunk：完整转换，含 tool_calls、usage_metadata
    - ToolMessage：作为 assistant 消息，content 为工具执行结果
    - HumanMessage / SystemMessage：作为 assistant 消息，content 为原文（用于自定义节点输出）

    Args:
        message: LangChain 消息对象
        response_id: 响应 ID，默认自动生成
        model: 模型标识，用于响应头
        created: 创建时间戳，默认当前时间

    Returns:
        OpenAIResponse 实例，可直接 JSON 序列化后返回给客户端
    """
    content = _extract_content(message)
    role = "assistant"  # Chat Completion 的 choices[].message 标准角色

    # 按消息类型补充字段
    tool_calls: list[OpenAIToolCall] | None = None
    function_call: OpenAIFunctionCall | None = None
    finish_reason = "stop"

    if isinstance(message, (AIMessage, AIMessageChunk)):
        role = "assistant"
        raw_tool_calls = getattr(message, "tool_calls", None) or []
        if raw_tool_calls:
            tool_calls = _langchain_tool_calls_to_openai(raw_tool_calls)
            finish_reason = _get_finish_reason(message)
        else:
            finish_reason = _get_finish_reason(message)
        usage = _get_usage_from_message(message)
    elif isinstance(message, ToolMessage):
        role = "assistant"
        # 工具结果作为 assistant 的 content 呈现
        if content is None:
            content = ""
        usage = OpenAIUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        finish_reason = "stop"
    elif isinstance(message, HumanMessage):
        role = "user"
        usage = OpenAIUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        finish_reason = "stop"
    elif isinstance(message, SystemMessage):
        role = "system"
        usage = OpenAIUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        finish_reason = "stop"
    else:
        usage = OpenAIUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0)
        finish_reason = "stop"

    openai_message = OpenAIMessage(
        role=role,
        content=content,
        tool_calls=tool_calls,
        function_call=function_call,
    )

    return OpenAIResponse(
        id=response_id or f"chatcmpl-{uuid.uuid4().hex[:24]}",
        object="chat.completion",
        created=created or int(time.time()),
        model=model,
        choices=[
            OpenAIChoice(
                index=0,
                message=openai_message,
                finish_reason=finish_reason,
            )
        ],
        usage=usage,
    )


def messages_to_openai_response(
    messages: list[BaseMessage],
    *,
    response_id: str | None = None,
    model: str = "gpt-4",
    created: int | None = None,
    choice_index: int = 0,
) -> OpenAIResponse:
    """
    将多条消息合并为单个 OpenAI 响应。

    取最后一条可展示的 assistant 风格消息作为主 choice，并累加 usage。
    若无 AIMessage，则取最后一条消息进行封装。

    Args:
        messages: LangChain 消息列表
        response_id: 响应 ID
        model: 模型标识
        created: 创建时间戳
        choice_index: choices 中的索引

    Returns:
        OpenAIResponse 实例
    """
    if not messages:
        return OpenAIResponse(
            id=response_id or f"chatcmpl-{uuid.uuid4().hex[:24]}",
            object="chat.completion",
            created=created or int(time.time()),
            model=model,
            choices=[
                OpenAIChoice(
                    index=0,
                    message=OpenAIMessage(role="assistant", content=""),
                    finish_reason="stop",
                )
            ],
            usage=OpenAIUsage(prompt_tokens=0, completion_tokens=0, total_tokens=0),
        )

    # 优先使用最后一条 AIMessage，否则使用最后一条
    last_ai = None
    for m in reversed(messages):
        if isinstance(m, (AIMessage, AIMessageChunk)):
            last_ai = m
            break

    primary = last_ai or messages[-1]
    resp = message_to_openai_response(
        primary,
        response_id=response_id,
        model=model,
        created=created,
    )

    # 累加 usage
    total_prompt = 0
    total_completion = 0
    for m in messages:
        u = _get_usage_from_message(m)
        total_prompt += u.prompt_tokens
        total_completion += u.completion_tokens
    resp.usage = OpenAIUsage(
        prompt_tokens=total_prompt,
        completion_tokens=total_completion,
        total_tokens=total_prompt + total_completion,
    )

    if choice_index != 0:
        resp.choices[0].index = choice_index

    return resp
