"""
将 BIRD benchmark 结果 JSON 文件导入 MySQL 表 bird_benchmark_results。

用法:
    uv run python experiments/benchmark/import_result_to_mysql.py experiments/data/bird_dev/result1.json

环境变量（可选）:
    MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE
    默认: localhost, 3306, root, 123456, data_agent
"""

import json
import os
import sys
from pathlib import Path

import pymysql

# 项目根目录
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

DEFAULT_CONFIG = {
    "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.environ.get("MYSQL_PORT", "3306")),
    "user": os.environ.get("MYSQL_USER", "root"),
    "password": os.environ.get("MYSQL_PASSWORD", "123456"),
    "database": os.environ.get("MYSQL_DATABASE", "data_agent"),
    "charset": "utf8mb4",
}


def get_config() -> dict:
    """返回 MySQL 连接配置。"""
    return DEFAULT_CONFIG.copy()


def get_pending_question_ids(config: dict, all_question_ids: list[int]) -> set[int]:
    """返回待处理的问题 ID 集合：数据库中不存在 或 success=0 的。"""
    conn = pymysql.connect(**config)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT question_id FROM bird_benchmark_results_coding_plan WHERE success = 1"
            )
            completed = {row[0] for row in cur.fetchall()}
        return set(all_question_ids) - completed
    finally:
        conn.close()


def upsert_result(conn, item: dict) -> None:
    """插入或更新单条结果到 bird_benchmark_results。"""
    question_id = item.get("question_id")
    if question_id is None:
        return
    db_id = item.get("db_id") or ""
    question = item.get("question") or ""
    success = 1 if item.get("success") else 0
    data_obj = item.get("data")
    data_json = json.dumps(data_obj, ensure_ascii=False) if data_obj is not None else None

    sql = """
        INSERT INTO bird_benchmark_results_coding_plan
            (question_id, db_id, question, success, data)
        VALUES (%s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            db_id = VALUES(db_id),
            question = VALUES(question),
            success = VALUES(success),
            data = VALUES(data)
    """
    with conn.cursor() as cur:
        cur.execute(sql, (question_id, db_id, question, success, data_json))
    conn.commit()


def save_result_to_db(config: dict, item: dict) -> None:
    """将单条结果保存到 bird_benchmark_results（自动管理连接）。"""
    conn = pymysql.connect(**config)
    try:
        upsert_result(conn, item)
    finally:
        conn.close()


def load_results(json_path: Path) -> list[dict]:
    """从 JSON 文件加载 benchmark 结果，过滤掉空项。"""
    if not json_path.exists():
        raise FileNotFoundError(f"文件不存在: {json_path}")
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        data = data.get("data", data.get("results", []))
    return [item for item in data if item is not None and isinstance(item, dict)]


def import_results(json_path: Path, config: dict | None = None) -> int:
    """将 JSON 结果导入 MySQL 表 bird_benchmark_results。返回导入条数。"""
    cfg = config or DEFAULT_CONFIG
    results = load_results(json_path)

    conn = pymysql.connect(**cfg)
    try:
        sql = """
            INSERT INTO bird_benchmark_results_coding_plan
                (question_id, db_id, question, success, data)
            VALUES (%s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                db_id = VALUES(db_id),
                question = VALUES(question),
                success = VALUES(success),
                data = VALUES(data)
        """
        rows = []
        for item in results:
            question_id = item.get("question_id")
            if question_id is None:
                continue
            db_id = item.get("db_id") or ""
            question = item.get("question") or ""
            success = 1 if item.get("success") else 0
            data_obj = item.get("data")
            data_json = json.dumps(data_obj, ensure_ascii=False) if data_obj is not None else None
            rows.append((question_id, db_id, question, success, data_json))

        with conn.cursor() as cur:
            cur.executemany(sql, rows)
        conn.commit()
        return len(rows)
    finally:
        conn.close()


def main() -> None:

    json_path = Path("D:/code/uv_project/ed-sql/experiments/data/bird_dev/result5.json")

    n = import_results(json_path)
    print(f"已导入 {n} 条记录到 bird_benchmark_results")


if __name__ == "__main__":
    main()
