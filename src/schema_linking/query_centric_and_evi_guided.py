"""
Evidence-guided Retrieval for Exploratory Schema Linking
一种基于查询中心与证据引导的混合模式链接方法

将模式链接过程中的“语义可行性判断”与“字面证据对齐”进行解耦，并分别建模为稠密语义检索与稀疏证据检索，从而实现稳定且可解释的模式链接。

1. 查询重写与分词（Query Rewriting & Tokenization）
2. 基于重写查询的稠密语义检索（Dense Semantic Retrieval）
3. 基于分词证据的稀疏匹配（Sparse Evidence Matching）
4. 证据引导的列级融合与重排序（Evidence-guided Fusion & Ranking）
"""
from typing import Any, Dict, List, Tuple

from src.core.llms import get_llm_by_type
from src.prompts.template import apply_system_prompt_template
from src.graph.state import RewriteAndTokeizeResult, NL2SQLState, Usage
from src.service.datasource_service import DataSourceService
from src.service.schema_retrieval_service import SchemaRetrievalService

from .m_schema import MSchema
from ..utils import (
    ainvoke_llm_with_usage,
    update_usage_in_state,
)

class QueryCentricAndEviGuidedSchemaLinking():
    def __init__(self, datasource_id: int | None = None):
        self.datasource_id = datasource_id
        self.retrieval_service = SchemaRetrievalService()
        self.dense_top_k = 20
        self.sparse_top_k = 10
        self.weight_dict = {
            "dense": 0.5,
            "sparse": 0.5,
            "key": 0.9,
            "condition": 0.5,
            "auxiliary": 0.2,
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

    async def dense_semantic_retrieval(self, rewritten_query: str) -> List[Dict]:
        """
            稠密检索
            - 根据重写后的查询进行稠密检索
        """
        if not rewritten_query or not rewritten_query.strip():
            return []
        
        candidates = self.retrieval_service.search_schema_from_dense(
            datasource_id=self.datasource_id, 
            query=rewritten_query, 
            limit=self.dense_top_k
        )
        return candidates

    async def sparse_evidence_matching(self, tokens: List[str]) -> Dict[str, List[Dict[str, Any]]]:
        """基于分词在 schema 中做稀疏检索，返回 token -> 候选列表 的映射。"""
        if not tokens:
            return {}

        sparse_candidates: Dict[str, List[Dict[str, Any]]] = {}
        for token in tokens:
            candidates = self.retrieval_service.search_schema_from_sparse(
                datasource_id=self.datasource_id, 
                query=token, 
                limit=self.sparse_top_k
            )
            sparse_candidates[token] = candidates
        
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
        
        result, usage = await self.query_rewriting_and_tokenize(query)
        state["usage"] = update_usage_in_state(state, usage)

        dense_candidates = await self.dense_semantic_retrieval(result.rewritten_query)
        token_texts = [t.text for t in result.tokens]
        sparse_candidates = await self.sparse_evidence_matching(token_texts)
        reranked_candidates = self.role_aware_hybrid_scoring_and_ranking(
            result.tokens, dense_candidates, sparse_candidates
        )

        old_candidates = state.get("schema_candidates", [])
        new_candidates = self.merge_schema_candidates(old_candidates, reranked_candidates)

        added_msg = await self.build_add_msg(old_candidates, new_candidates)

        state["schema_update_message"] = added_msg
        state["schema_candidates"] = new_candidates

        datasource = DataSourceService.get_by_id(self.datasource_id)
        # 先将候选转换为 M-Schema 格式，再转换为提示词字符串
        m_schema = MSchema.convert_to_m_schema(reranked_candidates)
        state["M_schema_str"] = MSchema.convert_m_schema_to_prompt(
            m_schema, datasource.database_name, datasource.description, datasource.type
        )
        return state