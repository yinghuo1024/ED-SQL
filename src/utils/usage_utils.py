from typing import Dict, Any, Union

from langchain_core.messages import AIMessage

from src.graph.state import NL2SQLState

_DEFAULT_USAGE = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def _normalize_usage_to_dict(usage: Any) -> Dict[str, int]:
    """
    将 usage 规范化为字典。兼容 tuple（误存）、Pydantic 模型、dict。
    """
    if usage is None:
        return _DEFAULT_USAGE.copy()
    if isinstance(usage, dict):
        return {
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "completion_tokens": usage.get("completion_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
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
        # 直接包含usage字段的情况
        elif "usage" in metadata:
            usage_info = metadata["usage"]
            usage["prompt_tokens"] = usage_info.get("prompt_tokens", 0)
            usage["completion_tokens"] = usage_info.get("completion_tokens", 0)
            usage["total_tokens"] = usage_info.get("total_tokens", 0)
    
    return usage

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
    return {
        "prompt_tokens": current_usage["prompt_tokens"] + new_usage_dict["prompt_tokens"],
        "completion_tokens": current_usage["completion_tokens"] + new_usage_dict["completion_tokens"],
        "total_tokens": current_usage["total_tokens"] + new_usage_dict["total_tokens"],
    }