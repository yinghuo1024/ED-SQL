"""
实验用工具：get_all_schema、extract_tables_and_columns，供 evaluation_SL 等脚本使用。
"""
import json
import re
from pathlib import Path
from typing import Any

# 默认 dev_tables 路径（可由 config 覆盖）
_EXPERIMENTS_DIR = Path(__file__).resolve().parent
_DEV_TABLES_PATH = _EXPERIMENTS_DIR / "data" / "bird_dev" / "dev_tables.json"


def get_all_schema(dev_tables_path: str | Path | None = None) -> dict[str, list[str]]:
    """
    从 dev_tables.json 构建每个 db_id 的 schema：db_id -> [ "table.column", ... ]。
    使用 table_names_original 和 column_names_original（table 下标 + 列名）。
    """
    path = Path(dev_tables_path) if dev_tables_path else _DEV_TABLES_PATH
    with open(path, "r", encoding="utf-8") as f:
        tables_list = json.load(f)

    result: dict[str, list[str]] = {}
    for db in tables_list:
        db_id = db["db_id"]
        table_names_original = db["table_names_original"]
        column_names_original = db["column_names_original"]
        out: list[str] = []
        for item in column_names_original:
            if not isinstance(item, list) or len(item) < 2:
                continue
            tidx, col_name = item[0], item[1]
            if tidx >= 0 and col_name != "*":
                table_name = table_names_original[tidx]
                out.append(f"{table_name}.{col_name}")
        result[db_id] = out
    return result


def extract_tables_and_columns(sql: str) -> dict[str, list[str]]:
    """
    从 SQL 字符串中提取出现的表名和列名（用于构造 Schema Linking 的 ground truth）。
    返回 {"table": [...], "column": [...]}，表名和列名均去重、保留原始大小写/反引号去掉。
    """
    if not sql or not sql.strip():
        return {"table": [], "column": []}

    sql_n = " " + sql.strip() + " "
    tables: set[str] = set()
    columns: set[str] = set()

    # 1) 表名：FROM / JOIN 后的标识符（支持 `name` 或 name）
    # FROM t1, t2 AS T2 或 FROM `t1` JOIN `t2` 等
    from_join = re.findall(
        r"\b(?:FROM|JOIN)\s+([^\s,;()]+)(?:\s+AS\s+[^\s,;()]+)?",
        sql_n,
        re.IGNORECASE | re.DOTALL,
    )
    for raw in from_join:
        raw = raw.strip().strip("`")
        if raw and raw.upper() not in ("SELECT", "ON", "WHERE", "AND", "OR", "LEFT", "RIGHT", "INNER", "OUTER"):
            tables.add(raw)

    # 子查询中的 FROM/JOIN 可能被括号包住，上面已能匹配到括号前的 token，再补一层：括号内 FROM/JOIN 后的名字
    for m in re.finditer(r"\(\s*SELECT\s+.*?\s+FROM\s+([^\s,;()]+)", sql_n, re.IGNORECASE | re.DOTALL):
        t = m.group(1).strip().strip("`")
        if t and t.upper() not in ("SELECT", "ON", "WHERE"):
            tables.add(t)

    # 2) 列名：形如 T.column、`T`.`column`、column、`column`
    # 先匹配 表.列
    dot_col = re.findall(r"([^\s,;()]+)\.([^\s,;()]+)", sql_n)
    for t, c in dot_col:
        t, c = t.strip("`"), c.strip("`")
        if t.upper() not in ("SELECT", "FROM", "JOIN", "WHERE", "ON", "AND", "OR", "GROUP", "ORDER", "BY", "HAVING", "LIMIT", "ASC", "DESC", "LEFT", "RIGHT", "INNER", "OUTER", "AS", "CAST", "COUNT", "SUM", "AVG", "MIN", "MAX", "DISTINCT"):
            columns.add(c)
    # 再匹配单标识符（可能为列名）：在 SELECT 与 FROM 之间、WHERE/ON 等条件中的裸标识符
    select_from = re.search(r"\bSELECT\s+(.*?)\s+FROM\b", sql_n, re.IGNORECASE | re.DOTALL)
    if select_from:
        between = select_from.group(1)
        for m in re.finditer(r"`([^`]+)`|([a-zA-Z_][a-zA-Z0-9_]*)", between):
            name = (m.group(1) or m.group(2) or "").strip()
            if name and name.upper() not in ("AS", "DISTINCT", "COUNT", "SUM", "AVG", "MIN", "MAX", "CAST", "AND", "OR", "NULL", "IS", "IN", "LIKE", "BETWEEN", "CASE", "WHEN", "THEN", "ELSE", "END", "DIV", "MOD"):
                columns.add(name)

    # WHERE/ON 等中的 表.列 已在 dot_col 中；裸列名再扫一遍整句中的反引号或标识符（简单策略：长度适中且非关键字）
    keywords = {"SELECT", "FROM", "JOIN", "WHERE", "ON", "AND", "OR", "GROUP", "ORDER", "BY", "HAVING", "LIMIT", "ASC", "DESC", "AS", "LEFT", "RIGHT", "INNER", "OUTER", "IN", "IS", "NULL", "LIKE", "BETWEEN", "COUNT", "SUM", "AVG", "MIN", "MAX", "DISTINCT", "CAST", "CASE", "WHEN", "THEN", "ELSE", "END", "TRUE", "FALSE"}
    for m in re.finditer(r"`([^`]+)`|(?<![.\w])([a-zA-Z_][a-zA-Z0-9_]*)(?![.\w])", sql_n):
        name = (m.group(1) or m.group(2) or "").strip()
        if name and name.upper() not in keywords and 1 <= len(name) <= 80:
            columns.add(name)

    return {
        "table": sorted(tables),
        "column": sorted(columns),
    }
