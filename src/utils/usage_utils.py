from typing import Dict, Any, Union, List, MutableSequence

from langchain_core.messages import AIMessage
from langchain_core.messages.base import BaseMessageChunk
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.outputs import LLMResult

from src.graph.state import NL2SQLState
from src.utils.token_counter import count_tokens

_DEFAULT_USAGE = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def _normalize_usage_to_dict(usage: Any) -> Dict[str, int]:
    """
    将 usage 规范化为字典。兼容 tuple（误存）、Pydantic 模型、dict。
    同时兼容 prompt_tokens/completion_tokens 与 input_tokens/output_tokens（如 DashScope）两种命名。
    """
    if usage is None:
        return _DEFAULT_USAGE.copy()
    if isinstance(usage, dict):
        prompt = usage.get("prompt_tokens") or usage.get("input_tokens", 0)
        completion = usage.get("completion_tokens") or usage.get("output_tokens", 0)
        total = usage.get("total_tokens", 0) or (prompt + completion)
        return {
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "total_tokens": total,
        }
    if isinstance(usage, tuple) and len(usage) > 0:
        return _normalize_usage_to_dict(usage[0])
    if hasattr(usage, "model_dump"):
        return _normalize_usage_to_dict(usage.model_dump())
    return _DEFAULT_USAGE.copy()


def get_usage_from_state(state: NL2SQLState) -> Dict[str, int]:
    """
    从 state 中安全取出 usage 并规范化为字典。
    """
    raw = state.get("usage", _DEFAULT_USAGE)
    return _normalize_usage_to_dict(raw)


def usage_for_query_and_schema(
    query: str,
    M_schema_str: str,
    *,
    completion_tokens: int = 0,
    encoding_name: str = "cl100k_base",
    use_estimate_fallback: bool = True,
) -> Dict[str, int]:
    """
    只计算「用户问题 + M_schema」的 token 数，得到 prompt_tokens；
    用于只统计 query 与 schema 的用量（如计费、benchmark）。

    Args:
        query: 用户问题（可用 clarified_query 或 query）。
        M_schema_str: 模式描述字符串。
        completion_tokens: 若需一并上报生成 token 数可传入，否则为 0。
        encoding_name: 传给 count_tokens，None 表示仅用估算。
        use_estimate_fallback: 传给 count_tokens。

    Returns:
        含 prompt_tokens, completion_tokens, total_tokens 的字典。
    """
    combined = f"{query or ''}\n{M_schema_str or ''}"
    prompt_tokens = count_tokens(
        combined,
        encoding_name=encoding_name,
        use_estimate_fallback=use_estimate_fallback,
    )
    total = prompt_tokens + completion_tokens + 3081 + 482 + 4483
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total,
    }


def extract_usage_from_response(response: AIMessage) -> Dict[str, int]:
    """
    从LLM响应中提取usage信息。
    
    Args:
        response: LLM响应对象（AIMessage）
        
    Returns:
        包含prompt_tokens, completion_tokens, total_tokens的字典
    """
    usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    
    # 优先从usage_metadata中获取usage信息（langchain-core的新格式）
    if hasattr(response, "usage_metadata") and response.usage_metadata:
        usage_metadata = response.usage_metadata
        # 支持 input_tokens/output_tokens 格式（langchain-core标准格式）
        if hasattr(usage_metadata, "input_tokens"):
            usage["prompt_tokens"] = usage_metadata.input_tokens or 0
            usage["completion_tokens"] = usage_metadata.output_tokens or 0
            usage["total_tokens"] = usage_metadata.total_tokens or 0
        # 如果是字典格式
        elif isinstance(usage_metadata, dict):
            usage["prompt_tokens"] = usage_metadata.get("input_tokens", usage_metadata.get("prompt_tokens", 0))
            usage["completion_tokens"] = usage_metadata.get("output_tokens", usage_metadata.get("completion_tokens", 0))
            usage["total_tokens"] = usage_metadata.get("total_tokens", 0)
    
    # 如果没有usage_metadata，尝试从response_metadata中获取usage信息
    elif hasattr(response, "response_metadata") and response.response_metadata:
        metadata = response.response_metadata
        # OpenAI格式的usage信息
        if "token_usage" in metadata:
            token_usage = metadata["token_usage"]
            usage["prompt_tokens"] = token_usage.get("prompt_tokens", 0)
            usage["completion_tokens"] = token_usage.get("completion_tokens", 0)
            usage["total_tokens"] = token_usage.get("total_tokens", 0)
        # 直接包含usage字段的情况（含 DashScope 的 input_tokens/output_tokens）
        elif "usage" in metadata:
            usage_info = metadata["usage"]
            if isinstance(usage_info, dict):
                usage["prompt_tokens"] = usage_info.get("prompt_tokens") or usage_info.get("input_tokens", 0)
                usage["completion_tokens"] = usage_info.get("completion_tokens") or usage_info.get("output_tokens", 0)
                usage["total_tokens"] = usage_info.get("total_tokens", 0) or (
                    usage["prompt_tokens"] + usage["completion_tokens"]
                )
            else:
                usage["prompt_tokens"] = getattr(usage_info, "prompt_tokens", None) or getattr(usage_info, "input_tokens", 0) or 0
                usage["completion_tokens"] = getattr(usage_info, "completion_tokens", None) or getattr(usage_info, "output_tokens", 0) or 0
                usage["total_tokens"] = getattr(usage_info, "total_tokens", None) or (usage["prompt_tokens"] + usage["completion_tokens"])
    # 部分实现将 usage 放在 additional_kwargs 中
    if (usage["prompt_tokens"] == 0 and usage["completion_tokens"] == 0) and hasattr(response, "additional_kwargs") and response.additional_kwargs:
        for key in ("usage", "token_usage"):
            if key in response.additional_kwargs:
                extra = _normalize_usage_to_dict(response.additional_kwargs[key])
                if extra["prompt_tokens"] or extra["completion_tokens"]:
                    usage = extra
                    break
    return usage


