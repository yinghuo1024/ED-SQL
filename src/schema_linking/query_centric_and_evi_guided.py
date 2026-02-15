"""
Evidence-guided Retrieval for Exploratory Schema Linking
一种基于查询中心与证据引导的混合模式链接方法

将模式链接过程中的“语义可行性判断”与“字面证据对齐”进行解耦，并分别建模为稠密语义检索与稀疏证据检索，从而实现稳定且可解释的模式链接。

1. 查询重写与分词（Query Rewriting & Tokenization）
2. 基于重写查询的稠密语义检索（Dense Semantic Retrieval）
3. 基于分词证据的稀疏匹配（Sparse Evidence Matching）
4. 证据引导的列级融合与重排序（Evidence-guided Fusion & Ranking）
"""
import logging
from typing import Any, Dict, List, Set, Tuple

from src.core.llms import get_llm_by_type
from src.core.database.schema_extractor import SchemaExtractor
from src.core.database.sql_execute import SQLExecutor
from src.prompts.template import apply_system_prompt_template, get_prompt_lang
from src.graph.state import RewriteAndTokeizeResult, NL2SQLState, Usage
from src.service.datasource_service import DataSourceService
from src.service.schema_retrieval_service import SchemaRetrievalService
from src.service.table_service import TableService
from src.service.column_service import ColumnService

from .m_schema import MSchema
from ..utils import (
    ainvoke_llm_with_usage,
    update_usage_in_state,
)

logger = logging.getLogger(__name__)

