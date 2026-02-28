import os
import sys
import json
import copy
import sqlglot
import sqlite3

import pymysql

path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if path not in sys.path:
    sys.path.insert(0, path)

_script_dir = os.path.dirname(os.path.abspath(__file__))
_repo_root = os.path.dirname(os.path.dirname(_script_dir))
dev_databases_path = os.path.join(_repo_root, "sqlite", "bird")
dev_json_path = os.path.join(_repo_root, "experiments", "data", "bird_dev", "dev.json")
dev_tables_path = os.path.join(_repo_root, "experiments", "data", "bird_dev", "dev_tables.json")

DEFAULT_MYSQL_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", "123456"),
    "database": os.environ.get("MYSQL_DATABASE", "data_agent"),
    "charset": "utf8mb4",
}

def get_tables_and_columns(sqlite_db_path):
    with sqlite3.connect(sqlite_db_path) as conn:
        cursor = conn.cursor()
        tables = cursor.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()
        return [
            f"{_table[0]}.{_column[1]}"
            for _table in tables
            for _column in cursor.execute(f"PRAGMA table_info('{_table[0]}');").fetchall()
        ]

def get_all_schema():
    """优先从 SQLite 目录读取 schema；若为空则从 dev_tables.json 读取（与 dev.json 一致）。"""
    db_schema = {}
    if os.path.isdir(dev_databases_path):
        for db_name in os.listdir(dev_databases_path):
            db_path = os.path.join(dev_databases_path, db_name, db_name + ".sqlite")
            if os.path.exists(db_path):
                db_schema[db_name] = get_tables_and_columns(db_path)
    if not db_schema and os.path.isfile(dev_tables_path):
        with open(dev_tables_path, "r", encoding="utf-8") as f:
            tables_list = json.load(f)
        for db in tables_list:
            db_id = db.get("db_id")
            table_names_original = db.get("table_names_original") or []
            column_names_original = db.get("column_names_original") or []
            out = []
            for item in column_names_original:
                if isinstance(item, list) and len(item) >= 2:
                    tidx, col_name = item[0], item[1]
                    if tidx >= 0 and col_name != "*":
                        out.append(f"{table_names_original[tidx]}.{col_name}")
            db_schema[db_id] = out
    return db_schema

def extract_tables_and_columns(sql_query):
    parsed_query = sqlglot.parse_one(sql_query, read="sqlite")
    table_names = parsed_query.find_all(sqlglot.exp.Table)
    column_names = parsed_query.find_all(sqlglot.exp.Column)
    return {
        'table': {_table.name for _table in table_names},
        'column': {_column.alias_or_name for _column in column_names}
    }

def get_retrieved_schema(data):
    """
    从 bird_benchmark_results_v1 的 data 列中解析模式链接结果。
    data 结构：顶层含 tool_call_history，其第一项为 schema_linker_tool 的返回，result 为
    [{"table_name": "...", "column_name": "...", ...}, ...]。
    返回 {"tables": [...], "columns": ["table.column", ...]}。
    """
    if not data or not isinstance(data, dict):
        return {"tables": [], "columns": []}
    history = data.get("tool_call_history") or []
    if not history:
        return {"tables": [], "columns": []}

    first = history[0]
    if isinstance(first, str):
        try:
            first = json.loads(first)
        except (json.JSONDecodeError, TypeError):
            return {"tables": [], "columns": []}
    if not isinstance(first, dict):
        return {"tables": [], "columns": []}
    result_list = first.get("result") or []

    tables = []
    columns = []
    seen_tables = set()
    for item in result_list:
        if not isinstance(item, dict):
            continue
        tname = item.get("table_name")
        cname = item.get("column_name")
        if tname and cname:
            schema = f"{tname}.{cname}"
            columns.append(schema)
            if tname not in seen_tables:
                seen_tables.add(tname)
                tables.append(tname)
    return {"tables": tables, "columns": columns}


def get_retrieved_schema_from_candidates(data):
    """
    从 data 的 schema_candidates 键解析最终模式链接结果。
    schema_candidates 为列表，每项含 table_name、column_name 等，可为 JSON 字符串或 list。
    返回 {"tables": [...], "columns": ["table.column", ...]}。
    """
    if not data or not isinstance(data, dict):
        return {"tables": [], "columns": []}
    raw = data.get("schema_candidates")
    if raw is None:
        return {"tables": [], "columns": []}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return {"tables": [], "columns": []}
    if not isinstance(raw, list):
        return {"tables": [], "columns": []}

    tables = []
    columns = []
    seen_tables = set()
    for item in raw:
        if not isinstance(item, dict):
            continue
        tname = item.get("table_name")
        cname = item.get("column_name")
        if tname and cname:
            schema = f"{tname}.{cname}"
            columns.append(schema)
            if tname not in seen_tables:
                seen_tables.add(tname)
                tables.append(tname)
    return {"tables": tables, "columns": columns}


