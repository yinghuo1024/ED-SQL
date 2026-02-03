from typing import Any, Dict, List, Optional

from pymilvus import (
    AnnSearchRequest,
    CollectionSchema,
    DataType,
    FieldSchema,
    Function,
    FunctionType,
)
from pymilvus.milvus_client import IndexParams

from .milvus_base import BaseMilvusService


class MilvusHybridService(BaseMilvusService):
    """
    Milvus多维稠密向量构建和检索服务类
    
    职责：
    1. 支持定义多个向量字段（多维向量）
    2. 批量生成向量嵌入并插入到 Milvus
    3. 支持多维向量的加权混合检索
    4. 管理向量字段的索引和配置
    5. 支持元信息存储和数据库 schema 变化检测与同步
    
    使用示例：
        # 初始化服务
        service = MilvusHybridService(
            collection_name="my_collection",
            vector_fields=["embedding_field1", "embedding_field2"],
            embedding_dim=1024,
            id_field="id",
            scalar_fields=["name", "description"]
        )
        
        # 构建并插入向量
        data = [
            {
                "id": "1",
                "name": "文档1",
                "description": "这是文档1的描述",
                "texts": {
                    "embedding_field1": "文档1的标题",
                    "embedding_field2": "文档1的完整内容"
                },
                "metadata": {
                    "name": "文档1",
                    "description": "这是文档1的描述"
                }
            }
        ]
        service.insert_vectors(data)
        
        # 多维向量检索
        query_vector = [0.1] * 1024  # 所有向量字段使用相同的查询向量
        weights = {"embedding_field1": 0.6, "embedding_field2": 0.4}
        results = service.hybrid_search(
            query_vector=query_vector,
            weights=weights,
            top_k=10
        )
    """

    def __init__(
        self,
        collection_name: Optional[str] = None,
        vector_fields: Optional[List[str]] = None,
        embedding_dim: int = 1024,
        id_field: str = "id",
        scalar_fields: Optional[List[Dict[str, Any]]] = None,
        vector_weights: Optional[Dict[str, float]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """
        初始化多维向量服务
        
        Args:
            collection_name: 集合名称
            vector_fields: 向量字段名称列表，例如 ["embedding_field1", "embedding_field2"]
            embedding_dim: 向量维度，默认 1024
            id_field: 主键字段名称，默认 "id"
            scalar_fields: 标量字段定义列表，每个字段为字典，包含 name, dtype, max_length 等
            vector_weights: 向量字段的默认权重，例如 {"embedding_field1": 0.6, "embedding_field2": 0.4}
            metadata: 可选的元数据字典
        """
        super().__init__(collection_name=collection_name)
        
        # 向量字段配置
        self.vector_fields: List[str] = vector_fields or []
        if not self.vector_fields:
            raise ValueError("vector_fields 不能为空，至少需要一个向量字段")
        
        # 向量维度
        self.embedding_dim: int = embedding_dim
        
        # 字段配置
        self.id_field: str = id_field
        self.scalar_fields: List[Dict[str, Any]] = scalar_fields or []
        
        # 向量权重（用于混合检索）
        self.vector_weights: Dict[str, float] = vector_weights or {}
        if not self.vector_weights:
            # 如果没有指定权重，使用平均权重
            weight = 1.0 / len(self.vector_fields)
            self.vector_weights = {field: weight for field in self.vector_fields}
        
        # 用户提供的元信息
        self.metadata: Dict[str, Any] = metadata or {}
        
        # 验证并归一化权重
        self._normalize_weights()

    def _normalize_weights(self) -> None:
        """归一化向量权重，确保总和为 1.0"""
        total_weight = sum(self.vector_weights.values())
        if abs(total_weight - 1.0) > 1e-6:
            self.logger.warning(
                f"向量权重总和不为 1.0（当前为 {total_weight}），将自动归一化"
            )
            # 归一化权重
            self.vector_weights = {
                field: weight / total_weight
                for field, weight in self.vector_weights.items()
            }

    def _validate_vector_data(self, data: List[Dict[str, Any]]) -> None:
        """
        验证多维向量数据格式
        
        Args:
            data: 数据列表
            
        Raises:
            ValueError: 如果数据格式不正确
        """
        for i, item in enumerate(data):
            if self.id_field not in item:
                raise ValueError(f"数据项 {i} 缺少必需的字段 '{self.id_field}'")
            
            # 验证所有向量字段都存在且维度正确
            for field_name in self.vector_fields:
                if field_name not in item:
                    raise ValueError(f"数据项 {i} 缺少向量字段 '{field_name}'")
                vector = item[field_name]
                if not isinstance(vector, list):
                    raise ValueError(
                        f"数据项 {i} 的向量字段 '{field_name}' 必须是列表类型"
                    )
                if len(vector) != self.embedding_dim:
                    raise ValueError(
                        f"数据项 {i} 的向量字段 '{field_name}' 维度不正确："
                        f"期望 {self.embedding_dim}，实际 {len(vector)}"
                    )

    def _create_collection_schema(self) -> CollectionSchema:
        """
        创建包含多个向量字段的 Collection Schema
        
        Returns:
            CollectionSchema 对象
        """
        fields = []
        
        # 主键字段
        fields.append(self._create_primary_key_field(self.id_field))
        
        # 标量字段（使用基类的辅助方法）
        fields.extend(self._create_scalar_fields(self.scalar_fields))
        
        # 多个向量字段
        for field_name in self.vector_fields:
            fields.append(
                FieldSchema(
                    name=field_name,
                    dtype=DataType.FLOAT_VECTOR,
                    dim=self.embedding_dim,
                )
            )

        schema = CollectionSchema(
            fields=fields,
            description=f"Multi-dimensional vector collection: {self.collection_name}",
            enable_dynamic_field=True,  # 允许动态字段
            metadata=self.metadata,
        )

        return schema

    def _create_index_params(self) -> IndexParams:
        """
        创建索引参数
        """
        index_params = IndexParams()
        for field_name in self.vector_fields:
            index_params.add_index(
                field_name=field_name,
                index_type="IVF_FLAT",
                index_name=f"{field_name}_index",
                metric_type="IP",
                params={"nlist": self.embedding_dim},
            )
        return index_params
    
    def connect(self) -> None:
        """
        连接 Milvus 并确保集合和索引存在
        """
        super().connect()

    def insert_vectors(
        self,
        data: List[Dict[str, Any]],
        batch_size: int = 100,
    ) -> None:
        """
        批量插入多维向量数据
        
        Args:
            data: 数据列表，每个元素为字典，包含：
                - id: 主键值（必需）
                - 向量字段名作为键，值为向量列表（必需）
                - 其他标量字段的键值对（可选）
            batch_size: 批处理大小，默认 100
            
        Example:
            data = [
                {
                    "id": "1",
                    "name": "文档1",
                    "embedding_field1": [0.1] * 1024,
                    "embedding_field2": [0.2] * 1024
                }
            ]
            
        Note:
            数据中的向量字段应该已经预先计算好，而不是文本。
            如果需要从文本生成向量，请在使用此方法前先处理数据。
        """
        if not self.client:
            self.connect()
        
        if not data:
            self.logger.warning("插入数据为空，跳过")
            return
        
        # 验证数据格式
        self._validate_vector_data(data)
        
        self.logger.info(f"开始插入 {len(data)} 条多维向量数据...")
        
        # 分批处理
        for batch_start in range(0, len(data), batch_size):
            batch_end = min(batch_start + batch_size, len(data))
            batch_data = data[batch_start:batch_end]
            batch_num = batch_start // batch_size + 1
            total_batches = (len(data) + batch_size - 1) // batch_size
            
            try:
                self.logger.debug(
                    f"处理第 {batch_num}/{total_batches} 批（{len(batch_data)} 条数据）..."
                )
                
                # 批量插入（使用 batch_data 而不是 data）
                self.client.insert(
                    collection_name=self.collection_name, data=batch_data
                )
                
                self.logger.debug(f"✅ 第 {batch_num}/{total_batches} 批插入完成")
                
            except Exception as e:
                self.logger.error(f"❌ 第 {batch_num}/{total_batches} 批插入失败: {e}", exc_info=True)
                raise RuntimeError(f"批量插入失败: {e}") from e
        
        self.logger.info(f"✅ 成功插入 {len(data)} 条多维向量数据")

    def _create_ann_search_request(
        self,
        vector: List[float],
        field_name: str,
        top_k: int = 10,
        param: Optional[Dict[str, Any]] = None,
        expr: Optional[str] = None,
        expr_params: Optional[Dict[str, Any]] = None,
    ) -> AnnSearchRequest:
        """
        创建 ANN 检索请求
        
        Args:
            vector: 查询向量
            field_name: 向量字段名
            top_k: 返回 top k 个结果
            param: 检索参数，默认 {"nprobe": 10}
            expr: 可选过滤表达式（Milvus boolean expr）
            expr_params: 可选表达式参数
            
        Returns:
            AnnSearchRequest 对象
        """
        if param is None:
            param = {"nprobe": 10}
        
        search_param = {
            "data": [vector],
            "anns_field": field_name,
            "param": param,
            "limit": top_k,
            "expr": expr,
            "expr_params": expr_params,
        }
        return AnnSearchRequest(**search_param)

    def _create_rrf_reranker(self, top_k: int = 20) -> Function:
        """
        创建 RRF 重排序器
        
        Args:
            top_k: 返回 top k 个结果
            
        Returns:
            Function 对象
        """
        return Function(
            name="rrf",
            input_field_names=[],  # 必须为空列表
            function_type=FunctionType.RERANK,
            params={"reranker": "rrf", "k": top_k},
        )

    def hybrid_search(
        self,
        query_vector: List[float],
        weights: Optional[Dict[str, float]] = None,
        top_k: int = 10,
        output_fields: Optional[List[str]] = None,
        filter_expr: Optional[str] = None,
        search_params: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> List[Dict[str, Any]]:
        """
        执行多维向量的加权混合检索
        
        Args:
            query_vector: 查询向量，将用于所有向量字段的检索（所有向量字段使用相同的查询向量）
            weights: 向量字段的权重，如果为 None 则使用默认权重
            top_k: 返回 top k 个结果
            output_fields: 返回的字段列表，如果为 None 则返回所有字段
            filter_expr: 可选的过滤表达式
            search_params: 每个向量字段的检索参数，键为字段名，值为参数字典
            
        Returns:
            搜索结果列表，每个元素包含字段值和相似度分数
            
        Raises:
            ValueError: 如果参数验证失败
        """
        if not self.client:
            self.connect()
        
        # 验证 top_k
        if top_k <= 0:
            raise ValueError(f"top_k 必须大于 0，当前值: {top_k}")
        
        # 验证查询向量
        if not query_vector:
            raise ValueError("query_vector 不能为空")
        
        # 验证向量维度
        if len(query_vector) != self.embedding_dim:
            raise ValueError(
                f"query_vector 的向量维度不匹配：期望 {self.embedding_dim}，实际 {len(query_vector)}"
            )
        
        # 使用指定的权重或默认权重
        if weights is None:
            weights = self.vector_weights.copy()
        else:
            # 验证权重字段与向量字段匹配
            invalid_fields = [f for f in weights.keys() if f not in self.vector_fields]
            if invalid_fields:
                self.logger.warning(
                    f"权重中包含未知的向量字段 {invalid_fields}，将被忽略"
                )
                weights = {f: w for f, w in weights.items() if f in self.vector_fields}
            
            # 归一化权重
            total_weight = sum(weights.values())
            if abs(total_weight - 1.0) > 1e-6 and total_weight > 0:
                weights = {field: w / total_weight for field, w in weights.items()}
        
        # 创建多个 ANN 检索请求
        requests = []
        default_params = {"nprobe": 10}
        for field_name in self.vector_fields:
            field_params = (
                search_params.get(field_name, default_params) 
                if search_params 
                else default_params
            )
            search_request = self._create_ann_search_request(
                vector=query_vector,
                field_name=field_name,
                top_k=top_k,
                param=field_params,
                expr=filter_expr,
            )
            requests.append(search_request)
        
        try:
            # 执行混合检索
            results = self.client.hybrid_search(
                collection_name=self.collection_name,
                reqs=requests,
                ranker=self._create_rrf_reranker(top_k=top_k),
                limit=top_k,
                output_fields=output_fields or ["*"],
            )
            
            # 处理搜索结果
            # hybrid_search 返回的是一个列表，每个元素对应一个查询请求的结果列表
            # 由于使用了 RRF 重排序器，最终结果已经合并和排序
            return self._process_hybrid_search_results(results, top_k)
            
        except Exception as e:
            self.logger.error(f"❌ 混合检索失败: {e}", exc_info=True)
            raise RuntimeError(f"混合检索失败: {e}") from e

    def _process_hybrid_search_results(
        self, 
        results: List[List[Any]], 
        top_k: int
    ) -> List[Dict[str, Any]]:
        """
        处理混合检索结果，去重并排序
        
        Args:
            results: 混合检索返回的结果列表
            top_k: 返回的最大结果数
            
        Returns:
            处理后的搜索结果列表
        """
        search_results = []
        seen_ids = set()  # 用于去重
        
        # 遍历所有查询请求的结果
        for hit_list in results:
            for hit in hit_list:
                # 处理不同的返回格式
                result_dict = self._extract_result_dict(hit)
                
                # 添加分数
                score = getattr(hit, "score", 0.0) if hasattr(hit, "score") else result_dict.get("score", 0.0)
                result_dict["score"] = score
                
                # 去重：基于 id 字段
                result_id = result_dict.get(self.id_field) or result_dict.get("id")
                if result_id and result_id not in seen_ids:
                    seen_ids.add(result_id)
                    search_results.append(result_dict)
                elif not result_id:
                    # 如果没有 id，直接添加（可能重复）
                    search_results.append(result_dict)
        
        # 按分数降序排序（RRF 已经排序，但为了确保顺序）
        search_results.sort(key=lambda x: x.get("score", 0.0), reverse=True)
        
        # 限制返回 top_k 个结果
        return search_results[:top_k]

    @staticmethod
    def _extract_result_dict(hit: Any) -> Dict[str, Any]:
        """
        从 hit 对象中提取结果字典
        
        Args:
            hit: 搜索结果对象
            
        Returns:
            结果字典
        """
        if hasattr(hit, "entity"):
            # 如果 hit 有 entity 属性，使用它
            return hit.entity if isinstance(hit.entity, dict) else {"entity": hit.entity}
        elif isinstance(hit, dict):
            # 如果 hit 本身就是字典
            return hit.copy()
        else:
            # 其他情况，包装为字典
            return {"entity": hit}
