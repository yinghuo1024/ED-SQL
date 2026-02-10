"""
M-Schema 格式定义和转换工具

M-Schema 格式用于组织数据库表结构信息，格式如下：
{
    "table_name": {
        "table_name_cn": "表中文名",
        "table_comment": "表注释",
        "columns": {
            "column_name": {
                "column_name_cn": "列中文名",
                "column_comment": "列注释",
                "score": 0.95
            }
        }
    }
}
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ColumnMSchema:
    """列信息数据类"""
    column_name: str
    column_name_cn: str = ""
    column_comment: str = ""
    samples: List[str] = field(default_factory=list)
    score: float = 0.0


@dataclass
class TableMSchema:
    """表信息数据类"""
    table_name: str
    table_name_cn: str = ""
    table_comment: str = ""
    columns: Dict[str, ColumnMSchema] = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        """转换为字典格式"""
        return {
            "table_name_cn": self.table_name_cn,
            "table_comment": self.table_comment,
            "columns": {
                col_name: {
                    "column_name_cn": col_info.column_name_cn,
                    "column_comment": col_info.column_comment,
                    "samples": col_info.samples
                }
                for col_name, col_info in self.columns.items()
            }
        }


class MSchema:
    """M-Schema 工具类，提供格式转换方法"""
    
    @staticmethod
    def convert_to_m_schema(vector_results: List[Dict]) -> Dict[str, Dict]:
        """
        将向量检索结果转换为 M-Schema 格式
        
        Args:
            vector_results: 向量检索结果列表，每个元素包含：
                - table_name: 表名
                - table_name_cn: 表中文名
                - table_comment: 表注释
                - column_name: 列名
                - column_name_cn: 列中文名
                - column_comment: 列注释
                - samples: 列样本
                - score: 相关性分数
        
        Returns:
            M-Schema 格式的字典，按表名组织，每个表包含其所有列的信息
        """
        # M-Schema 格式: {table_name: {table_name_cn, table_comment, columns: {column_name: {column_name_cn, column_comment, score}}}}
        result_dict = {}
        
        for result in vector_results:
            table_name = result.get("table_name", "")
            column_name = result.get("column_name", "")
            
            if table_name and column_name:
                # 如果表不存在，创建表结构
                if table_name not in result_dict:
                    result_dict[table_name] = {
                        "table_name_cn": result.get("table_name_cn", ""),
                        "table_comment": result.get("table_comment", ""),
                        "columns": {}
                    }
                
                # 添加列信息（如果列不存在或当前分数更高，则更新）
                if column_name not in result_dict[table_name]["columns"]:
                    result_dict[table_name]["columns"][column_name] = {
                        "column_name_cn": result.get("column_name_cn", ""),
                        "column_comment": result.get("column_comment", ""),
                        "samples": result.get("samples", []),
                        "score": result.get("score", 0.0)
                    }
                else:
                    # 保留最高分
                    current_score = result_dict[table_name]["columns"][column_name]["score"]
                    if result.get("score", 0.0) > current_score:
                        result_dict[table_name]["columns"][column_name] = {
                            "column_name_cn": result.get("column_name_cn", ""),
                            "column_comment": result.get("column_comment", ""),
                            "samples": result.get("samples", []),
                            "score": result.get("score", 0.0)
                        }
        
        return result_dict

    # 各数据库方言的 SQL 约束说明（用于引导生成兼容 SQL）
    _DB_TYPE_SQL_HINTS: Dict[str, str] = {
        "sqlite": "仅使用 SQLite 支持的函数与语法：字符串填充用 SUBSTR('000000000' || col, -9) 替代 LPAD/RPAD；空值用 COALESCE 替代 IFNULL；数值用 CAST(x AS REAL) 或 CAST(x AS INTEGER)。勿使用 LPAD、RPAD、DECIMAL(precision,scale)、IFNULL 等。",
        "mysql": "",
        "postgresql": "",
    }

    @staticmethod
    def convert_m_schema_to_prompt(
        m_schema: Dict[str, Dict],
        database_name: str,
        database_description: str,
        database_type: Optional[str] = None,
    ) -> str:
        """
        将 M-Schema 格式转换为提示词格式

        Args:
            m_schema: M-Schema 格式
            database_name: 数据库名
            database_description: 数据库描述
            database_type: 数据库类型（如 sqlite、mysql、postgresql），用于生成方言兼容的 SQL

        Returns:
            str: M-Schema 提示词格式
            示例：
                【DB_ID】financial_asset_management
                【DB_DESCRIPTION】财务资产管理数据库
                【DB_TYPE】sqlite
                【Schema】
                 # Table：table_name，table_name_cn，table_comment
                 [
                    (column_name:type, column_name_cn, column_comment, Examples: [])
                 ]
        """
        if not m_schema:
            head = f"【DB_ID】{database_name}\n【DB_DESCRIPTION】{database_description or ''}\n"
            if database_type:
                head += f"【DB_TYPE】{database_type}\n"
                hint = MSchema._DB_TYPE_SQL_HINTS.get(database_type.lower().strip())
                if hint:
                    head += f"【SQL约束】{hint}\n"
            head += "【Schema】\n未找到相关的表结构信息。"
            return head

        prompt_parts = []
        prompt_parts.append(f"【DB_ID】{database_name}")
        prompt_parts.append(f"【DB_DESCRIPTION】{database_description or ''}")
        if database_type:
            prompt_parts.append(f"【DB_TYPE】{database_type}")
            hint = MSchema._DB_TYPE_SQL_HINTS.get(database_type.lower().strip())
            if hint:
                prompt_parts.append(f"【SQL约束】{hint}")
        prompt_parts.append("【Schema】")
        
        for table_name, table_info in m_schema.items():
            table_name_cn = table_info.get("table_name_cn", "")
            table_comment = table_info.get("table_comment", "")
            columns = table_info.get("columns", {})
            
            # 构建表头： # Table：table_name，table_name_cn，table_comment
            table_header_parts = [table_name]
            if table_name_cn:
                table_header_parts.append(table_name_cn)
            if table_comment:
                table_header_parts.append(table_comment)
            
            table_header = f" # Table：{', '.join(table_header_parts)}"
            prompt_parts.append(table_header)
            
            # 构建列信息
            if columns:
                prompt_parts.append(" [")
                # 按分数排序列（分数高的在前）
                sorted_columns = sorted(
                    columns.items(),
                    key=lambda x: x[1].get("score", 0.0),
                    reverse=True
                )
                
                for col_name, col_info in sorted_columns:
                    col_name_cn = col_info.get("column_name_cn", "")
                    col_comment = col_info.get("column_comment", "")
                    
                    # 格式：(column_name, column_name_cn, column_comment)
                    col_parts = [col_name]
                    if col_name_cn:
                        col_parts.append(col_name_cn)
                    if col_comment:
                        col_parts.append(col_comment)
                    
                    col_line = f"    ({', '.join(col_parts)})"
                    prompt_parts.append(col_line)
                
                prompt_parts.append(" ]")
            else:
                prompt_parts.append(" []")
            
            prompt_parts.append("")  # 空行分隔表
        
        return "\n".join(prompt_parts)


# 向后兼容的函数别名
convert_to_m_schema = MSchema.convert_to_m_schema
convert_m_schema_to_prompt = MSchema.convert_m_schema_to_prompt