from typing import Any, Dict, List, Optional

from pymilvus import (
    CollectionSchema,
    DataType,
    FieldSchema, 
)
from pymilvus.milvus_client import IndexParams

from .milvus_base import BaseMilvusService


class SparseMilvusService(BaseMilvusService):
    """
    Milvus稀疏向量服务类
    
    职责：
    1. 支持 BM25 和 TF-IDF 稀疏向量构建
    2. 将稀疏向量存储到 Milvus SPARSE_FLOAT_VECTOR 字段
    3. 支持稀疏向量检索
    4. 支持与稠密向量的混合检索
    
    使用示例：
        # 初始化服务
        service = SparseMilvusService(
            collection_name="sparse_collection",
            sparse_field="sparse_vector",
            id_field="id"
        )
        
        # 使用 BM25 构建并插入稀疏向量
        documents = ["文档1内容", "文档2内容"]
        service.insert_sparse_vectors_from_texts(
            texts=documents,
            ids=["1", "2"],
            method="bm25"
        )
        
        # 稀疏向量检索
        query_text = "查询内容"
        results = service.search_by_text(
            query_text=query_text,
            top_k=10
        )
    """

    def __init__(
        self,
        collection_name: Optional[str] = None,
        sparse_field: str = "sparse_vector",
        id_field: str = "id",
        scalar_fields: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """
        初始化稀疏向量服务
        
        Args:
            collection_name: 集合名称
            sparse_field: 稀疏向量字段名称列表，例如 ["sparse_vector"]
            id_field: 主键字段名称，默认 "id"
            scalar_fields: 标量字段定义列表
            metadata: 可选的元数据列表，长度应与 texts 相同
        """
        super().__init__(collection_name=collection_name)
        
        # 向量字段配置
        self.sparse_field: str = sparse_field
        if not self.sparse_field:
            raise ValueError("sparse_field 不能为空")
        
        # 字段配置
        self.id_field: str = id_field
        self.scalar_fields: List[Dict[str, Any]] = scalar_fields or []

        # 用户提供的元信息
        self.metadata: Dict[str, Any] = metadata or {}


    def _create_collection_schema(self) -> CollectionSchema:
        """
        创建包含稀疏向量字段的 Collection Schema
        
        Returns:
            CollectionSchema 对象
        """
        fields = []
        
        # 主键字段（使用基类的辅助方法）
        fields.append(self._create_primary_key_field(self.id_field))
        
        # 标量字段（使用基类的辅助方法）
        fields.extend(self._create_scalar_fields(self.scalar_fields))
        
        # 稀疏向量字段（不需要指定维度）
        fields.append(
            FieldSchema(
                name=self.sparse_field,
                dtype=DataType.SPARSE_FLOAT_VECTOR,
            )
        )
        
        schema = CollectionSchema(
            fields=fields,
            description=f"Sparse vector collection: {self.collection_name}",
            enable_dynamic_field=True,
            metadata=self.metadata,
        )
        
        return schema

    def _create_index_params(self) -> IndexParams:
        """
        获取稀疏向量字段的索引参数
        
        返回 IndexParams 对象，包含稀疏向量索引配置
        """
        index_params = IndexParams()
        index_params.add_index(
            field_name=self.sparse_field,
            index_type="SPARSE_INVERTED_INDEX",
            index_name=f"{self.sparse_field}_index",
            metric_type="IP",
            params={"inverted_index_algo": "DAAT_MAXSCORE"},
        )
        return index_params

    def connect(self) -> None:
        """
        连接 Milvus 并确保集合和索引存在
        """
        super().connect()

    def insert_sparse_vectors(
        self,
        data: List[Dict[str, Any]],
        batch_size: int = 100,
    ) -> None:
        """
        批量插入稀疏向量数据
        
        Args:
            data: 数据列表，每个元素为字典，包含：
                - id: 主键值（必需）
                - sparse_field: 稀疏向量字典（必需，格式为 {index: weight}）
                - 其他标量字段的键值对（可选）
            batch_size: 批处理大小，默认 100
        """
        if not self.client:
            self.connect()
        
        if not data:
            self.logger.warning("插入数据为空，跳过")
            return
        
        # 验证数据格式
        self._validate_sparse_data(data)
        
        self.logger.info(f"开始插入 {len(data)} 条稀疏向量数据...")
        
        # 分批处理
        total_batches = (len(data) + batch_size - 1) // batch_size
        for batch_start in range(0, len(data), batch_size):
            batch_end = min(batch_start + batch_size, len(data))
            batch_data = data[batch_start:batch_end]
            batch_num = batch_start // batch_size + 1
            
            try:
                self.logger.debug(
                    f"处理第 {batch_num}/{total_batches} 批（{len(batch_data)} 条数据）..."
                )
                
                # 批量插入
                self.client.insert(
                    collection_name=self.collection_name, data=batch_data
                )
                
                self.logger.debug(f"✅ 第 {batch_num}/{total_batches} 批插入完成")
                
            except Exception as e:
                self.logger.error(f"❌ 第 {batch_num}/{total_batches} 批插入失败: {e}")
                raise RuntimeError(f"批量插入失败: {e}") from e
        
        self.logger.info(f"✅ 成功插入 {len(data)} 条稀疏向量数据")

    def _validate_sparse_data(self, data: List[Dict[str, Any]]) -> None:
        """
        验证稀疏向量数据格式
        
        Args:
            data: 数据列表
            
        Raises:
            ValueError: 如果数据格式不正确
        """
        for i, item in enumerate(data):
            if self.id_field not in item:
                raise ValueError(f"数据项 {i} 缺少必需的字段 '{self.id_field}'")
            
            if self.sparse_field not in item:
                raise ValueError(f"数据项 {i} 缺少稀疏向量字段 '{self.sparse_field}'")
            
            sparse_vector = item[self.sparse_field]
            if not isinstance(sparse_vector, dict):
                raise ValueError(
                    f"数据项 {i} 的稀疏向量字段 '{self.sparse_field}' 必须是字典格式"
                )

    def search_by_sparse_vector(
        self,
        query_vector: Dict[int, float],
        top_k: int = 10,
        output_fields: Optional[List[str]] = None,
        filter_expr: Optional[str] = None,
        drop_ratio_search: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """
        使用稀疏向量进行检索
        
        Args:
            query_vector: 查询稀疏向量（字典格式）
            top_k: 返回 top k 个结果
            output_fields: 返回的字段列表，如果为 None 则返回所有字段
            filter_expr: 可选的过滤表达式
            drop_ratio_search: 丢弃比例，用于性能优化，默认 0.0
            
        Returns:
            搜索结果列表
        """
        if not self.client:
            self.connect()
        
        try:
            # 执行稀疏向量搜索
            search_results = self.client.search(
                collection_name=self.collection_name,
                data=[query_vector],
                anns_field=self.sparse_field,
                search_params={"drop_ratio_search": drop_ratio_search},
                limit=top_k,
                output_fields=output_fields or ["*"],
                filter=filter_expr or "",
            )
            
            # 处理搜索结果
            return self._process_search_results(search_results)
            
        except Exception as e:
            self.logger.error(f"❌ 稀疏向量检索失败: {e}", exc_info=True)
            raise RuntimeError(f"稀疏向量检索失败: {e}") from e

    def _process_search_results(
        self, 
        search_results: List[List[Any]]
    ) -> List[Dict[str, Any]]:
        """
        处理搜索结果，提取实体和分数
        
        Args:
            search_results: 搜索结果列表
            
        Returns:
            处理后的搜索结果列表
        """
        results = []
        for hit_list in search_results:
            for hit in hit_list:
                result_dict = hit.entity if hasattr(hit, "entity") else hit
                if isinstance(result_dict, dict):
                    result_dict["score"] = getattr(hit, "score", 0.0)
                else:
                    result_dict = {
                        "entity": result_dict, 
                        "score": getattr(hit, "score", 0.0)
                    }
                results.append(result_dict)
        return results
