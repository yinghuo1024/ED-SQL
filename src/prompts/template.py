import dataclasses
import os
from datetime import datetime
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from langchain.agents import AgentState

# 初始化 Jinja2 环境
env = Environment(
    loader=FileSystemLoader(os.path.dirname(__file__)),
    autoescape=select_autoescape(),
    trim_blocks=True,
    lstrip_blocks=True,
)

def get_prompt_template(prompt_name: str) -> str:
    """获取 prompt 模板的原始内容"""
    try:
        template = env.get_template(f"{prompt_name}.md")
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
        template = env.get_template(f"{prompt_name}.md")
        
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
        template = env.get_template(f"{prompt_name}.md")
        
        system_prompt = template.render(**state_vars)
        return [{"role": "system", "content": system_prompt}]
    except Exception as e:
        raise ValueError(f"Error applying template {prompt_name}: {e}")