class QueryCentricAndEviGuidedSchemaLinking():
    def __init__(self, datasource_id: int | None = None):
        self.datasource_id = datasource_id
        self.retrieval_service = SchemaRetrievalService()
        # 适当增大 Top-K 以提升召回（评估显示约 35% gold 列漏召，与截断过严有关）
        self.dense_top_k = 50
        self.sparse_top_k = 100
        self.weight_dict = {
            "dense": 0.5,
            "sparse": 0.5,
            "key": 0.9,
            "condition": 0.5,
            "auxiliary": 0.35,  # 从 0.2 提高到 0.35，避免有用词被标为 auxiliary 时贡献过小
        }

    async def query_rewriting_and_tokenize(self, query: str) -> Tuple[RewriteAndTokeizeResult, Usage]:
        """
            使用 LLM 对问题进行重写和分词
        """
        if not query or not query.strip():
            return RewriteAndTokeizeResult(rewritten_query="", tokens=[]), Usage()

        llm = get_llm_by_type("basic")
        structured_llm = llm.with_structured_output(RewriteAndTokeizeResult, method="function_calling")

        user_prompt = f"""
            {query}
        """
        system_prompt = apply_system_prompt_template("query_and_token", {})
        system_message = {"role": "system", "content": system_prompt}
        user_message = {"role": "user", "content": user_prompt}

        messages = [system_message, user_message]
        response, usage = await ainvoke_llm_with_usage(structured_llm, messages)
        return response, usage

    async def dense_semantic_retrieval(
        self,
        rewritten_query: str,
        original_query: str | None = None,
        domain_knowledge: str | None = None,
    ) -> List[Dict]:
        """
        稠密检索。
        - 使用重写后的查询进行稠密检索；若同时传入 original_query，则对原问也检索一版并合并去重，
          避免重写丢失与列名对应的表述导致漏召。
        - 若提供 domain_knowledge，则一并作为检索 query 进行稠密检索并合并，以召回与领域相关的表/列。
        """
        seen_ids: Set[str] = set()
        merged: List[Dict] = []

        def add_candidates(query: str) -> None:
            if not query or not query.strip():
                return
            candidates = self.retrieval_service.search_schema_from_dense(
                datasource_id=self.datasource_id,
                query=query,
                limit=self.dense_top_k,
            )
            for c in candidates:
                cid = c.get("id")
                if cid and cid not in seen_ids:
                    seen_ids.add(cid)
                    merged.append(c)

        add_candidates(rewritten_query)
        if original_query and original_query.strip() and original_query != rewritten_query:
            add_candidates(original_query)
        if domain_knowledge and domain_knowledge.strip():
            add_candidates(domain_knowledge)
        return merged

    async def sparse_evidence_matching(
        self,
        tokens: List[str],
        domain_knowledge: str | None = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        基于分词在 schema 中做稀疏检索，返回 token -> 候选列表 的映射。
        若提供 domain_knowledge，则一并作为检索 query 进行稀疏检索并合并（按 auxiliary 权重参与融合）。
        """
        sparse_candidates: Dict[str, List[Dict[str, Any]]] = {}

        for token in tokens or []:
            candidates = self.retrieval_service.search_schema_from_sparse(
                datasource_id=self.datasource_id,
                query=token,
                limit=self.sparse_top_k,
            )
            sparse_candidates[token] = candidates

        if domain_knowledge and domain_knowledge.strip():
            domain_candidates = self.retrieval_service.search_schema_from_sparse(
                datasource_id=self.datasource_id,
                query=domain_knowledge.strip(),
                limit=self.sparse_top_k,
            )
            # 使用特殊 key，在 role_aware 中会按 auxiliary 权重参与 scoring
            sparse_candidates["__domain_knowledge__"] = domain_candidates

        return sparse_candidates

    def role_aware_hybrid_scoring_and_ranking(
        self,
        tokens: List[Any],
        dense_candidates: List[Dict[str, Any]],
        sparse_candidates: Dict[str, List[Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """
        角色感知混合评分
        - 根据 token.role（key/condition/auxiliary）决定稀疏权重
        - 稠密与稀疏分数加权后合并、重排序
        """
        all_candidates: Dict[str, Dict[str, Any]] = {}

        for candidate in dense_candidates:
            c = {**candidate, "score": candidate.get("score", 0.0) * self.weight_dict["dense"]}
            all_candidates[c.get("id")] = c

        for token_text, candidates in sparse_candidates.items():
            token_role = next(
                (getattr(t, "role", "auxiliary") for t in tokens if getattr(t, "text", None) == token_text),
                "auxiliary",
            )
            if isinstance(token_role, str):
                token_weight = self.weight_dict.get(token_role, self.weight_dict["auxiliary"])
            else:
                token_weight = self.weight_dict.get(getattr(token_role, "value", token_role), self.weight_dict["auxiliary"])
            for candidate in candidates:
                candidate_id = candidate.get("id")
                if candidate_id is None:
                    continue
                
                sparse_score = candidate.get("score", 0.0) * token_weight * self.weight_dict["sparse"]
                sample_type = candidate.get("sample_type")
                
                if candidate_id not in all_candidates:
                    entry = candidate.copy()
                    entry["score"] = sparse_score
                    sparse_samples = candidate.get("samples")
                    if sparse_samples is None:
                        entry["samples"] = []
                    elif isinstance(sparse_samples, list):
                        entry["samples"] = sparse_samples.copy()
                    else:
                        entry["samples"] = [sparse_samples]
                    all_candidates[candidate_id] = entry
                else:
                    all_candidates[candidate_id]["score"] = (
                        all_candidates[candidate_id].get("score", 0.0) + sparse_score
                    )
                    if sample_type != "column":
                        sample_value = candidate.get("value")
                        if sample_value is not None:
                            if "samples" not in all_candidates[candidate_id]:
                                all_candidates[candidate_id]["samples"] = []
                            all_candidates[candidate_id]["samples"].append(sample_value)

        return sorted(all_candidates.values(), key=lambda x: x.get("score", 0.0), reverse=True)

    def merge_schema_candidates(self, old_schema_candidates: List[Dict[str, Any]], new_schema_candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
            合并模式链接结果
            - 将新的模式链接结果合并到旧的模式链接结果中
            - 去重：如果存在相同的表名、列名，则将samples进行合并；如果不存在，则直接插入
        """
        if not old_schema_candidates:
            return new_schema_candidates or []
        old_schema_candidates_dict = {
            c["table_name"] + "." + c["column_name"]: dict(c) for c in old_schema_candidates
        }
        for new_candidate in new_schema_candidates or []:
            key = new_candidate["table_name"] + "." + new_candidate["column_name"]
            new_samples = new_candidate.get("samples") or []
            if key in old_schema_candidates_dict:
                old_samples = old_schema_candidates_dict[key].get("samples") or []
                merged = old_samples + (new_samples if isinstance(new_samples, list) else [new_samples])
                old_schema_candidates_dict[key]["samples"] = list(dict.fromkeys(merged))
            else:
                old_schema_candidates_dict[key] = dict(new_candidate)
        return list(old_schema_candidates_dict.values())

    def _get_added_columns_message(
        self,
        old_schema_candidates: List[Dict[str, Any]],
        new_schema_candidates: List[Dict[str, Any]],
    ) -> str:
        """
        比较新旧候选模式，返回新增列的描述信息。
        新增列指在 new_schema_candidates 中存在但在 old_schema_candidates 中不存在的 表.列。
        """
        if not old_schema_candidates:
            return ""
        old_keys = {c["table_name"] + "." + c["column_name"] for c in old_schema_candidates}
        added = [
            c["table_name"] + "." + c["column_name"]
            for c in new_schema_candidates
            if (c["table_name"] + "." + c["column_name"]) not in old_keys
        ]
        if not added:
            return ""
        return f"新增列：{', '.join(added)}。"

    def _fill_missing_samples(
        self,
        candidates: List[Dict[str, Any]],
        datasource: Any,
        max_samples: int = 5,
    ) -> List[Dict[str, Any]]:
        """
        对 samples 为空的列，从实际数据库中查询若干 DISTINCT 值进行补充。

        这一步确保 LLM 在生成 SQL 时能看到每列的真实数据格式（日期、枚举、数值等），
        从而构造出更准确的 WHERE 条件和类型转换。

        Args:
            candidates: 合并后的全量候选列表
            datasource: 数据源对象，需要 .database_name 和 .connection_url
            max_samples: 每列最多补充的样本数

        Returns:
            补充样本后的候选列表（就地修改并返回）
        """
        # 收集需要补充样本的列，按 table 分组以减少连接开销
        columns_need_samples: Dict[str, List[Dict[str, Any]]] = {}  # table_name -> [candidate, ...]
        for c in candidates:
            samples = c.get("samples")
            # samples 为空字符串、空列表、None 均视为需要补充
            if not samples or (isinstance(samples, list) and len(samples) == 0):
                table_name = c.get("table_name", "")
                if table_name:
                    columns_need_samples.setdefault(table_name, []).append(c)

        if not columns_need_samples:
            return candidates

        try:
            executor = SQLExecutor(name=datasource.database_name, url=datasource.connection_url)
        except Exception as e:
            logger.warning("无法创建 SQL 执行器来补充样本值: %s", e)
            return candidates

        for table_name, cols in columns_need_samples.items():
            for c in cols:
                column_name = c.get("column_name", "")
                if not column_name:
                    continue
                try:
                    sql = (
                        f'SELECT DISTINCT `{column_name}` FROM `{table_name}` '
                        f'WHERE `{column_name}` IS NOT NULL AND `{column_name}` != \'\' '
                        f'LIMIT {max_samples}'
                    )
                    result = executor.execute(sql)
                    if result.success and result.data:
                        sample_values = [
                            str(row.get(column_name, ""))
                            for row in result.data
                            if row.get(column_name) is not None
                        ]
                        if sample_values:
                            c["samples"] = sample_values
                except Exception as e:
                    logger.debug("补充样本失败 %s.%s: %s", table_name, column_name, e)
                    continue

        return candidates

    def _get_table_relationships_from_system_db(
        self, table_names: List[str]
    ) -> List[Dict[str, str]]:
        """
        从系统数据库的 columns 表中根据 is_primary_key、is_foreign_key 获取表关系。
        外键列与主键列通过「列名相同」或「外键列名为 表名_id / 表名单数_id」的约定进行匹配。

        Returns:
            List[Dict]: 每项为 {"left_table", "left_column", "right_table", "right_column"}，
                表示 left_table.left_column = right_table.right_column 可用于 JOIN。
        """
        if not self.datasource_id or not table_names:
            return []

        table_set = set(table_names)
        pk_list: List[Tuple[str, str]] = []  # (table_name, column_name)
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

    def _fill_primary_foreign_key_from_system_db(
        self, candidates: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        遍历候选中的表与列，从系统数据库 columns 表补充每列的 is_primary_key、is_foreign_key 标注。
        每遍历到一个表就查询该表在系统库中的列并补充主键/外键信息。
        """
        if not self.datasource_id or not candidates:
            return candidates

        # (table_name, column_name) -> {is_primary_key, is_foreign_key}
        pk_fk_map: Dict[Tuple[str, str], Dict[str, bool]] = {}
        seen_tables: Set[str] = set()

        for c in candidates:
            table_name = c.get("table_name", "")
            column_name = c.get("column_name", "")
            if not table_name or not column_name:
                continue
            key = (table_name, column_name)
            if key in pk_fk_map:
                c["is_primary_key"] = pk_fk_map[key].get("is_primary_key", False)
                c["is_foreign_key"] = pk_fk_map[key].get("is_foreign_key", False)
                continue
            if table_name not in seen_tables:
                seen_tables.add(table_name)
                table = TableService.get_by_name_and_datasource(table_name, self.datasource_id)
                if table:
                    for col in ColumnService.get_by_table_id(table.id):
                        k = (table_name, col.name)
                        pk_fk_map[k] = {
                            "is_primary_key": bool(getattr(col, "is_primary_key", None)),
                            "is_foreign_key": bool(getattr(col, "is_foreign_key", None)),
                        }
            if key in pk_fk_map:
                c["is_primary_key"] = pk_fk_map[key].get("is_primary_key", False)
                c["is_foreign_key"] = pk_fk_map[key].get("is_foreign_key", False)
            else:
                c["is_primary_key"] = False
                c["is_foreign_key"] = False

        return candidates

    async def build_add_msg(
        self,
        old_schema_candidates: List[Dict[str, Any]],
        new_schema_candidates: List[Dict[str, Any]],
    ) -> str:
        """
        根据旧模式与新模式生成更新说明（含新增列描述）。
        """
        n_new = len(new_schema_candidates or [])
        if not new_schema_candidates:
            return "模式链接完成，但未检索到候选模式。请检查数据源配置或问题描述。"
        base = f"模式链接完成，检索到 {n_new} 个候选模式。"
        if not old_schema_candidates:
            return base
        added_msg = self._get_added_columns_message(old_schema_candidates, new_schema_candidates)
        return f"{base} {added_msg}".strip() if added_msg else base

    async def link(self, state: NL2SQLState) -> NL2SQLState:

        query = state.get("retrieve_query", [])[-1]
        if not query or not query.strip():
            return state

        # 仅在初始模式链接时使用 domain_knowledge；planner 调用 schema_linker_tool 时不使用
        use_domain_knowledge = state.get("use_domain_knowledge_in_retrieval", False)
        domain_knowledge = (state.get("domain_knowledge") or "").strip() if use_domain_knowledge else None
        
        result, usage = await self.query_rewriting_and_tokenize(query)
        state["usage"] = update_usage_in_state(state, usage)

        dense_candidates = await self.dense_semantic_retrieval(
            result.rewritten_query,
            original_query=query,
            domain_knowledge=domain_knowledge or None,
        )
        token_texts = [t.text for t in result.tokens]
        sparse_candidates = await self.sparse_evidence_matching(
            token_texts,
            domain_knowledge=domain_knowledge or None,
        )
        reranked_candidates = self.role_aware_hybrid_scoring_and_ranking(
            result.tokens, dense_candidates, sparse_candidates
        )

        old_candidates = state.get("schema_candidates", [])
        new_candidates = self.merge_schema_candidates(old_candidates, reranked_candidates)

        added_msg = await self.build_add_msg(old_candidates, new_candidates)

        state["schema_update_message"] = added_msg
        state["schema_candidates"] = new_candidates

        datasource = DataSourceService.get_by_id(self.datasource_id)

        # 对 samples 为空的列，从实际数据库中读取样本值，帮助 LLM 理解数据格式和取值
        new_candidates = self._fill_missing_samples(new_candidates, datasource)
        # 遍历表与列，从系统库 columns 表补充每列的主键/外键标注
        new_candidates = self._fill_primary_foreign_key_from_system_db(new_candidates)
        state["schema_candidates"] = new_candidates

        # 使用合并后的全量候选（含历史检索）构建 M-Schema，确保多轮检索的结果不丢失
        m_schema = MSchema.convert_to_m_schema(new_candidates)
        # 补充表间主键/外键关系：优先从系统数据库的 columns 表（is_primary_key、is_foreign_key）获取
        table_names = list(m_schema.keys())
        table_relationships = self._get_table_relationships_from_system_db(table_names)
        if not table_relationships and datasource and getattr(datasource, "connection_url", None):
            try:
                extractor = SchemaExtractor(datasource.database_name, datasource.connection_url)
                table_relationships = extractor.get_join_relationships(table_names)
            except Exception as e:
                logger.debug("从目标库获取表关系失败，将不注入【表关系】: %s", e)
        state["M_schema_str"] = MSchema.convert_m_schema_to_prompt(
            m_schema,
            datasource.database_name,
            datasource.description,
            datasource.type,
            table_relationships=table_relationships if table_relationships else None,
            lang=get_prompt_lang(),
        )
        return state