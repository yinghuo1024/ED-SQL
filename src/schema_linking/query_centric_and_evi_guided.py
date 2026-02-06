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
from src.core.embedding import get_embedding_model
from src.core.rerank import get_rerank_model
from src.prompts.template import apply_system_prompt_template
from src.graph.state import RewriteAndTokeizeResult, SimpleToken, Token, NL2SQLState, Usage
from src.service.datasource_service import DataSourceService
from src.service.schema_retrieval_service import SchemaRetrievalService

from .m_schema import MSchema
from ..utils import (
    extract_usage_from_response, 
    update_usage_in_state,
)

class QueryCentricAndEviGuidedSchemaLinking():
    def __init__(self, datasource_id: int | None = None):
        self.datasource_id = datasource_id
        self.retrieval_service = SchemaRetrievalService()
        self.embedding_service = get_embedding_model()
        self.dense_top_k = 20
        self.sparse_top_k = 10
        self.weight_dict = {
            "key": 0.9,
            "condition": 0.5,
            "auxiliary": 0.2,
        }

    async def query_rewriting_and_tokenize(self, query: str) -> (RewriteAndTokeizeResult, Usage):
        """
            使用 LLM 对问题进行重写和分词
        """
        if not query or not query.strip():
            return RewriteAndTokeizeResult(rewritten_query="", tokens=[])

        llm = get_llm_by_type("basic")
        structured_llm = llm.with_structured_output(RewriteAndTokeizeResult, method="function_calling")

        user_prompt = f"""
            {query}
        """
        system_prompt = apply_system_prompt_template("query_and_token", {})
        system_message = {"role": "system", "content": system_prompt}
        user_message = {"role": "user", "content": user_prompt}

        messages = [system_message, user_message]
        response = await structured_llm.ainvoke(messages)
        usage = extract_usage_from_response(response)
        return response, usage

    async def dense_semantic_retrieval(self, rewritten_query: str) -> List[Dict[str, Any]]:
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

    async def sparse_evidence_matching(self, tokens: List[str]) -> List[Dict[str, Any]]:
        if not tokens:
            return {}
        
        sparse_candidates = {}
        for token in tokens:
            candidates = self.retrieval_service.search_schema_from_sparse(
                datasource_id=self.datasource_id, 
                query=token, 
                limit=self.sparse_top_k
            )
            sparse_candidates[token] = candidates
        
        return sparse_candidates

    async def evidence_guided_fusion_and_ranking(
        self,
        tokens: List[SimpleToken],
        dense_candidates: List[Dict[str, Any]],
        sparse_candidates: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        pass

    def role_aware_hybrid_scoring(
        self, 
        tokens: List[Token], 
        dense_candidates: Dict[str, List[Dict[str, Any]]], 
        sparse_candidates: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
            角色感知混合评分
            - 根据token.role决定评分策略：
                - VALUE/SCHEMA：稀疏 + 稠密加权
            - 对每个候选列生成一条对齐证据
            - 不在此阶段做合并或裁剪
        """
        all_candidates = {}
        
        # 遍历每个 token 的候选结果
        for token in tokens:
            token_text = token.text
            dense_list = dense_candidates.get(token_text, [])
            sparse_list = sparse_candidates.get(token_text, [])
            
            # 创建候选 ID 到候选对象的映射，用于合并相同 ID 的候选
            candidate_map = {}
            
            # 处理稠密检索的候选（权重 0.5）
            for dense in dense_list:
                candidate_id = dense.get("id")
                if candidate_id is None:
                    continue
                
                dense_score = dense.get("score", 0.0) * 0.5
                
                if candidate_id not in candidate_map:
                    candidate_map[candidate_id] = dense.copy()
                    candidate_map[candidate_id]["score"] = dense_score
                else:
                    # 如果已存在，累加分数
                    candidate_map[candidate_id]["score"] = candidate_map[candidate_id].get("score", 0.0) + dense_score
            
            # 处理稀疏检索的候选（权重 0.5）
            for sparse in sparse_list:
                candidate_id = sparse.get("id")
                if candidate_id is None:
                    continue
                
                sparse_score = sparse.get("score", 0.0) * 0.5
                sample_type = sparse.get("sample_type")
                
                if candidate_id not in candidate_map:
                    candidate_map[candidate_id] = sparse.copy()
                    candidate_map[candidate_id]["score"] = sparse_score
                    # 确保 samples 是列表类型
                    sparse_samples = sparse.get("samples")
                    if sparse_samples is None:
                        candidate_map[candidate_id]["samples"] = []
                    elif isinstance(sparse_samples, list):
                        candidate_map[candidate_id]["samples"] = sparse_samples.copy()
                    else:
                        candidate_map[candidate_id]["samples"] = [sparse_samples]
                else:
                    # 如果已存在，累加分数
                    candidate_map[candidate_id]["score"] = candidate_map[candidate_id].get("score", 0.0) + sparse_score
                    
                    # 如果是非列类型的候选，补充 samples
                    if sample_type != "column":
                        sample_value = sparse.get("value")
                        if sample_value is not None:
                            if "samples" not in candidate_map[candidate_id]:
                                candidate_map[candidate_id]["samples"] = []
                            candidate_map[candidate_id]["samples"].append(sample_value)

            # 将所有候选添加到结果列表
            all_candidates[token.text] = list(candidate_map.values())
        
        return all_candidates

    def evidence_aggregration(self, tokens: List[Token], evidences: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        """
            证据聚合
            - 根据分词结果进行证据聚合
            - 将多个 token 命中同一列的结果合并为一个 Column 节点
            - samples 会自动去重
        """
        all_evidences = {}
        weight_dict = {token.text: token.weight for token in tokens}

        # 将多个 token 命中同一列的结果合并为一个 Column 节点。
        for token_text, candidates in evidences.items():
            token_weight = weight_dict.get(token_text, 0.0)
            for candidate in candidates:
                column_id = candidate.get("id")
                # 确保 samples 是列表类型
                candidate_samples = candidate.get("samples")
                if candidate_samples is None:
                    candidate_samples = []
                elif not isinstance(candidate_samples, list):
                    candidate_samples = [candidate_samples]
                
                if column_id not in all_evidences:
                    all_evidences[column_id] = {
                        "column_id": column_id,
                        "table_name": candidate.get("table_name"),
                        "column_name": candidate.get("column_name"),
                        "table_name_cn": candidate.get("table_name_cn"),
                        "column_name_cn": candidate.get("column_name_cn"),
                        "table_comment": candidate.get("table_comment"),
                        "column_comment": candidate.get("column_comment"),
                        "score": candidate.get("score") * token_weight,
                        "samples": candidate_samples.copy() if candidate_samples else [],
                    }
                else:
                    all_evidences[column_id]["score"] += candidate.get("score") * token_weight
                    # 合并 samples 并去重（保持顺序）
                    existing_samples = all_evidences[column_id]["samples"]
                    if not isinstance(existing_samples, list):
                        existing_samples = []
                        all_evidences[column_id]["samples"] = existing_samples
                    # 合并列表并使用 dict.fromkeys() 去重并保持顺序
                    combined_samples = existing_samples + candidate_samples
                    all_evidences[column_id]["samples"] = list(dict.fromkeys(combined_samples))

        # 根据分数降序排序
        all_evidences = sorted(list(all_evidences.values()), key=lambda x: x["score"], reverse=True)

        return all_evidences[:self.top_k]

    def structure_aware_reranking(self, query: str, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
            结构感知重排序
            - 将每个候选（表.列 + 注释）转为文本，用 rerank 按与 query 的相关性重排
            - 返回按 rerank 分数降序排列的候选列表，并更新每项的 score
        """
        if not candidates:
            return []

        candidate_str_list = []
        for candidate in candidates:
            table_name = candidate.get("table_name") or ""
            column_name = candidate.get("column_name") or ""
            table_name_cn = candidate.get("table_name_cn") or ""
            column_name_cn = candidate.get("column_name_cn") or ""
            table_comment = candidate.get("table_comment") or ""
            column_comment = candidate.get("column_comment") or ""
            samples = candidate.get("samples") or []
            parts = [f"{table_name}.{column_name}"]
            if table_name_cn or column_name_cn:
                parts.append(f"({table_name_cn}.{column_name_cn})")
            if table_comment or column_comment:
                parts.append(str(table_comment or column_comment))
            if samples:
                sample_str = " ".join(str(s) for s in samples[:5])
                if sample_str:
                    parts.append(sample_str)
            candidate_str_list.append(" ".join(parts).strip())

        # rerank 返回 List[Tuple[int, float]]，按分数降序
        rerank_results: List[Tuple[int, float]] = self.rerank.rerank(query, candidate_str_list)
        reranked_candidates = []
        for idx, score in rerank_results:
            item = dict(candidates[idx])
            item["score"] = score
            reranked_candidates.append(item)
        
        # 根据socre降序排序
        reranked_candidates.sort(key=lambda x: x["score"], reverse=True)
        return reranked_candidates

    def merge_schema_candidates(self, old_schema_candidates: List[Dict[str, Any]], new_schema_candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
            合并模式链接结果
            - 将新的模式链接结果合并到旧的模式链接结果中
            - 去重：如果存在相同的表名、列名，则将samples进行合并；如果不存在，则直接插入
        """
        if not old_schema_candidates:
            return new_schema_candidates
        old_schema_candidates_dict = {candidate["table_name"] + "." + candidate["column_name"]: candidate for candidate in old_schema_candidates}
        for new_candidate in new_schema_candidates:
            key = new_candidate["table_name"] + "." + new_candidate["column_name"]
            if key in old_schema_candidates_dict:
                old_schema_candidates_dict[key]["samples"] += new_candidate["samples"]
                old_schema_candidates_dict[key]["samples"] = list(set(old_schema_candidates_dict[key]["samples"]))
            else:
                old_schema_candidates_dict[key] = new_candidate
        return list(old_schema_candidates_dict.values())

    def get_added_columns_message(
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
            获取新增列的描述信息
            - 根据旧模式和新模式，返回新增列的描述信息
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

        added_msg = self.get_added_columns_message(old_schema_candidates, new_schema_candidates)
        if len(old_schema_candidates) == 0 and len(new_schema_candidates) > 0:
            base = f"模式链接完成，检索到 {len(new_schema_candidates)} 个候选模式。"
            state["schema_update_message"] = f"{base}"
        elif len(old_schema_candidates) > 0 and len(new_schema_candidates) > 0:
            base = f"模式链接完成，检索到 {len(new_schema_candidates)} 个候选模式。"
            state["schema_update_message"] = f"{base} {added_msg}" if added_msg else base
        else:
            state["schema_update_message"] = "模式链接完成，但未检索到候选模式。请检查数据源配置或问题描述。"
            
        return f"新增列：{', '.join(added)}。"

    async def link(self, state: NL2SQLState) -> NL2SQLState:
        """
            链接
            - 根据分词结果进行链接
            - 根据分词结果进行链接 
        """
        query = state.get("retrieve_query", [])[-1]
        if not query or not query.strip():
            return state
        
        result, usage = await self.query_rewriting_and_tokenize(query)
        state["usage"] = update_usage_in_state(state, usage)

        dense_candidates = await self.dense_semantic_retrieval(result.rewritten_query)
        token_texts = [t.text for t in result.tokens]
        sparse_candidates = await self.sparse_evidence_matching(token_texts)

        reranked_candidates, added_meg = await self.evidence_guided_fusion_and_ranking(result.tokens, dense_candidates, sparse_candidates)

        state["schema_candidates"] = reranked_candidates
        state["schema_update_message"] = added_meg

        datasource = DataSourceService.get_by_id(self.datasource_id)
        # 先将候选转换为 M-Schema 格式，再转换为提示词字符串
        m_schema = MSchema.convert_to_m_schema(reranked_candidates)
        state["M_schema_str"] = MSchema.convert_m_schema_to_prompt(m_schema, datasource.database_name, datasource.description)
        return state