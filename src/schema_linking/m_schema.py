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

    # 各数据库方言的 SQL 约束说明（用于引导生成兼容 SQL）
    _DB_TYPE_SQL_HINTS: Dict[str, str] = {
        "sqlite": (
            "仅使用 SQLite 支持的函数与语法，严禁使用 MySQL/PostgreSQL 专有函数。\n"
            "【日期时间】SQLite 无内置日期类型，日期通常以 TEXT 存储（如 '2023-10-15'）：\n"
            "  - 禁用 NOW() → 改用 datetime('now') 或 date('now')\n"
            "  - 禁用 CURDATE() → 改用 date('now')\n"
            "  - 禁用 YEAR(col) → 改用 CAST(strftime('%Y', col) AS INTEGER)\n"
            "  - 禁用 MONTH(col) → 改用 CAST(strftime('%m', col) AS INTEGER)\n"
            "  - 禁用 DAY(col) → 改用 CAST(strftime('%d', col) AS INTEGER)\n"
            "  - 禁用 DATE_SUB(d, INTERVAL n DAY) → 改用 date(d, '-n days')\n"
            "  - 禁用 DATE_ADD(d, INTERVAL n DAY) → 改用 date(d, '+n days')\n"
            "  - 禁用 DATEDIFF(a, b) → 改用 CAST(julianday(a) - julianday(b) AS INTEGER)\n"
            "  - 禁用 DATE_FORMAT(d, fmt) → 改用 strftime(fmt, d)\n"
            "  - 日期比较直接用字符串比较即可（如 col >= '2023-01-01'）\n"
            "【字符串】\n"
            "  - 拼接用 || 运算符（如 col1 || ' ' || col2），禁用 CONCAT()\n"
            "  - 禁用 LPAD/RPAD → 改用 SUBSTR('000000000' || col, -n)\n"
            "  - 禁用 RIGHT(s, n) → 改用 SUBSTR(s, -n)\n"
            "  - 禁用 LEFT(s, n) → 改用 SUBSTR(s, 1, n)\n"
            "  - 禁用 LOCATE(sub, s) → 改用 INSTR(s, sub)\n"
            "  - LIKE 在 SQLite 中默认对 ASCII 不区分大小写\n"
            "【类型转换】\n"
            "  - 禁用 CAST(x AS SIGNED/UNSIGNED) → 改用 CAST(x AS INTEGER)\n"
            "  - 禁用 CAST(x AS DECIMAL/FLOAT/DOUBLE) → 改用 CAST(x AS REAL)\n"
            "  - 禁用 CONVERT() → 改用 CAST(x AS type)，type 仅支持 INTEGER/REAL/TEXT/BLOB/NUMERIC\n"
            "【空值与条件】\n"
            "  - IFNULL(x, default) 和 COALESCE(x, default) 在 SQLite 中都可用\n"
            "  - 禁用 IF(cond, t, f) → 改用 IIF(cond, t, f) 或 CASE WHEN cond THEN t ELSE f END\n"
            "【数学】\n"
            "  - 禁用 MOD(a, b) → 改用 a % b\n"
            "  - 禁用 CEILING/CEIL/FLOOR → 改用 CAST + CASE 或 ROUND\n"
            "  - 禁用 POWER(x, y) → SQLite 标准不支持，需避免\n"
            "【其他】\n"
            "  - GROUP_CONCAT 可用，但不支持 ORDER BY 子句\n"
            "  - LIMIT 语法：LIMIT n 或 LIMIT n OFFSET m 或 LIMIT offset, n（如 LIMIT 6, 1 表示跳过前6条取1条）\n"
            "  - 标识符引用：使用双引号或反引号\n"
            "  - 不支持窗口函数中的 ROWS BETWEEN（SQLite 3.25+ 部分支持窗口函数）\n"
            "  - 整数除法会截断：需要得到小数时对分子或分母使用 CAST(x AS REAL)，例如比例、百分比"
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
    ) -> str:
        """
        将 M-Schema 格式转换为提示词格式

        Args:
            m_schema: M-Schema 格式
            database_name: 数据库名
            database_description: 数据库描述
            database_type: 数据库类型（如 sqlite、mysql、postgresql），用于生成方言兼容的 SQL
            table_relationships: 表间主键/外键关联，每项为 left_table, left_column, right_table, right_column，
                用于多表 JOIN 时明确 ON 条件，避免用名称/编号等业务字段错误连接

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
                【表关系】...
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
                    samples = col_info.get("samples", [])
                    is_pk = col_info.get("is_primary_key", False)
                    is_fk = col_info.get("is_foreign_key", False)
                    # 主键/外键标注
                    role_tags = []
                    if is_pk:
                        role_tags.append("主键")
                    if is_fk:
                        role_tags.append("外键")
                    role_tag = " ".join(role_tags)
                    # 格式：(column_name, 主键/外键?, column_name_cn, column_comment, Examples: [...])
                    col_parts = [col_name]
                    if role_tag:
                        col_parts.append(role_tag)
                    if col_name_cn:
                        col_parts.append(col_name_cn)
                    if col_comment:
                        col_parts.append(col_comment)
                    
                    # 添加样本值（最多展示 5 个），帮助 LLM 理解数据格式和取值
                    if samples:
                        display_samples = samples[:5] if isinstance(samples, list) else [samples]
                        samples_str = ", ".join(repr(s) for s in display_samples)
                        col_parts.append(f"Examples: [{samples_str}]")
                    
                    col_line = f"    ({', '.join(col_parts)})"
                    prompt_parts.append(col_line)
                
                prompt_parts.append(" ]")
            else:
                prompt_parts.append(" []")
            
            prompt_parts.append("")  # 空行分隔表

        # 检索到多个表时，在 M_schema_str 最后补充表的连接关系 "t1.c1=t2.c2"
        num_tables = len(m_schema)
        if num_tables >= 2 and table_relationships:
            prompt_parts.append("【表关系】多表 JOIN 时请严格使用以下关联列书写 ON 条件，勿用「名称」「编号」等业务字段（如 School 名、CharterNum、School Name）连接，否则易产生错误或重复行。")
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