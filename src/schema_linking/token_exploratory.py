"""
Evidence-driven Role-aware Exploratory Schema Linking
中文：基于证据驱动的角色感知自探索模式链接方法

Token-Exploratory Schema Linking (TESL)
中文：分词自探索式模式链接方法

模式链接使用混合检索（稠密 + 稀疏），原理以语义相似度为主：稠密检索基于向量语义匹配，稀疏检索补充关键词召回，二者融合后做角色感知评分与重排序。

1. 分词
2. 剪枝
3. 检索融合（混合检索）
4. 重排序（与问题重排序）
"""
import numpy as np
from typing import Any, Dict, List, Tuple


from src.core.llms import get_llm_by_type
from src.core.embedding import get_embedding_model
from src.core.rerank import get_rerank_model
from src.prompts.template import apply_system_prompt_template, get_prompt_lang
from src.graph.state import Token, Tokens, NL2SQLState
from src.service.datasource_service import DataSourceService
from src.service.schema_retrieval_service import SchemaRetrievalService

from .m_schema import MSchema
from ..utils import (
    extract_usage_from_response, 
    update_usage_in_state,
)

class TokenExploratorySchemaLinking():

    def __init__(self, datasource_id: int | None = None):
        self.datasource_id = datasource_id
        self.pruning_threshold = 0.1
        self.retrieval_service = SchemaRetrievalService()
        self.embedding_service = get_embedding_model()
        self.rerank = get_rerank_model()
        self.top_k = 20

    async def semantic_tokenize_and_role_assign(self, query: str) -> List[Token]:
        """
            - 使用 LLM 对问题进行语义感知分词
            - 分词粒度以“语义职责一致”为准，而非词法
            - 同时输出：
                分词的语义角色
                分词在整体查询中的重要性权重
            该函数只提供软先验信号，不做任何硬裁决
        """
        if not query or not query.strip():
            return []
        
        llm = get_llm_by_type("basic")
        # 显式指定使用 function_calling 方法，避免 json_schema 方法不支持的警告
        structured_llm = llm.with_structured_output(Tokens, method="function_calling")
        
        user_prompt = f"""
            {query}
        """
        system_prompt = apply_system_prompt_template("token", {})
        system_message = {"role": "system", "content": system_prompt}
        user_message = {"role": "user", "content": user_prompt}
        
        messages = [system_message, user_message]
        response = await structured_llm.ainvoke(messages)
        usage = extract_usage_from_response(response)

        return response.tokens, usage
    
    def compute_alpha_q(
        self,
        query: str,
        tokens: List[str],
        eps: float = 1e-12
    ) -> float:
        """
        Compute alpha_Q based on entropy of query-level similarity distribution.

        Args:
            query_emb: (d,) embedding of the full query
            column_embs: (N, d) embeddings of candidate columns
            eps: numerical stability

        Returns:
            alpha_Q in [0, 1]
        """
        # 0. embed query and tokens
        query_emb_list = self.embedding_service.get_dense_embedding([query])
        column_embs_list = self.embedding_service.get_dense_embedding(tokens)
        
        # 转换为 numpy 数组并确保正确的形状
        query_emb = np.array(query_emb_list[0])  # (1024,) 或 (1, 1024)
        column_embs = np.array(column_embs_list)  # (N, 1024)
        
        # 确保 query_emb 是一维数组
        if query_emb.ndim > 1:
            query_emb = query_emb.flatten()

        # 1. cosine similarity: s_i = sim(q, c_i)
        query_norm = np.linalg.norm(query_emb)
        column_norms = np.linalg.norm(column_embs, axis=1)

        # 计算点积：column_embs (N, 1024) @ query_emb (1024,) -> (N,)
        sims = np.dot(column_embs, query_emb) / (column_norms * query_norm + eps)

        # 2. softmax to obtain probability distribution
        exp_sims = np.exp(sims - np.max(sims))  # stability trick
        probs = exp_sims / (np.sum(exp_sims) + eps)

        # 3. entropy of similarity distribution
        entropy = -np.sum(probs * np.log(probs + eps))

        # 4. normalized entropy → alpha_Q
        max_entropy = np.log(len(probs))
        alpha_q = 1.0 - entropy / (max_entropy + eps)

        # clip for safety
        alpha_q = float(np.clip(alpha_q, 0.0, 1.0))

        return alpha_q

    def token_pruning(self, query: str, tokens: List[Token]) -> List[Token]:
        """
            对分词结果进行剪枝
            - 根据以下规则筛选分词：
                token.weight > τ
                token.role ∈ {VALUE, SCHEMA, METRIC}
            - FUNCTION / OTHER 默认不触发完整检索流程
            - 阈值 τ 为经验参数，用于控制噪声与计算量
            
        Args:
            tokens: 待剪枝的 token 列表
            query: 可选的查询文本，用于计算相似度权重
        """
        if tokens is None or len(tokens) == 0:
            return []
        
        filtered_tokens = []
        for token in tokens:
            # 将 role 转换为小写再进行校验
            role_lower = str(token.role).lower()
            # 只保留：weight > τ 且 role ∈ {value, schema, metric} 的 token
            if token.weight >= self.pruning_threshold and role_lower in ["value", "schema"]:
                filtered_tokens.append(token)

        # 计算 query 的权重
        if filtered_tokens:
            query_weight = self.compute_alpha_q(query, [token.text for token in filtered_tokens])
            filtered_tokens.append(Token(text=query, weight=query_weight, role="query"))
        else:
            filtered_tokens.append(Token(text=query, weight=1.0, role="query"))
    
        return filtered_tokens

    def dense_schema_retrieve(self, tokens: List[Token], top_k: int = 20) -> Dict[str, List[Dict[str, Any]]]:
        """
            稠密检索
            - 根据分词结果进行稠密检索
            - 每个分词返回 top_k 个候选结果
        """
        if not tokens:
            return {}
        
        dense_candidates = {}
        for token in tokens:
            candidates = self.retrieval_service.search_schema_from_dense(
                datasource_id=self.datasource_id, 
                query=token.text, 
                limit=top_k
            )
            dense_candidates[token.text] = candidates
        
        return dense_candidates

    def sparse_schema_retrieve(self, tokens: List[Token], top_k: int = 20) -> Dict[str, List[Dict[str, Any]]]:
        """
            稀疏检索
            - 根据分词结果进行稀疏检索
            - 每个分词返回 top_k 个候选结果
        """
        if not tokens:
            return {}
        
        sparse_candidates = {}
        for token in tokens:
            candidates = self.retrieval_service.search_schema_from_sparse(
                datasource_id=self.datasource_id, 
                query=token.text, 
                limit=top_k
            )
            sparse_candidates[token.text] = candidates
        
        return sparse_candidates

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

    async def link(self, state: NL2SQLState) -> NL2SQLState:
        """
            链接
            - 根据分词结果进行链接
            - 根据分词结果进行链接 
        """
        query = state.get("retrieve_query", [])[-1]
        if not query or not query.strip():
            return state
        
        tokens, usage = await self.semantic_tokenize_and_role_assign(query)
        old_tokens = state.get("tokens", [])
        state["tokens"] = old_tokens + tokens
        state["usage"] = update_usage_in_state(state, usage)

        pruned_tokens = self.token_pruning(query, tokens)
        old_pruned_tokens = state.get("pruned_tokens", [])
        state["pruned_tokens"] = old_pruned_tokens + pruned_tokens

        dense_candidates = self.dense_schema_retrieve(pruned_tokens)
        sparse_candidates = self.sparse_schema_retrieve(pruned_tokens)
        candidates = self.role_aware_hybrid_scoring(pruned_tokens, dense_candidates, sparse_candidates)
        evidences = self.evidence_aggregration(pruned_tokens, candidates)
        reranked_candidates = self.structure_aware_reranking(query, evidences)

        old_schema_candidates = state.get("schema_candidates", [])
        new_schema_candidates = self.merge_schema_candidates(old_schema_candidates, reranked_candidates)
        state["schema_candidates"] = new_schema_candidates

        added_msg = self.get_added_columns_message(old_schema_candidates, new_schema_candidates)
        if len(old_schema_candidates) == 0 and len(new_schema_candidates) > 0:
            base = f"模式链接完成，检索到 {len(new_schema_candidates)} 个候选模式。"
            state["schema_update_message"] = f"{base}"
        elif len(old_schema_candidates) > 0 and len(new_schema_candidates) > 0:
            base = f"模式链接完成，检索到 {len(new_schema_candidates)} 个候选模式。"
            state["schema_update_message"] = f"{base} {added_msg}" if added_msg else base
        else:
            state["schema_update_message"] = "模式链接完成，但未检索到候选模式。请检查数据源配置或问题描述。"

        datasource = DataSourceService.get_by_id(self.datasource_id)
        # 先将候选转换为 M-Schema 格式，再转换为提示词字符串
        m_schema = MSchema.convert_to_m_schema(new_schema_candidates)
        state["M_schema_str"] = MSchema.convert_m_schema_to_prompt(
            m_schema, datasource.database_name, datasource.description, datasource.type, lang=get_prompt_lang()
        )
        return state
