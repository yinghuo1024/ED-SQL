"""
    Configuration for the ED-SQL.
"""
import logging
import os
from dataclasses import dataclass, field, fields
from typing import Any, Optional

from langchain_core.runnables import RunnableConfig

from src.core.loader import get_int_env, get_str_env

logger = logging.getLogger(__name__)

@dataclass(kw_only=True)
class Configuration:
    """The configurable fields."""
    datasource_id: int = 0
    
    @classmethod
    def from_runnable_config(
        cls, config: Optional[RunnableConfig] = None
    ) -> "Configuration":
        """
            从 RunnableConfig 创建 Configuration 实例。
        """
        configurable = (
            config["configurable"] if config and "configurable" in config else {}
        )
        values: dict[str, Any] = {
            f.name: os.environ.get(f.name.upper(), configurable.get(f.name))
            for f in fields(cls)
            if f.init
        }
        return cls(**{k: v for k, v in values.items() if v})