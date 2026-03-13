"""
测试：读取 BIRD-dev dev.json，调用 ED-SQL /api/nl2sql/chat 将自然语言转为 SQL。

前置条件：
- ED-SQL 服务已启动（如 uvicorn，默认 127.0.0.1:8000）
- 已运行 experiments.data.bird_dev.load_datasource，将 BIRD 数据库对接到 bird 用户
- MySQL 表 bird_benchmark_results 已创建

流程：先从 bird_benchmark_results 中找出待处理问题（success=0 或不存在），仅对这些问题生成 NL2SQL，并保存到数据库。
"""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from tqdm import tqdm

# 项目根目录
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from experiments.data.import_result_to_mysql import get_config, get_pending_question_ids, save_result_to_db

DEV_JSON_PATH = REPO_ROOT / "experiments" / "data" / "bird_dev" / "dev.json"
BASE_URL = os.environ.get("ED_SQL_BASE_URL", "http://127.0.0.1:8000")
BENCHMARK_USER = {"username": "bird", "password": "123456"}
# 线程池大小，可通过环境变量 BIRD_MAX_WORKERS 覆盖（过大会压垮服务端，建议 4～8）
MAX_WORKERS = int(os.environ.get("BIRD_MAX_WORKERS", "8"))

def load_dev_data(
    limit: int | None = None,
    question_id_min: int | None = None,
    question_id_max: int | None = None,
) -> list[dict]:
    """读取 data/bird_dev/dev.json，每项含 question_id, db_id, question, evidence, SQL。

    可选 question_id 区间：仅保留 question_id_min <= question_id <= question_id_max 的样本（含端点）。
    """
    if not DEV_JSON_PATH.exists():
        raise FileNotFoundError(f"测试集不存在: {DEV_JSON_PATH}")
    with open(DEV_JSON_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        data = data.get("data", data.get("questions", []))
    if question_id_min is not None or question_id_max is not None:
        filtered = []
        for item in data:
            qid = item.get("question_id")
            if qid is None:
                continue
            if question_id_min is not None and qid < question_id_min:
                continue
            if question_id_max is not None and qid > question_id_max:
                continue
            filtered.append(item)
        data = filtered
    if limit is not None and limit > 0:
        data = data[:limit]
    return data


def login(base_url: str) -> tuple[str, int]:
    """登录获取 JWT 与 user_id。返回 (token, user_id)。"""
    r = requests.post(
        f"{base_url.rstrip('/')}/api/user/login",
        json=BENCHMARK_USER,
        timeout=30,
    )
    r.raise_for_status()
    body = r.json()
    if not body.get("success"):
        raise RuntimeError(f"登录失败: {body}")
    data = body.get("data") or {}
    token = data.get("token")
    user_id = data.get("id")
    if not token or user_id is None:
        raise RuntimeError(f"登录响应缺少 token 或 id: {data}")
    return token, user_id


def get_datasources(base_url: str, token: str, user_id: int) -> list[dict]:
    """获取当前用户的数据源列表。"""
    r = requests.get(
        f"{base_url.rstrip('/')}/api/nl2sql/schema/datasource",
        params={"user_id": user_id, "limit": 1000},
        headers={"Authorization": f"Bearer {token}"},
        timeout=30,
    )
    r.raise_for_status()
    body = r.json()
    if not body.get("success"):
        raise RuntimeError(f"获取数据源失败: {body}")
    return body.get("data") or []


def nl2sql_chat(
    base_url: str,
    token: str,
    query: str,
    datasource_id: int,
    domain_knowledge: str = "",
    thread_id: str | None = None,
) -> dict:
    """调用 127.0.0.1:8000/api/nl2sql/chat，将自然语言转为 SQL。返回接口 data 字段。"""
    payload = {
        "query": query,
        "datasource_id": datasource_id,
        "domain_knowledge": domain_knowledge or "",
    }
    if thread_id:
        payload["thread_id"] = thread_id
    r = requests.post(
        f"{base_url.rstrip('/')}/api/nl2sql/chat",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=2400,
    )
    body = r.json()
    if not body.get("success"):
        return {"success": False, "error": body.get("detail") or body.get("message", "unknown")}
    return body.get("data", {})

def _get_db_id_by_db_name(datasources: list[dict], db_name: str) -> int | None:
    for ds in datasources:
        if ds.get("database_name") == db_name:
            return ds["id"]
    return None


def _process_one(
    item: dict,
    base_url: str,
    token: str,
    datasources: list[dict],
) -> dict:
    """处理单条样本并返回结果 dict（供线程池调用）。统一含 gold_sql、pred_sql、success、error 便于评测。"""
    db_name = item.get("db_id")
    ds_id = _get_db_id_by_db_name(datasources, db_name)
    try:
        r = nl2sql_chat(
            base_url,
            token,
            query=item["question"],
            datasource_id=ds_id,
            domain_knowledge=item.get("evidence") or "",
        )
        return {
            "question_id": item.get("question_id"),
            "db_id": db_name,
            "question": item.get("question"),
            "success": r.get("success", False),
            "data": r,
        }
    except requests.RequestException as e:
        return {
            "question_id": item.get("question_id"),
            "db_id": db_name,
            "question": item.get("question"),
            "success": False,
            "data": None,
        }


def run_and_save_to_db(
    base_url: str,
    token: str,
    datasources: list[dict],
    qmin: int | None = None,
    qmax: int | None = None,
    max_workers: int | None = None,
    mysql_config: dict | None = None,
) -> list[dict]:
    """先查数据库中待处理问题（success=0 或不存在），仅对这些问题调用 chat，结果存入 bird_benchmark_results。"""
    cfg = mysql_config or get_config()
    all_data = load_dev_data(question_id_min=qmin, question_id_max=qmax)
    all_question_ids = [item["question_id"] for item in all_data if item.get("question_id") is not None]
    pending_ids = get_pending_question_ids(cfg, all_question_ids)
    pending_data = [item for item in all_data if item.get("question_id") in pending_ids]

    if not pending_data:
        print("无待处理问题，跳过。")
        return []

    workers = max_workers if max_workers is not None else MAX_WORKERS
    results: list[dict] = []

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(_process_one, item, base_url, token, datasources): item
            for item in pending_data
        }
        for future in tqdm(as_completed(futures), total=len(futures), desc="NL2SQL", unit="条", ncols=100):
            item = futures[future]
            try:
                result = future.result()
            except Exception:
                result = {
                    "question_id": item.get("question_id"),
                    "db_id": item.get("db_id"),
                    "question": item.get("question"),
                    "success": False,
                    "data": None,
                }
            results.append(result)
            save_result_to_db(cfg, result)

    return results


if __name__ == "__main__":

    token, user_id = login(BASE_URL)
    datasources = get_datasources(BASE_URL, token, user_id)

    results = run_and_save_to_db(
        BASE_URL, token, datasources,
        qmin=1, qmax=200,
    )
    print(f"已处理 {len(results)} 条，结果已存入 bird_benchmark_results")