def load_pred_map_from_mysql(mysql_config: dict, db_schema_copy: dict):
    """
    从 bird_benchmark_results_v1 表读取 data 列，用 get_retrieved_schema 解析出列级模式链接结果。
    返回 pred_truth_map: { question_id: [ "table.column", ... ] }
    """
    pred_truth_map = {}
    conn = pymysql.connect(**mysql_config)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT question_id, db_id, data FROM bird_benchmark_results_hybrid_30")
            for row in cur.fetchall():
                question_id, db_id, data_raw = row
                if question_id is None:
                    continue
                data = json.loads(data_raw) if isinstance(data_raw, str) else (data_raw or {})
                retrieved = get_retrieved_schema(data)
                db_schema_list = [item.lower() for item in db_schema_copy.get(db_id or "", [])]
                if db_schema_list:
                    pred = [s for s in retrieved["columns"] if s.lower() in db_schema_list]
                else:
                    pred = list(retrieved["columns"])
                pred_truth_map[question_id] = pred
    finally:
        conn.close()
    return pred_truth_map


def load_pred_map_from_mysql_candidates(mysql_config: dict, db_schema_copy: dict):
    """
    从 bird_benchmark_results_v1 表读取 data 列，用 get_retrieved_schema_from_candidates 解析
    schema_candidates 得到列级模式链接结果。
    返回 pred_truth_map: { question_id: [ "table.column", ... ] }
    """
    pred_truth_map = {}
    conn = pymysql.connect(**mysql_config)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT question_id, db_id, data FROM bird_benchmark_results_50")
            for row in cur.fetchall():
                question_id, db_id, data_raw = row
                if question_id is None:
                    continue
                data = json.loads(data_raw) if isinstance(data_raw, str) else (data_raw or {})
                retrieved = get_retrieved_schema_from_candidates(data)
                db_schema_list = [item.lower() for item in db_schema_copy.get(db_id or "", [])]
                if db_schema_list:
                    pred = [s for s in retrieved["columns"] if s.lower() in db_schema_list]
                else:
                    pred = list(retrieved["columns"])
                pred_truth_map[question_id] = pred
    finally:
        conn.close()
    return pred_truth_map


def _compute_recall_metrics(ground_truths: dict, pred_truth_map: dict, source_label: str = ""):
    """
    根据 ground_truths 和 pred_truth_map 计算并打印 SRR / Avg.T / Avg.C / NSR。
    source_label 用于打印标题，如 "tool_call_history" 或 "schema_candidates"。
    """
    num, num_table, num_column, num_all, num_nsr = 0, 0, 0, 0, 0
    for question_id, ground_truth in ground_truths.items():
        pred_truth = pred_truth_map.get(question_id, [])
        if not pred_truth:
            continue
        x1 = set(item.lower() for item in ground_truth)
        x2 = set(item.lower() for item in pred_truth)
        num_table += len(set(item.split(".")[0] for item in pred_truth))
        num_column += len(x2)
        num_all += len(x1)
        num_nsr += len(x1.intersection(x2))
        if x1.issubset(x2):
            num += 1

    n = sum(1 for qid in ground_truths if pred_truth_map.get(qid))
    if source_label:
        print(f"[{source_label}]")
    print("评估样本数（有预测结果）: %d" % n)
    print("SRR: ", num / n if n else 0)
    print("Avg.T: ", num_table / n if n else 0)
    print("Avg.C: ", num_column / n if n else 0)
    print("NSR: ", num_nsr / num_all if num_all else 0)


