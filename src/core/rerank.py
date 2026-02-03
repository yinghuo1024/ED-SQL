import os
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import dashscope
from http import HTTPStatus

from .config import get_config

_rerank_cache: Optional[Any] = None

class RerankModel:
    """Rerank 模型包装类，提供统一的接口。"""

    def __init__(self):
        self.config = get_config().rerank
        self.logger = logging.getLogger(__name__)

    def rerank(
        self,
        query: str,
        documents: List[str],
        top_n: Optional[int] = None,
        return_documents: bool = False,
    ) -> List[Tuple[int, float]]:
        """
        对文档进行重排序。

        Args:
            query: 查询文本
            documents: 文档列表
            top_n: 返回前 N 个结果，如果为 None 则返回所有结果
            return_documents: 是否返回文档内容

        Returns:
            List[Tuple[int, float]]: (文档索引, 相关性分数) 列表，按分数降序排列
        """
        if not documents:
            return []

        top_n = top_n if top_n is not None else len(documents)

        try:
            response = dashscope.TextReRank.call(
                api_key=self.config.api_key,
                model=self.config.model_name,
                query=query,
                documents=documents,
                top_n=top_n,
                return_documents=return_documents,
            )

            if response.status_code == HTTPStatus.OK:
                results = [
                    (item.index, item.relevance_score)
                    for item in response.output.results
                ]
                # 按分数降序排序
                results.sort(key=lambda x: x[1], reverse=True)
                return results
            else:
                raise RuntimeError(f"Rerank API 调用失败: {response.message}")

        except Exception as e:
            raise RuntimeError(f"Rerank 过程出错: {e}") from e


def get_rerank_model() -> RerankModel:
    """
    获取 Rerank 模型实例。如果缓存中存在，则返回缓存实例。
    """
    global _rerank_cache
    if _rerank_cache is not None:
        return _rerank_cache

    rerank = RerankModel()
    _rerank_cache = rerank
    return rerank

