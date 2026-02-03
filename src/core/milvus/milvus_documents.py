from typing import Any, Optional

from langchain_openai import OpenAIEmbeddings
from pymilvus import CollectionSchema, DataType, FieldSchema
from pymilvus.milvus_client import IndexParams

from .milvus_base import BaseMilvusService
from ..loader import get_int_env, get_str_env



class MilvusDocumentsService(BaseMilvusService):
    """文档 Milvus 服务类，实现文档相关的操作。

    此类继承自 MilvusService，实现了文档插入、查询、删除等操作。
    适用于存储文档内容、标题、URL 等标准文档格式。

    环境变量：
        继承 MilvusService 的所有环境变量，另外：
        MILVUS_VECTOR_FIELD: 向量字段名（默认：embedding）
        MILVUS_ID_FIELD: ID 字段名（默认：id）
        MILVUS_CONTENT_FIELD: 内容字段名（默认：content）
        MILVUS_TITLE_FIELD: 标题字段名（默认：title）
        MILVUS_URL_FIELD: URL 字段名（默认：url）
    """

    def __init__(
        self,
        collection_name: Optional[str] = None,
        vector_field: Optional[str] = None,
        id_field: Optional[str] = None,
        content_field: Optional[str] = None,
        title_field: Optional[str] = None,
        url_field: Optional[str] = None,
        embedding_dim: int = 1024,
    ) -> None:
        """初始化 DocumentMilvusService。

        Args:
            collection_name: 集合名称
            vector_field: 向量字段名
            id_field: ID 字段名
            content_field: 内容字段名
            title_field: 标题字段名
            url_field: URL 字段名
            embedding_model: 嵌入模型
        """
        super().__init__(collection_name=collection_name)

        # --- Vector field names ---
        self.vector_field: str = (
            vector_field or get_str_env("MILVUS_VECTOR_FIELD", "embedding")
        )
        self.id_field: str = id_field or get_str_env("MILVUS_ID_FIELD", "id")
        self.content_field: str = (
            content_field or get_str_env("MILVUS_CONTENT_FIELD", "content")
        )
        self.title_field: str = (
            title_field or get_str_env("MILVUS_TITLE_FIELD", "title")
        )
        self.url_field: str = url_field or get_str_env("MILVUS_URL_FIELD", "url")

        self.embedding_dim: int = embedding_dim

    def _get_embedding_dimension(self, model_name: Optional[str]) -> int:
        """返回指定模型的嵌入维度。"""
        embedding_dims = {
            "text-embedding-ada-002": 1536,
            "text-embedding-v4": 2048,
        }

        explicit_dim = get_int_env("MILVUS_EMBEDDING_DIM", 0)
        if explicit_dim > 0:
            return explicit_dim
        return embedding_dims.get(model_name, 1536) if model_name else 1536

    def _create_collection_schema(self) -> CollectionSchema:
        """创建文档集合的 schema。"""
        fields = [
            FieldSchema(
                name=self.id_field,
                dtype=DataType.VARCHAR,
                max_length=512,
                is_primary=True,
                auto_id=False,
            ),
            FieldSchema(
                name=self.vector_field,
                dtype=DataType.FLOAT_VECTOR,
                dim=self.embedding_dim,
            ),
            FieldSchema(
                name=self.content_field, dtype=DataType.VARCHAR, max_length=65535
            ),
            FieldSchema(name=self.title_field, dtype=DataType.VARCHAR, max_length=512),
            FieldSchema(name=self.url_field, dtype=DataType.VARCHAR, max_length=1024),
        ]

        schema = CollectionSchema(
            fields=fields,
            description=f"Collection for documents: {self.collection_name}",
            enable_dynamic_field=True,  # Allow additional dynamic metadata fields
        )
        return schema

    def _create_index_params(self) -> IndexParams:
        """获取向量字段的索引参数。"""
        index_params = IndexParams()
        index_params.add_index(
            field_name=self.vector_field,
            index_type="IVF_FLAT",
            index_name=f"{self.vector_field}_index",
            metric_type="IP",
            params={"nlist": 1024},
        )
        return index_params

    def connect(self, use_langchain: bool = False) -> None:
        """连接 Milvus（支持 LangChain 模式）。"""
        # For document service, use LangChain if not Milvus Lite
        if not self._is_milvus_lite():
            use_langchain = True
        super().connect(use_langchain=use_langchain)

    def get_embedding(self, text: str) -> list[float]:
        """返回文本的嵌入向量。"""
        if not self.embedding_model:
            raise ValueError("embedding_model is required for generating embeddings")
        try:
            if not isinstance(text, str):
                raise ValueError(f"Text must be a string, got {type(text)}")
            if not text.strip():
                raise ValueError("Text cannot be empty or only whitespace")
            embeddings = self.embedding_model.embed_query(text=text.strip())
            if not isinstance(embeddings, list) or not embeddings:
                raise ValueError(f"Invalid embedding format: {type(embeddings)}")
            return embeddings
        except Exception as e:
            raise RuntimeError(f"Failed to generate embedding: {str(e)}")

    def insert_document_chunk(
        self, doc_id: str, content: str, title: str, url: str, metadata: dict[str, Any]
    ) -> None:
        """插入单个文档块到 Milvus。"""
        if not self.client:
            self.connect()

        try:
            embedding = self.get_embedding(content)

            if self._is_milvus_lite():
                data = [
                    {
                        self.id_field: doc_id,
                        self.vector_field: embedding,
                        self.content_field: content,
                        self.title_field: title,
                        self.url_field: url,
                        **metadata,
                    }
                ]
                self.client.insert(collection_name=self.collection_name, data=data)
            else:
                self.client.add_texts(
                    texts=[content],
                    metadatas=[
                        {
                            self.id_field: doc_id,
                            self.title_field: title,
                            self.url_field: url,
                            **metadata,
                        }
                    ],
                )
        except Exception as e:
            raise RuntimeError(f"Failed to insert document chunk: {str(e)}")

    def get_existing_document_ids(self) -> set[str]:
        """返回集合中已存在的文档 ID 集合。"""
        if not self.client:
            self.connect()

        try:
            if self._is_milvus_lite():
                results = self.client.query(
                    collection_name=self.collection_name,
                    filter="",
                    output_fields=[self.id_field],
                    limit=10000,
                )
                return {
                    result.get(self.id_field, "")
                    for result in results
                    if result.get(self.id_field)
                }
            else:
                return set()
        except Exception:
            return set()

    def query_documents(
        self,
        filter_expr: str = "",
        output_fields: Optional[list[str]] = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """查询文档。

        Args:
            filter_expr: 过滤表达式
            output_fields: 返回的字段列表
            limit: 最大返回数量

        Returns:
            文档字典列表
        """
        if not self.client:
            self.connect()

        if output_fields is None:
            output_fields = [
                self.id_field,
                self.content_field,
                self.title_field,
                self.url_field,
            ]

        try:
            if self._is_milvus_lite():
                return self.client.query(
                    collection_name=self.collection_name,
                    filter=filter_expr,
                    output_fields=output_fields,
                    limit=limit,
                )
            else:
                self.logger.warning(
                    "Query documents not fully supported for LangChain Milvus client"
                )
                return []
        except Exception as e:
            self.logger.error("Error querying documents: %s", e)
            return []

    def search_by_vector(
        self,
        query_vector: list[float],
        limit: int = 10,
        output_fields: Optional[list[str]] = None,
        filter_expr: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """执行向量相似度搜索。

        Args:
            query_vector: 查询向量
            limit: 最大返回数量
            output_fields: 返回的字段列表
            filter_expr: 可选的过滤表达式

        Returns:
            搜索结果字典列表
        """
        if not self.client:
            self.connect()

        if output_fields is None:
            output_fields = [
                self.id_field,
                self.content_field,
                self.title_field,
                self.url_field,
            ]

        try:
            if self._is_milvus_lite():
                search_results = self.client.search(
                    collection_name=self.collection_name,
                    data=[query_vector],
                    anns_field=self.vector_field,
                    search_params={"metric_type": "IP", "params": {"nprobe": 10}},
                    limit=limit,
                    output_fields=output_fields,
                    filter=filter_expr or "",
                )
                results = []
                for result_list in search_results:
                    for result in result_list:
                        entity = result.get("entity", {})
                        entity["distance"] = result.get("distance", 0.0)
                        results.append(entity)
                return results
            else:
                self.logger.warning(
                    "search_by_vector not fully supported for LangChain Milvus client"
                )
                return []
        except Exception as e:
            self.logger.error("Error performing vector search: %s", e)
            return []

    def delete_documents(self, doc_ids: list[str]) -> None:
        """根据 ID 删除文档。

        Args:
            doc_ids: 要删除的文档 ID 列表
        """
        if not self.client:
            self.connect()

        try:
            if self._is_milvus_lite():
                self.client.delete(collection_name=self.collection_name, ids=doc_ids)
                self.logger.info("Deleted %d documents", len(doc_ids))
            else:
                self.logger.warning(
                    "Delete documents not fully supported for LangChain Milvus client"
                )
        except Exception as e:
            self.logger.error("Error deleting documents: %s", e)