def recall_get_column(json_file=None, mysql_config=None, question_id_start=None, question_id_end=None):
    """
    计算列级 Schema 预测召回。预测值来自 json_file（JSONL）或 mysql_config（bird_benchmark_results_v1.data.tool_call_history[0]）。
    question_id_start/end 可选，用于仅评估该区间内的样本。
    """
    db_schema_copy = copy.deepcopy(get_all_schema())

    with open(dev_json_path, "r", encoding="utf-8") as f:
        dev_set = json.load(f)

    ground_truths = {}
    for example in dev_set:
        question_id = example["question_id"]
        ground_truth = []
        ans = extract_tables_and_columns(example["SQL"])
        for table in ans["table"]:
            for column in ans["column"]:
                schema = f"{table}.{column}"
                list_db = [item.lower() for item in db_schema_copy.get(example["db_id"], [])]
                if schema.lower() in list_db:
                    ground_truth.append(schema)
        ground_truths[question_id] = ground_truth

    # 按 question_id 区间过滤
    if question_id_start is not None or question_id_end is not None:
        ground_truths = {
            qid: v for qid, v in ground_truths.items()
            if (question_id_start is None or qid >= question_id_start)
            and (question_id_end is None or qid <= question_id_end)
        }
        if not ground_truths:
            print("指定 question_id 区间内无样本，退出")
            sys.exit(1)
        print("评估 question_id 区间: [%s, %s]，共 %d 条" % (
            question_id_start if question_id_start is not None else "无下限",
            question_id_end if question_id_end is not None else "无上限",
            len(ground_truths),
        ))

    if mysql_config is not None:
        pred_truth_map = load_pred_map_from_mysql(mysql_config, db_schema_copy)
        pred_truth_map_candidates = load_pred_map_from_mysql_candidates(mysql_config, db_schema_copy)
        # 输出读取结果，便于确认是否读取成功
        n_pred = len(pred_truth_map)
        n_non_empty = sum(1 for v in pred_truth_map.values() if v)
        sample_ids = list(pred_truth_map.keys())[:3]
        print("[MySQL 读取结果] tool_call_history")
        print(f"  预测记录数: {n_pred}")
        print(f"  非空预测数: {n_non_empty}")
        if sample_ids:
            for qid in sample_ids:
                cols = pred_truth_map[qid]
                preview = cols[:5] if cols else []
                print(f"  示例 question_id={qid}: 预测列数={len(cols)}, 前几条={preview}")
        n_cand = len(pred_truth_map_candidates)
        n_cand_non_empty = sum(1 for v in pred_truth_map_candidates.values() if v)
        print("[MySQL 读取结果] schema_candidates")
        print(f"  预测记录数: {n_cand}")
        print(f"  非空预测数: {n_cand_non_empty}")
        if sample_ids:
            for qid in sample_ids:
                cols = pred_truth_map_candidates.get(qid, [])
                preview = cols[:5] if cols else []
                print(f"  示例 question_id={qid}: 预测列数={len(cols)}, 前几条={preview}")
        print("---")
        print("(1) 基于 tool_call_history 的列级召回")
        _compute_recall_metrics(ground_truths, pred_truth_map, "tool_call_history")
        print("")
        print("(2) 基于 schema_candidates 的列级召回")
        _compute_recall_metrics(ground_truths, pred_truth_map_candidates, "schema_candidates")
        return
    elif json_file:
        pred_truth_map = {}
        with open(json_file, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                clm = json.loads(line)
                question_id = clm["question_id"]
                db_name = clm.get("db", "")
                pred_truth = []
                for column in clm.get("columns", []):
                    schema = column.replace("`", "")
                    if schema.lower() in [item.lower() for item in db_schema_copy.get(db_name, [])]:
                        pred_truth.append(schema)
                pred_truth_map[question_id] = pred_truth
    else:
        raise ValueError("请指定 json_file 或 mysql_config（或使用 --from-mysql）")

    _compute_recall_metrics(ground_truths, pred_truth_map)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Schema Linking 列级召回率评估，默认从 MySQL bird_benchmark_results_v1 读取")
    parser.add_argument("--pred", type=str, default=None, help="可选：从 JSONL 文件读取预测（不指定则从 MySQL 读取）")
    parser.add_argument("--question_id_start", type=int, default=89, help="仅评估 question_id >= 该值的样本（含），不传则无下限")
    parser.add_argument("--question_id_end", type=int, default=193, help="仅评估 question_id <= 该值的样本（含），不传则无上限")
    args = parser.parse_args()

    if args.pred:
        recall_get_column(json_file=args.pred, question_id_start=args.question_id_start, question_id_end=args.question_id_end)
    else:
        recall_get_column(mysql_config=DEFAULT_MYSQL_CONFIG, question_id_start=args.question_id_start, question_id_end=args.question_id_end)
