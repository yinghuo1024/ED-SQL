import logging
import dashscope
import numpy as np
from typing import Any, Dict, Optional, List

from .config import get_config

_embedding_cache: Optional[Any] = None

class EmbeddingService:

    def __init__(self):
        self.config = get_config().embedding
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"{self.config}")
    
    def get_sparse_embedding(self, text: List[str]) -> List[Dict[int, float]]:
        """
        仅获取文本的稀疏向量
        
        Args:
            text: 输入文本列表
            
        Returns:
            稀疏向量列表，每个元素为字典格式 {index: value}
        """
        resp = dashscope.TextEmbedding.call(
            model=self.config.model_name,
            api_key=self.config.api_key,
            input=text,
            dimension=self.config.dimension,
            output_type="sparse"
        )
        if resp.status_code == 200 and resp.output and resp.output["embeddings"]:
            results = []
            for embedding_data in resp.output["embeddings"]:
                # 当 output_type="sparse" 时，返回的是 sparse_embedding 字段（列表格式）
                sparse_list = embedding_data.get("sparse_embedding", [])
                # 将 sparse_embedding 列表转换为字典格式 {index: value}
                sparse_dict = {item['index']: item['value'] for item in sparse_list} if sparse_list else {}
                results.append(sparse_dict)
            return results
        return []
    
    def get_dense_embedding(self, text: List[str]) -> List[List[float]]:
        """
        仅获取文本的稠密向量
        
        Args:
            text: 输入文本列表
            
        Returns:
            稠密向量列表，每个元素为一个文本的稠密向量（list of floats）
            
        Note:
            dashscope API 限制：批量大小不能超过 10
        """
        resp = dashscope.TextEmbedding.call(
            model=self.config.model_name,
            api_key=self.config.api_key,
            input=text,
            dimension=self.config.dimension,
            output_type="dense"
        )
        if resp.status_code == 200 and resp.output and resp.output["embeddings"]:
            return [embedding_data["embedding"] for embedding_data in resp.output["embeddings"]]
        return []

def get_embedding_model() -> EmbeddingService:
    """
    获取 Embedding 模型实例。如果缓存中存在，则返回缓存实例。
    """
    global _embedding_cache
    if _embedding_cache is not None:
        return _embedding_cache

    embedding = EmbeddingService()
    _embedding_cache = embedding
    return embedding
