import dataclasses
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment, FileSystemLoader, select_autoescape
from langchain.agents import AgentState

from src.core.loader import load_yaml_config

# 初始化 Jinja2 环境
env = Environment(
    loader=FileSystemLoader(os.path.dirname(__file__)),
    autoescape=select_autoescape(),
    trim_blocks=True,
    lstrip_blocks=True,
)

_PROMPT_LANG_CACHE: Optional[str] = None


def get_prompt_lang() -> str:
    """Return prompt language: 'zh' (Chinese) or 'en' (English). Reads from env PROMPT_LANG then conf.yaml."""
    global _PROMPT_LANG_CACHE
    if _PROMPT_LANG_CACHE is not None:
        return _PROMPT_LANG_CACHE
    lang = os.environ.get("PROMPT_LANG", "").strip().lower()
    if not lang:
        try:
            conf_path = Path(__file__).resolve().parent.parent.parent / "conf.yaml"
            conf = load_yaml_config(str(conf_path))
            lang = (conf.get("PROMPT_LANG") or "zh")
            if isinstance(lang, str):
                lang = lang.strip().lower()
            else:
                lang = "zh"
        except Exception:
            lang = "zh"
    if lang not in ("zh", "en"):
        lang = "zh"
    _PROMPT_LANG_CACHE = lang
    return _PROMPT_LANG_CACHE


def _template_name(prompt_name: str) -> str:
    """Return template filename: when lang is 'en' use {name}_en.md, else {name}.md. Fallback to .md if _en missing."""
    lang = get_prompt_lang()
    if lang == "en":
        templates_dir = Path(__file__).resolve().parent
        en_path = templates_dir / f"{prompt_name}_en.md"
        if en_path.exists():
            return f"{prompt_name}_en.md"
    return f"{prompt_name}.md"


def get_prompt_template(prompt_name: str) -> str:
    """获取 prompt 模板的原始内容"""
    try:
        name = _template_name(prompt_name)
        template = env.get_template(name)
        return template.render()
    except Exception as e:
        raise ValueError(f"Error loading template {prompt_name}: {e}")


def apply_system_prompt_template(
    prompt_name: str, state: Any = None
) -> str:
    """
    应用系统提示模板到状态
    """
    state_vars = {
        "CURRENT_TIME": datetime.now().strftime("%a %b %d %Y %H:%M:%S %z"),
        **(state or {}),
    }

    try:
        name = _template_name(prompt_name)
        template = env.get_template(name)

        system_prompt = template.render(**state_vars)
        return system_prompt
    except Exception as e:
        raise ValueError(f"Error applying template {prompt_name}: {e}")

def apply_prompt_template(
    prompt_name: str, state: Any = None, configurable: Any = None
) -> list:
    """
    应用模板变量到提示模板并返回格式化的消息。

    Args:
        prompt_name: 要使用的提示模板的名称
        state: 当前代理状态，包含要替换的变量
        configurable: 包含额外变量的配置对象

    Returns:
        包含系统提示的第一条消息的列表
    """
    # Convert state to dict for template rendering
    state_vars = {
        "CURRENT_TIME": datetime.now().strftime("%a %b %d %Y %H:%M:%S %z"),
        **state,
    }

    # Add configurable variables
    if configurable:
        state_vars.update(dataclasses.asdict(configurable))

    try:
        name = _template_name(prompt_name)
        template = env.get_template(name)

        system_prompt = template.render(**state_vars)
        return [{"role": "system", "content": system_prompt}]
    except Exception as e:
        raise ValueError(f"Error applying template {prompt_name}: {e}")
