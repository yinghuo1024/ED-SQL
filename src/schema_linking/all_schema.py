"""
全量模式链接：根据 datasource_id 提取该数据源下所有表与列，构建为 M-Schema 形式。
用于对比实验（不使用检索，直接使用数据库全部模式信息）。
"""
from typing import Any, Dict, List, Set, Tuple

from src.service.table_service import TableService
from src.service.column_service import ColumnService
from src.service.datasource_service import DataSourceService
from src.prompts.template import get_prompt_lang

from .m_schema import MSchema


class AllSchemaLinking:
    """根据 datasource_id 获取全部表与列，并构建为 M-Schema 格式。"""

    def __init__(self, datasource_id: int):
        self.datasource_id = datasource_id

    def retrieve(self) -> List[Dict[str, Any]]:
        """
        根据 datasource_id 从系统库获取该数据源下所有表及其列，不依赖 query。
        返回与向量检索结果同构的扁平列表，便于 MSchema.convert_to_m_schema 消费。
        """
        if self.datasource_id is None:
            raise ValueError("datasource_id 不能为空")

        tables = TableService.get_all(
            limit=2000,
            offset=0,
            data_source_id=self.datasource_id,
        )
        candidates: List[Dict[str, Any]] = []

        for table in tables:
            columns = ColumnService.get_by_table_id(table.id)
            for col in columns:
                candidates.append({
                    "id": str(col.id) if col.id is not None else "",
                    "table_name": table.name,
                    "table_name_cn": table.name_cn or "",
                    "table_comment": table.comment or "",
                    "column_name": col.name,
                    "column_name_cn": col.name_cn or "",
                    "column_comment": col.comment or "",
                    "samples": [],
                    "score": 0.0,
                    "is_primary_key": bool(getattr(col, "is_primary_key", None)),
                    "is_foreign_key": bool(getattr(col, "is_foreign_key", None)),
                })
        return candidates

    def build(self, candidates: List[Dict[str, Any]]) -> Dict[str, Dict]:
        """将候选列表转为 M-Schema 格式。"""
        return MSchema.convert_to_m_schema(candidates)

    def _get_table_relationships_from_system_db(
        self, table_names: List[str]
    ) -> List[Dict[str, str]]:
        """
        从系统数据库的 columns 表中根据 is_primary_key、is_foreign_key 获取表关系。
        返回格式与 hybrid_retrieval 一致。
        """
        if not self.datasource_id or not table_names:
            return []

        pk_list: List[Tuple[str, str]] = []
        fk_list: List[Tuple[str, str]] = []

        for table_name in table_names:
            table = TableService.get_by_name_and_datasource(table_name, self.datasource_id)
            if not table:
                continue
            columns = ColumnService.get_by_table_id(table.id)
            for col in columns:
                if getattr(col, "is_primary_key", None):
                    pk_list.append((table_name, col.name))
                if getattr(col, "is_foreign_key", None):
                    fk_list.append((table_name, col.name))

        seen: Set[Tuple[str, str, str]] = set()
        relationships: List[Dict[str, str]] = []

        def _singular(name: str) -> str:
            return name[:-1] if name.endswith("s") and len(name) > 1 else name

        for t_fk, c_fk in fk_list:
            for t_pk, c_pk in pk_list:
                if t_pk == t_fk:
                    continue
                key = (min(t_fk, t_pk), c_fk, max(t_fk, t_pk))
                if key in seen:
                    continue
                if c_fk == c_pk:
                    pass
                elif c_fk == f"{t_pk}_{c_pk}" or c_fk == f"{_singular(t_pk)}_{c_pk}":
                    pass
                else:
                    continue
                seen.add(key)
                relationships.append({
                    "left_table": t_fk,
                    "left_column": c_fk,
                    "right_table": t_pk,
                    "right_column": c_pk,
                })
        return relationships

    def link(self, query: str = "") -> Dict[str, Any]:
        """
        便捷方法：获取全量表列 → 构建 M-Schema → 生成 M_schema_str。
        query 在本策略中未使用，仅保留接口一致。
        返回 schema_candidates、m_schema、M_schema_str，供 NL2SQL 使用。
        """
        candidates = self.retrieve()
        m_schema = self.build(candidates)

        datasource = DataSourceService.get_by_id(self.datasource_id)
        if not datasource:
            return {
                "schema_candidates": candidates,
                "m_schema": m_schema,
                "M_schema_str": "",
            }

        table_names = list(m_schema.keys())
        table_relationships = self._get_table_relationships_from_system_db(table_names)

        M_schema_str = MSchema.convert_m_schema_to_prompt(
            m_schema,
            datasource.database_name,
            datasource.description or "",
            datasource.type,
            table_relationships=table_relationships if table_relationships else None,
            lang=get_prompt_lang(),
        )
        return {
            "schema_candidates": candidates,
            "m_schema": m_schema,
            "M_schema_str": M_schema_str,
        }
