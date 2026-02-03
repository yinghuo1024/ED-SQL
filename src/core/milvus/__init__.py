"""
Milvus 向量数据库服务模块

提供多种 Milvus 服务实现：
- BaseMilvusService: 基础服务类
- MilvusDocumentsService: 文档向量服务
- MilvusHybridService: 多维稠密向量构建和检索服务
- SparseMilvusService: 稀疏向量服务（BM25/TF-IDF）
"""

from .milvus_base import BaseMilvusService
from .milvus_documents import MilvusDocumentsService
from .milvus_hybird import MilvusHybridService
from .milvus_sparse import SparseMilvusService


__all__ = [
    "BaseMilvusService",
    "MilvusDocumentsService",
    "MilvusHybridService",
    "SparseMilvusService"
]
