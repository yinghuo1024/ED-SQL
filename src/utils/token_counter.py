"""
Token 计算工具：对任意文本或消息列表进行 token 数量估算/精确计数。

- 估算模式：中英文混合时，英文约 4 字符/token，中文等非英文约 1 字符/token，与 ContextManager 一致。
- 精确模式：若安装 tiktoken，可指定编码（如 cl100k_base）进行与 OpenAI 兼容的计数。
"""
from __future__ import annotations

import logging
from typing import List, Optional

logger = logging.getLogger(__name__)

# 可选：tiktoken 编码缓存，避免重复加载
_tiktoken_encoding = None


def _get_tiktoken_encoding(encoding_name: str = "cl100k_base"):
    """获取 tiktoken 编码器，未安装时返回 None。"""
    global _tiktoken_encoding
    try:
        import tiktoken
        enc = tiktoken.get_encoding(encoding_name)
        return enc
    except Exception as e:
        logger.debug("tiktoken 不可用，将使用估算: %s", e)
        return None


def count_tokens(
    text: str,
    *,
    encoding_name: Optional[str] = "cl100k_base",
    use_estimate_fallback: bool = True,
) -> int:
    """
    计算文本的 token 数量。

    Args:
        text: 待计数的文本。
        encoding_name: 若为 None，仅使用估算；否则尝试用 tiktoken 该编码计数，失败则按 use_estimate_fallback 回退。
        use_estimate_fallback: 当 tiktoken 不可用或 encoding_name 为 None 时，是否使用估算。

    Returns:
        token 数量。
    """
    if not text:
        return 0

    if encoding_name is not None:
        enc = _get_tiktoken_encoding(encoding_name)
        if enc is not None:
            try:
                return len(enc.encode(text))
            except Exception as e:
                logger.warning("tiktoken 编码失败，回退到估算: %s", e)

    if not use_estimate_fallback:
        return 0

    return estimate_tokens(text)


def estimate_tokens(text: str) -> int:
    """
    基于字符的 token 估算（与 ContextManager._count_text_tokens 逻辑一致）。
    英文等 ASCII：约 4 字符/token；中文等非 ASCII：约 1 字符/token。

    Args:
        text: 待估算的文本。

    Returns:
        估算的 token 数。
    """
    if not text:
        return 0

    english_chars = 0
    non_english_chars = 0
    for char in text:
        if ord(char) < 128:
            english_chars += 1
        else:
            non_english_chars += 1

    english_tokens = english_chars // 4
    non_english_tokens = non_english_chars
    return english_tokens + non_english_tokens


def count_message_tokens(
    content: str,
    message_type: str = "user",
    *,
    encoding_name: Optional[str] = "cl100k_base",
    use_estimate_fallback: bool = True,
) -> int:
    """
    单条消息内容的 token 计数（仅内容+类型，不含 extra 字段）。
    可按 message 类型做系数调整（与 ContextManager 一致）。

    Args:
        content: 消息正文。
        message_type: "system" | "human" | "user" | "ai" | "assistant" | "tool"，用于系数。
        encoding_name: 同 count_tokens。
        use_estimate_fallback: 同 count_tokens。

    Returns:
        估算/精确的 token 数（至少为 1）。
    """
    n = count_tokens(
        content or "",
        encoding_name=encoding_name,
        use_estimate_fallback=use_estimate_fallback,
    )
    # 类型名本身
    n += count_tokens(
        message_type or "",
        encoding_name=encoding_name,
        use_estimate_fallback=use_estimate_fallback,
    )
    # 与 ContextManager 一致的系数
    type_lower = (message_type or "").lower()
    if type_lower == "system":
        n = int(n * 1.1)
    elif type_lower in ("human", "user"):
        pass
    elif type_lower in ("ai", "assistant"):
        n = int(n * 1.2)
    elif type_lower == "tool":
        n = int(n * 1.3)
    return max(1, n)


def count_tokens_messages(
    messages: List[dict],
    *,
    content_key: str = "content",
    role_key: str = "role",
    encoding_name: Optional[str] = "cl100k_base",
    use_estimate_fallback: bool = True,
) -> int:
    """
    对消息列表（如 [{"role":"user","content":"..."}]）做 token 计数。

    Args:
        messages: 消息列表，每项需包含 content 与 role（或 type）。
        content_key: 内容字段名。
        role_key: 角色字段名（如 "role" 或 "type"）。
        encoding_name: 同 count_tokens。
        use_estimate_fallback: 同 count_tokens。

    Returns:
        总 token 数。
    """
    total = 0
    for msg in messages or []:
        content = msg.get(content_key) if isinstance(msg, dict) else getattr(msg, content_key, None)
        role = msg.get(role_key) if isinstance(msg, dict) else getattr(msg, role_key, None)
        if isinstance(content, list):
            content = " ".join(
                str(c.get("text", c) if isinstance(c, dict) else c) for c in content
            )
        total += count_message_tokens(
            str(content) if content else "",
            message_type=str(role) if role else "user",
            encoding_name=encoding_name,
            use_estimate_fallback=use_estimate_fallback,
        )
    return total
