"""
SQL 执行结果的格式化与剪枝工具。

用于将原始 list[dict] 数据格式化为适合前端展示的结构，
支持行数、列数、单格长度的限制（剪枝）。
"""
from typing import Any, Dict, List, Optional


def format_data_preview(
    data: Optional[List[Dict[str, Any]]],
    max_rows: int = 10,
    max_cols: int = 15,
    max_cell_len: int = 50,
) -> Dict[str, Any]:
    """
    格式化并剪枝 SQL 执行结果，便于前端展示。

    Args:
        data: 原始执行结果，list of row dicts
        max_rows: 最大展示行数
        max_cols: 最大展示列数
        max_cell_len: 单格最大字符数，超出截断

    Returns:
        {
            "columns": [...],
            "rows": [...],
            "total_rows": int
        }
    """
    if not data:
        return {"columns": [], "rows": [], "total_rows": 0}

    total_rows = len(data)
    rows = data[:max_rows]

    # 取第一行的 key 作为列名，限制列数
    if rows:
        cols = list(rows[0].keys())[:max_cols]
    else:
        cols = []

    formatted_rows = []
    for row in rows:
        frow: Dict[str, Any] = {}
        for k in cols:
            v = row.get(k)
            if v is None:
                s = ""
            else:
                s = str(v)
            if len(s) > max_cell_len:
                s = s[:max_cell_len] + "..."
            frow[k] = s
        formatted_rows.append(frow)

    return {
        "columns": cols,
        "rows": formatted_rows,
        "total_rows": total_rows,
    }
