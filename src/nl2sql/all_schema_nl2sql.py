"""
使用数据库全部模式信息的 NL2SQL 框架，用于对比实验。
不进行检索，直接根据 datasource_id 加载全量表列并构建 M-Schema，再生成 SQL。
"""
from typing import Any, Dict, Optional

from src.schema_linking.all_schema import AllSchemaLinking
from src.nl2sql.execution_driven_sql import ExecutionDrivenNL2SQL

from ..utils import (
    usage_for_query_and_schema,
)


class AllSchemaNL2SQL:
    """全量模式 NL2SQL：基于 datasource 下全部表列生成 SQL，不做 schema 检索。"""

    def __init__(self, question: str, datasource_id: int, knowledge: str = ""):
        self.question = question
        self.datasource_id = int(datasource_id)
        self.knowledge = knowledge or ""
        self.schema_linking = AllSchemaLinking(datasource_id=self.datasource_id)

    async def run(self) -> Dict[str, Any]:
        """
        执行全量模式 NL2SQL：先构建全量 M-Schema，再调用 LLM 生成 SQL。
        返回包含 sql、schema_candidates、M_schema_str、usage 等字段的字典。
        """
        # 1. 全量模式链接（不依赖 query）
        link_result = self.schema_linking.link(query=self.question)
        schema_candidates = link_result.get("schema_candidates", [])
        M_schema_str = link_result.get("M_schema_str", "")

        if not M_schema_str:
            return {
                "sql": None,
                "schema_candidates": schema_candidates,
                "m_schema": link_result.get("m_schema", {}),
                "M_schema_str": "",
                "usage": None,
                "error": "无法构建 M_schema_str（数据源不存在或无表列）",
            }

        # 2. 调用统一 SQL 生成
        sql, usage = await ExecutionDrivenNL2SQL.generate_sql(
            query=self.question,
            M_schema_str=M_schema_str,
            revision_plan="",
            previous_sql=None,
            domain_knowledge=self.knowledge,
        )

        usage = usage_for_query_and_schema(self.question, M_schema_str)

        return {
            "sql": sql,
            "schema_candidates": schema_candidates,
            "m_schema": link_result.get("m_schema", {}),
            "M_schema_str": M_schema_str,
            "usage": usage,
            "error": None if sql else "SQL 生成失败",
        }