class UsageCaptureCallback(BaseCallbackHandler):
    """
    在 on_llm_end 时从 llm_result.llm_output 中提取 token usage 并写入 container。
    当 AIMessage 上无 usage_metadata/response_metadata 时，可用此回调作为备用数据源。
    """

    def __init__(self, container: MutableSequence[Dict[str, Any]]):
        self.container = container

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        if not response.llm_output:
            return
        raw = response.llm_output.get("token_usage") or response.llm_output.get("usage")
        if raw is not None:
            self.container.append(raw)


async def ainvoke_llm_with_usage(
    llm: Any,
    messages: List[Any],
) -> tuple[Any, Dict[str, int]]:
    """
    异步流式调用 llm.astream(messages)，聚合所有 chunk 后返回 (response, usage_dict)。
    使用流式调用以兼容 DashScope Qwen3 模型的 enable_thinking 模式。
    优先从 AIMessage 提取 usage；若为全 0 或 response 非 AIMessage（如 with_structured_output）
    则尝试从回调中保存的 llm_output 读取。
    """
    container: List[Dict[str, Any]] = []
    config: Dict[str, Any] = {"callbacks": [UsageCaptureCallback(container)]}

    response: Any = None
    async for chunk in llm.astream(messages, config):
        if isinstance(chunk, BaseMessageChunk):
            # AIMessageChunk 等消息类型支持 + 聚合
            response = chunk if response is None else response + chunk
        else:
            # with_structured_output 输出的 Pydantic 模型等不可聚合类型，取最后一个
            response = chunk

    if response is None:
        return AIMessage(content=""), _DEFAULT_USAGE.copy()

    if isinstance(response, AIMessage):
        usage = extract_usage_from_response(response)
    else:
        usage = _DEFAULT_USAGE.copy()
    if usage["prompt_tokens"] == 0 and usage["completion_tokens"] == 0 and container:
        usage = _normalize_usage_to_dict(container[0])
    return response, usage


def update_usage_in_state(state: NL2SQLState, new_usage: Union[Dict[str, int], Any]) -> Dict[str, int]:
    """
    更新state中的usage信息（累加）。
    兼容 state 中 usage 为 tuple/Pydantic 等误存格式。

    Args:
        state: 当前状态
        new_usage: 新的usage信息（可为 dict 或可规范化格式）

    Returns:
        更新后的usage字典
    """
    current_usage = _normalize_usage_to_dict(state.get("usage"))
    new_usage_dict = _normalize_usage_to_dict(new_usage)
    prompt_tokens = current_usage["prompt_tokens"] + new_usage_dict["prompt_tokens"]
    completion_tokens = current_usage["completion_tokens"] + new_usage_dict["completion_tokens"]
    total_tokens = prompt_tokens + completion_tokens
    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
    }