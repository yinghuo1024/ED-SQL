"""
基于混合检索（稠密 + 稀疏）的 NL2SQL 框架，用于对比实验。
先根据 query 做 schema 检索得到候选表列，构建 M-Schema 后再生成 SQL。
"""
from typing import Any, Dict

from src.schema_linking.hybrid_retrieval import HybridRetrievalSchemaLinking
from src.nl2sql.execution_driven_sql import ExecutionDrivenNL2SQL

from src.utils import usage_for_query_and_schema


class HybridRetrievalNL2SQL:
    """混合检索 NL2SQL：先做稠密+稀疏 schema 检索，再基于检索结果生成 SQL。"""

    def __init__(self, question: str, datasource_id: int, knowledge: str = ""):
        self.question = question
        self.datasource_id = int(datasource_id)
        self.knowledge = knowledge or ""
        self.schema_linking = HybridRetrievalSchemaLinking(datasource_id=self.datasource_id)

    async def run(self) -> Dict[str, Any]:
        """
        执行混合检索 NL2SQL：先 link(query) 得到 schema_candidates 与 M_schema_str，再调用 LLM 生成 SQL。
        返回与 AllSchemaNL2SQL 同构的字典：sql、schema_candidates、M_schema_str、usage、error。
        """
        # 1. 混合检索模式链接（依赖 query）
        link_result = await self.schema_linking.link(self.question)

        # link 空 query 时返回 []，否则返回 (schema_candidates, M_schema_str)
        if isinstance(link_result, list):
            return {
                "sql": None,
                "schema_candidates": [],
                "m_schema": {},
                "M_schema_str": "",
                "usage": None,
                "error": "问题为空或未检索到候选模式",
            }

        schema_candidates, M_schema_str = link_result

        if not M_schema_str:
            return {
                "sql": None,
                "schema_candidates": schema_candidates,
                "m_schema": {},
                "M_schema_str": "",
                "usage": None,
                "error": "无法构建 M_schema_str（未检索到表列或数据源异常）",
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
            "m_schema": {},
            "M_schema_str": M_schema_str,
            "usage": usage,
            "error": None if sql else "SQL 生成失败",
        }
