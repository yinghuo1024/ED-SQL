"""
基础模式链接实现

用于提供一个“最小可用”的 SchemaLinker：
- retrieve: 直接调用 SchemaRetrievalService.search 做混合检索
- build: 使用 MSchema.convert_to_m_schema 构建 M-Schema 结构
"""

from typing import Any, Dict, List

from src.service.schema_retrieval_service import SchemaRetrievalService

from .m_schema import MSchema


class BasicSchemaLinking():
    """
    基础模式链接实现（retrieve + build）。

    说明：
    - 该实现不做额外剪枝/重排序/关系补全，只提供最基础的可用链路。
    """

    def retrieve(self, query: str) -> List[Dict[str, Any]]:
        if self.datasource_id is None:
            raise ValueError("datasource_id 不能为空")
        results = SchemaRetrievalService().search(datasource_id=self.datasource_id, query=query)
        return results
    def build(self, candidates: List[Dict[str, Any]]) -> Dict[str, Dict]:
        return MSchema.convert_to_m_schema(candidates)

    def link(self, query: str) -> Dict[str, Dict]:
        """
        便捷方法：组合调用 retrieve + build。
        """
        return self.build(self.retrieve(query))

