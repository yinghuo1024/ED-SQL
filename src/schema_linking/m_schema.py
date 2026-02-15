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
                
                # 添加列信息（如果列不存在或当前分数更高，则更新），并携带主键/外键标注
                col_meta = {
                    "column_name_cn": result.get("column_name_cn", ""),
                    "column_comment": result.get("column_comment", ""),
                    "samples": result.get("samples", []),
                    "score": result.get("score", 0.0),
                    "is_primary_key": result.get("is_primary_key", False),
                    "is_foreign_key": result.get("is_foreign_key", False),
                }
                if column_name not in result_dict[table_name]["columns"]:
                    result_dict[table_name]["columns"][column_name] = col_meta
                else:
                    # 保留最高分
                    current_score = result_dict[table_name]["columns"][column_name]["score"]
                    if result.get("score", 0.0) > current_score:
                        result_dict[table_name]["columns"][column_name] = col_meta
        
        return result_dict

    # SQL dialect hints for generating compatible SQL
    _DB_TYPE_SQL_HINTS: Dict[str, str] = {
        "sqlite": (
            "Use only SQLite-supported functions and syntax; do not use MySQL/PostgreSQL-specific functions.\n"
            "[Date/Time] SQLite has no built-in date type; dates are usually stored as TEXT (e.g. '2023-10-15'):\n"
            "  - Do not use NOW() → use datetime('now') or date('now')\n"
            "  - Do not use CURDATE() → use date('now')\n"
            "  - Do not use YEAR(col) → use CAST(strftime('%Y', col) AS INTEGER)\n"
            "  - Do not use MONTH(col) → use CAST(strftime('%m', col) AS INTEGER)\n"
            "  - Do not use DAY(col) → use CAST(strftime('%d', col) AS INTEGER)\n"
            "  - Do not use DATE_SUB(d, INTERVAL n DAY) → use date(d, '-n days')\n"
            "  - Do not use DATE_ADD(d, INTERVAL n DAY) → use date(d, '+n days')\n"
            "  - Do not use DATEDIFF(a, b) → use CAST(julianday(a) - julianday(b) AS INTEGER)\n"
            "  - Do not use DATE_FORMAT(d, fmt) → use strftime(fmt, d)\n"
            "  - Date comparison: use string comparison (e.g. col >= '2023-01-01')\n"
            "[Strings]\n"
            "  - Use || for concatenation (e.g. col1 || ' ' || col2); do not use CONCAT()\n"
            "  - Do not use LPAD/RPAD → use SUBSTR('000000000' || col, -n)\n"
            "  - Do not use RIGHT(s, n) → use SUBSTR(s, -n)\n"
            "  - Do not use LEFT(s, n) → use SUBSTR(s, 1, n)\n"
            "  - Do not use LOCATE(sub, s) → use INSTR(s, sub)\n"
            "  - LIKE is case-insensitive for ASCII in SQLite by default\n"
            "[Type conversion]\n"
            "  - Do not use CAST(x AS SIGNED/UNSIGNED) → use CAST(x AS INTEGER)\n"
            "  - Do not use CAST(x AS DECIMAL/FLOAT/DOUBLE) → use CAST(x AS REAL)\n"
            "  - Do not use CONVERT() → use CAST(x AS type); type only: INTEGER/REAL/TEXT/BLOB/NUMERIC\n"
            "[Nulls and conditionals]\n"
            "  - IFNULL(x, default) and COALESCE(x, default) are both available in SQLite\n"
            "  - Do not use IF(cond, t, f) → use IIF(cond, t, f) or CASE WHEN cond THEN t ELSE f END\n"
            "[Math]\n"
            "  - Do not use MOD(a, b) → use a % b\n"
            "  - Do not use CEILING/CEIL/FLOOR → use CAST + CASE or ROUND\n"
            "  - Do not use POWER(x, y) → not supported in standard SQLite, avoid\n"
            "[Other]\n"
            "  - GROUP_CONCAT is available but does not support ORDER BY in the aggregate\n"
            "  - LIMIT syntax: LIMIT n or LIMIT n OFFSET m or LIMIT offset, n (e.g. LIMIT 6, 1 = skip 6 then take 1)\n"
            "  - Identifier quoting: use double quotes or backticks\n"
            "  - Window functions: ROWS BETWEEN not supported (SQLite 3.25+ has partial window support)\n"
            "  - Integer division truncates; for fractional results use CAST(x AS REAL) on numerator or denominator (e.g. ratios, percentages)"
        ),
        "mysql": "",
        "postgresql": "",
    }

    @staticmethod
    def convert_m_schema_to_prompt(
        m_schema: Dict[str, Dict],
        database_name: str,
        database_description: str,
        database_type: Optional[str] = None,
        table_relationships: Optional[List[Dict[str, str]]] = None,
        lang: str = "zh",
    ) -> str:
        """
        将 M-Schema 格式转换为提示词格式

        Args:
            m_schema: M-Schema 格式
            database_name: 数据库名
            database_description: 数据库描述
            database_type: 数据库类型（如 sqlite、mysql、postgresql），用于生成方言兼容的 SQL
            table_relationships: 表间主键/外键关联
            lang: 提示词语言 "zh"（中文标签）或 "en"（英文标签）

        Returns:
            str: M-Schema 提示词格式
        """
        is_en = (lang or "zh").strip().lower() == "en"
        if is_en:
            tag_db_id, tag_db_desc, tag_db_type = "[DB_ID]", "[DB_DESCRIPTION]", "[DB_TYPE]"
            tag_sql_constraints, tag_schema = "[SQL Constraints]", "[Schema]"
            tag_table, tag_rels = " # Table:", "[Table Relationships]"
            msg_no_tables = "No related table structure information found."
        else:
            tag_db_id, tag_db_desc, tag_db_type = "【DB_ID】", "【DB_DESCRIPTION】", "【DB_TYPE】"
            tag_sql_constraints, tag_schema = "【SQL Constraints】", "【Schema】"
            tag_table, tag_rels = " # Table：", "【Table Relationships】"
            msg_no_tables = "No related table structure information found."

        if not m_schema:
            head = f"{tag_db_id}{database_name}\n{tag_db_desc}{database_description or ''}\n"
            if database_type:
                head += f"{tag_db_type}{database_type}\n"
                hint = MSchema._DB_TYPE_SQL_HINTS.get(database_type.lower().strip())
                if hint:
                    head += f"{tag_sql_constraints}{hint}\n"
            head += f"{tag_schema}\n{msg_no_tables}"
            return head

        prompt_parts = []
        prompt_parts.append(f"{tag_db_id}{database_name}")
        prompt_parts.append(f"{tag_db_desc}{database_description or ''}")
        if database_type:
            prompt_parts.append(f"{tag_db_type}{database_type}")
            hint = MSchema._DB_TYPE_SQL_HINTS.get(database_type.lower().strip())
            if hint:
                prompt_parts.append(f"{tag_sql_constraints}{hint}")
        prompt_parts.append(tag_schema)

        for table_name, table_info in m_schema.items():
            table_name_cn = table_info.get("table_name_cn", "")
            table_comment = table_info.get("table_comment", "")
            columns = table_info.get("columns", {})

            table_header_parts = [table_name]
            if table_name_cn:
                table_header_parts.append(table_name_cn)
            if table_comment:
                table_header_parts.append(table_comment)

            table_header = f"{tag_table}{', '.join(table_header_parts)}"
            prompt_parts.append(table_header)

            if columns:
                prompt_parts.append(" [")
                sorted_columns = sorted(
                    columns.items(),
                    key=lambda x: x[1].get("score", 0.0),
                    reverse=True
                )
                for col_name, col_info in sorted_columns:
                    col_name_cn = col_info.get("column_name_cn", "")
                    col_comment = col_info.get("column_comment", "")
                    samples = col_info.get("samples", [])
                    is_pk = col_info.get("is_primary_key", False)
                    is_fk = col_info.get("is_foreign_key", False)
                    role_tags = []
                    if is_pk:
                        role_tags.append("Primary Key")
                    if is_fk:
                        role_tags.append("Foreign Key")
                    role_tag = " ".join(role_tags)
                    col_parts = [col_name]
                    if role_tag:
                        col_parts.append(role_tag)
                    if col_name_cn:
                        col_parts.append(col_name_cn)
                    if col_comment:
                        col_parts.append(col_comment)
                    if samples:
                        display_samples = samples[:5] if isinstance(samples, list) else [samples]
                        samples_str = ", ".join(repr(s) for s in display_samples)
                        col_parts.append(f"Examples: [{samples_str}]")
                    col_line = f"    ({', '.join(col_parts)})"
                    prompt_parts.append(col_line)
                prompt_parts.append(" ]")
            else:
                prompt_parts.append(" []")
            prompt_parts.append("")

        num_tables = len(m_schema)
        if num_tables >= 2 and table_relationships:
            prompt_parts.append(
                f"{tag_rels} When multiple tables are joined, use the following columns for ON conditions; "
                "do not join on business fields (e.g. School Name, CharterNum) or errors/duplicate rows may occur."
            )
            for rel in table_relationships:
                left_t = rel.get("left_table", "")
                left_c = rel.get("left_column", "")
                right_t = rel.get("right_table", "")
                right_c = rel.get("right_column", "")
                if left_t and left_c and right_t and right_c:
                    prompt_parts.append(f" - {left_t}.{left_c}={right_t}.{right_c}")
            prompt_parts.append("")

        return "\n".join(prompt_parts)


# 向后兼容的函数别名
convert_to_m_schema = MSchema.convert_to_m_schema
convert_m_schema_to_prompt = MSchema.convert_m_schema_to_prompt