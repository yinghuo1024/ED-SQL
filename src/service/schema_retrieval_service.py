"""
模式检索服务
负责从 Milvus 向量数据库中检索相关的模式信息（表、列）
"""
import logging
from typing import Any, Dict, List, Optional
from threading import Lock

from src.core.embedding import get_embedding_model

from .sample_service import SampleService
from .datasource_service import DataSourceService
from .schema_vectorization_service import SchemaVectorizationService

class SchemaRetrievalService:
    """
        模式检索服务类
        1. 混合向量检索
        2. 元信息检索
        
    """
    # 类级别的连接缓存：按 datasource_id 缓存 SchemaVectorizationService 实例
    _service_cache: Dict[int, SchemaVectorizationService] = {}
    _cache_lock = Lock()

    def __init__(self):
        self.logger = logging.getLogger(__name__)

    @classmethod
    def _get_or_create_service(cls, datasource_id: int) -> SchemaVectorizationService:
        """
        获取或创建 SchemaVectorizationService 实例（带缓存）
        
        Args:
            datasource_id: 数据源ID
            
        Returns:
            SchemaVectorizationService: 向量化服务实例
        """
        # 先检查缓存
        with cls._cache_lock:
            if datasource_id in cls._service_cache:
                return cls._service_cache[datasource_id]
        
        # 缓存未命中，创建新实例
        datasource = DataSourceService.get_by_id(datasource_id)
        if not datasource:
            raise ValueError(f"数据源 {datasource_id} 不存在")
        
        service = SchemaVectorizationService(collection_name=datasource.name)
        
        # 存入缓存
        with cls._cache_lock:
            cls._service_cache[datasource_id] = service
        
        return service

    @classmethod
    def clear_cache(cls, datasource_id: Optional[int] = None):
        """
        清除连接缓存
        
        Args:
            datasource_id: 如果指定，只清除该数据源的缓存；否则清除所有缓存
        """
        with cls._cache_lock:
            if datasource_id is not None:
                if datasource_id in cls._service_cache:
                    service = cls._service_cache[datasource_id]
                    service.close()
                    del cls._service_cache[datasource_id]
            else:
                # 清除所有缓存
                for service in cls._service_cache.values():
                    service.close()
                cls._service_cache.clear()

    def _normalize_milvus_result(self,item: Dict[str, Any]) -> Dict[str, Any]:
        """
        统一 Milvus 返回结果结构为“扁平字典”，便于后续融合/去重/展示。
        """
        entity = item.get("entity")

        metadata = entity.get("metadata")
        result = {
            "id": entity.get("id"),
            "table_name": entity.get("table_name"),
            "column_name": entity.get("column_name"),
            "score": item.get("score"),
        }
        
        if isinstance(metadata, dict):
            for k in [
                "table_name_cn",
                "table_comment",
                "column_name_cn",
                "column_comment",
                "sample_type",
                "value",
            ]:
                if k not in result and k in metadata:
                    result[k] = metadata.get(k)

        return result
    def _rrf_fuse(
        self,
        dense_results: List[Dict[str, Any]],
        sparse_results: List[Dict[str, Any]],
        limit: int,
        k: int = 60,
    ) -> List[Dict[str, Any]]:
        """
        使用 RRF（Reciprocal Rank Fusion）对两个检索列表做融合排序。

        RRF 能避免不同检索方式分数尺度不一致的问题，更稳健。

        return: List[Dict[str, Any]]

        例如：{
            "id": "1",
            "table_name": "table_name",
            "table_name_cn": "table_name_cn",
            "table_comment": "table_comment",
            "column_name": "column_name",
            "column_name_cn": "column_name_cn",
            "column_comment": "column_comment",
            "samples": ["value1", "value2", "value3"],
        }

        """
        def _id_of(x: Dict[str, Any]) -> Optional[str]:
            v = x.get("id")
            return str(v) if v is not None else None

        # 记录每个 id 的融合分
        fused_score: Dict[str, float] = {}
        payload: Dict[str, Dict[str, Any]] = {}

        # 规则：
        # - sample_type == "column"：与 dense 的 id 一致，参与 RRF 融合排序
        # - sample_type != "column"：不参与 RRF，只用于补充 samples，不影响排序
        column_sparse_results: List[Dict[str, Any]] = []
        else_sparse_results: List[Dict[str, Any]] = []

        for r in sparse_results:
            if r.get("sample_type") == "column":
                column_sparse_results.append(r)
            else:
                else_sparse_results.append(r)

        def _accumulate(results: List[Dict[str, Any]], source: str) -> None:
            for rank, r in enumerate(results, start=1):
                rid = _id_of(r)
                if not rid:
                    continue
                fused_score[rid] = fused_score.get(rid, 0.0) + 1.0 / (k + rank)
                if rid not in payload:
                    payload[rid] = r
                # 记录来源分数（便于调试/观察）
                if source == "dense":
                    payload[rid]["dense_score"] = r.get("score", 0.0)
                else:
                    payload[rid]["sparse_score"] = r.get("score", 0.0)

        _accumulate(dense_results, "dense")
        _accumulate(column_sparse_results, "sparse")

        # 构造最终列表
        fused: List[Dict[str, Any]] = []
        for rid, s in fused_score.items():
            item = payload[rid]
            item["score"] = s
            item["fuse_method"] = "rrf"
            fused.append(item)

        fused.sort(key=lambda x: x.get("score", 0.0), reverse=True)

        # 将非 column 的 sparse 结果作为 samples 补充，不改变排序
        if else_sparse_results:
            # 先给 fused 初始化 samples
            for f in fused:
                if not isinstance(f.get("samples"), list):
                    f["samples"] = []

            # 通过 (table_name, column_name) 归并 samples
            fused_key_map: Dict[tuple, Dict[str, Any]] = {}
            for f in fused:
                fused_key_map[(f.get("table_name"), f.get("column_name"))] = f

            for r in else_sparse_results:
                key = (r.get("table_name"), r.get("column_name"))
                target = fused_key_map.get(key)
                if not target:
                    continue
                v = r.get("value")
                if v is not None:
                    target["samples"].append(v)

        # 如果 dense/column 都没有命中，但 else_sparse 有命中：不做 RRF，直接按列聚合返回
        if not fused and else_sparse_results:
            grouped: Dict[tuple, Dict[str, Any]] = {}
            for r in else_sparse_results:
                key = (r.get("table_name"), r.get("column_name"))
                if key not in grouped:
                    table_and_column = SampleService.get_table_and_column_from_id(r.get("id"))
                    grouped[key] = {
                        "id": r.get("id"),
                        "table_name": r.get("table_name"),
                        "column_name": r.get("column_name"),
                        "table_name_cn": table_and_column.get("table_name_cn", ""),
                        "table_comment": table_and_column.get("table_comment", ""),
                        "column_name_cn": table_and_column.get("column_name_cn", ""),
                        "column_comment": table_and_column.get("column_comment", ""),
                        "samples": []
                    }
                v = r.get("value")
                if v is not None:
                    grouped[key]["samples"].append(v)
                # score 取 max
                grouped[key]["score"] = max(grouped[key].get("score", 0.0), r.get("score", 0.0) or 0.0)

            fallback = list(grouped.values())
            fallback.sort(key=lambda x: x.get("score", 0.0), reverse=True)
            return fallback[: max(limit, 0)]

        return fused[: max(limit, 0)]

    def _format_result(self, item: Dict[str, Any]) -> Dict[str, Any]:
        """
        将内部检索结果统一裁剪为对外返回格式：
        {
            "id": ...,
            "table_name": ...,
            "table_name_cn": ...,
            "table_comment": ...,
            "column_name": ...,
            "column_name_cn": ...,
            "column_comment": ...,
            "samples": [...],
        }

        说明：
        - 会丢弃 score/dense_score/sparse_score/metadata 等内部字段
        - 对缺失的中英文名/注释字段，尝试通过 SampleService.get_table_and_column_from_id 补全
        - samples 字段始终返回 list
        """
        rid = item.get("id")
        table_name = item.get("table_name")
        column_name = item.get("column_name")

        table_name_cn = item.get("table_name_cn", "")
        table_comment = item.get("table_comment", "")
        column_name_cn = item.get("column_name_cn", "")
        column_comment = item.get("column_comment", "")

        sample_type = item.get("sample_type", "")
        samples = ""
        if sample_type and sample_type != "column":
            samples = item.get("value", "")
            table_and_column = SampleService.get_table_and_column_from_id(rid)
            table_name_cn = table_and_column.get("table_name_cn", "")
            table_comment = table_and_column.get("table_comment", "")
            column_name_cn = table_and_column.get("column_name_cn", "")
            column_comment = table_and_column.get("column_comment", "")
            rid = str(table_and_column.get("id"))

        score = item.get("score", 0.0)

        return {
            "id": rid,
            "table_name": table_name,
            "table_name_cn": table_name_cn,
            "table_comment": table_comment,
            "column_name": column_name,
            "column_name_cn": column_name_cn,
            "column_comment": column_comment,
            "samples": samples,
            "score": score,
        }

    def _format_results(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return [self._format_result(it) for it in (items or [])]

    
    def search(
        self,
        datasource_id: int,
        query: str,
        limit: int = 20,
        use_dense: bool = True,
        use_sparse: bool = True,
        dense_top_k: Optional[int] = None,
        sparse_top_k: Optional[int] = None,
        output_fields: Optional[List[str]] = ["id", "table_name", "column_name", "metadata"],
    ) -> List[Dict[str, Any]]:
        """
        统一检索入口：默认执行 dense + sparse，并做去重融合排序。

        Args:
            datasource_id: 数据源ID
            query: 查询文本
            limit: 返回数量
            use_dense: 是否启用稠密检索
            use_sparse: 是否启用稀疏检索
            dense_top_k: 稠密检索 top_k（默认等于 limit）
            sparse_top_k: 稀疏检索 top_k（默认等于 limit）
            output_fields: Milvus 返回字段（默认 ["*"]）

        Returns:
            融合后的 schema 结果列表
        """
        logger = logging.getLogger(__name__)

        if not query or not query.strip():
            return []

        dense_top_k = dense_top_k or limit
        sparse_top_k = sparse_top_k or limit

        dense_results: List[Dict[str, Any]] = []
        sparse_results: List[Dict[str, Any]] = []

        # 使用缓存的连接，避免频繁创建和关闭
        vectorization_service = self._get_or_create_service(datasource_id)
        try:

            embedding_model = get_embedding_model()

            if use_dense:
                dense_vecs = embedding_model.get_dense_embedding([query])
                query_vector = dense_vecs[0] if dense_vecs else []
                if query_vector:
                    dense_results = vectorization_service.vector_service.hybrid_search(
                        query_vector=query_vector,
                        top_k=dense_top_k,
                        weights={"embedding_table_name": 0.2, "embedding_table_comment": 0.2, "embedding_column_name": 0.3, "embedding_column_comment": 0.3},
                        output_fields=output_fields or ["*"],
                    )
                    normalized_dense: List[Dict[str, Any]] = []
                    for r in dense_results:
                        if isinstance(r, dict):
                            r["retrieval_type"] = "dense"
                        nr = self._normalize_milvus_result(r)
                        normalized_dense.append(nr)
                    dense_results = normalized_dense

            if use_sparse:
                sparse_vecs = embedding_model.get_sparse_embedding([query])
                sparse_query_vector = sparse_vecs[0] if sparse_vecs else {}
                if sparse_query_vector:
                    sparse_results = vectorization_service.sparse_service.search_by_sparse_vector(
                        query_vector=sparse_query_vector,
                        top_k=sparse_top_k,
                        output_fields=output_fields or ["*"],
                    )
                    normalized_sparse: List[Dict[str, Any]] = []
                    for r in sparse_results:
                        if isinstance(r, dict):
                            r["retrieval_type"] = "sparse"
                        nr = self._normalize_milvus_result(r)
                        normalized_sparse.append(nr)
                    sparse_results = normalized_sparse

            # 只启用其中一种时，直接返回（并做基础去重）
            if use_dense and not use_sparse:
                return self._format_results(self._dedupe_by_id(dense_results)[:limit])
            if use_sparse and not use_dense:
                return self._format_results(self._dedupe_by_id(sparse_results)[:limit])

            # 两种都启用：用 RRF 融合（按 id 去重）
            fused = self._rrf_fuse(
                dense_results=dense_results,
                sparse_results=sparse_results,
                limit=limit,
            )
            logger.info(
                "数据源 %s 检索完成：dense=%s sparse=%s fused=%s",
                datasource_id,
                len(dense_results),
                len(sparse_results),
                len(fused),
            )
            return self._format_results(fused)
        except Exception as e:
            logger.error("模式信息检索失败: %s", e, exc_info=True)
            raise
        # 注意：不再在 finally 中关闭连接，因为连接已被缓存复用


    def _dedupe_by_id(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        seen: set[str] = set()
        out: List[Dict[str, Any]] = []
        for it in items:
            rid = it.get("id")
            if rid is None:
                out.append(it)
                continue
            rid_s = str(rid)
            if rid_s in seen:
                continue
            seen.add(rid_s)
            out.append(it)
        return out

    def search_schema_from_dense(
        self,
        datasource_id: int,
        query: str,
        limit: int = 10,
    ) -> List[Dict]:
        """
        稠密（多维）检索相关的模式信息。
        
        Args:
            datasource_id: 数据源ID
            query: 查询文本
            limit: 返回结果数量限制
            
        Returns:
            检索结果列表，每个结果包含表名、列名、相似度等信息
        """
        return self.search(
            datasource_id=datasource_id,
            query=query,
            limit=limit,
            use_dense=True,
            use_sparse=False,
        )
    
    def search_schema_from_sparse(
        self,
        datasource_id: int,
        query: str,
        limit: int = 5
    ) -> List[Dict]:
        """
        稀疏检索相关的表信息（按表名去重后返回）。
        
        Args:
            datasource_id: 数据源ID
            query: 查询文本
            limit: 返回结果数量限制
            
        Returns:
            表信息列表
        """
        return self.search(
            datasource_id=datasource_id,
            query=query,
            limit=limit,
            use_dense=False,
            use_sparse=True,
        )

    