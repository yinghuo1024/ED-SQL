"""
    通过图数据库检索表之间的关系
"""

import logging
import os
import traceback

from py2neo import Graph
from pydantic import BaseModel
from typing import List

"""
# 查询任意表之间的关系数据
MATCH (t1:Table)-[r:REFERENCES]-(t2:Table)
WHERE t1.name IN ["t_customers","t_products", "t_sales_orders", "t_order_details"]
  AND t2.name IN ["t_customers","t_products", "t_sales_orders", "t_order_details"]
  AND t1.name < t2.name

RETURN 
  t1.name AS from_table,
  r.field_relation AS relationship,
  t2.name AS to_table

"""

class TableRelationShip(BaseModel):
    
    def __init__(self):
      self.logger = logging.getLogger(__name__)
      # Neo4j 配置
      NEO4J_URI = os.getenv("NEO4J_URI", "bolt://localhost:7687")
      NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
      NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "12345678")
      self.graph = Graph(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD))
      

    def get_table_relationship_neo4j(self, datasource_id: str, table_names: List[str]):
      """
        查询指定表之间所有的 REFERENCES 关系（双向），并去重。

        Args:
            datasource_id: 数据源名称
            table_names: 表名列表

        Returns:
            包含 from_table, relationship, to_table 的字典列表
      """
      try:
          # Cypher 查询语句
          query = """
            MATCH (t1:Table)-[r:REFERENCES]-(t2:Table)
            WHERE t1.name IN $table_names
              AND t2.name IN $table_names
              AND t1.name < t2.name
            RETURN 
              t1.name AS from_table,
              r.field_relation AS relationship,
              t2.name AS to_table
          """

          # 如果没有表名，直接返回空结果
          if not table_names:
              result = []
          else:
              # 执行查询
              result = self.graph.run(query, table_names=table_names).data()

          return result

      except Exception as e:
          traceback.print_exception(e)
          self.logger.error(f"获取表关系时发生错误: {e}")
          return []

    def get_table_relationship_by_database(self, database_name: str, table_names: List[str]):

      try:
        return []

      except Exception as e:
        traceback.print_exception(e)
        self.logger.error(f"获取表关系时发生错误: {e}")
        return []

