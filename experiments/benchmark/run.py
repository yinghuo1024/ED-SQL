"""
在 BIRD-dev / Spider-2.0-Lite 测试集上跑 ED-SQL 评测。

前置条件：
1. 已运行 experiments.data.bird_dev.load_datasource 与 experiments.data.spider_2.0_lite.load_datasource，
   将数据库对接到 bird / spider 用户下。
2. ED-SQL 服务已启动（如 python server.py 或 uvicorn）。
3. 使用方式（在项目根目录）：
   python -m experiments.benchmark.run --dataset bird [--base-url http://localhost:8000] [--limit 10] [--output results/bird.json]
   python -m experiments.benchmark.run --dataset spider [--limit 10] [--output results/spider.json]
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

import requests

# 项目根
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# 实验用户及密码（与 load_datasource 中一致）
BENCHMARK_USERS = {
    "bird": {"username": "bird", "password": "bird_exp"},
    "spider": {"username": "spider", "password": "spider_exp"},
}

DATA_PATHS = {
    "bird": REPO_ROOT / "experiments" / "data" / "bird_dev" / "dev.json",
    "spider": None,  # 自动查找 dev.json / test.json
}


def _spider_test_path() -> Path:
    base = REPO_ROOT / "experiments" / "data" / "spider_2.0_lite"
    for name in ("dev.json", "test.json"):
        p = base / name
        if p.exists():
            return p
    return base / "dev.json"


def load_test_data(dataset: str) -> list[dict]:
    """加载测试集 JSON。每项需含 question / db_id，以及 gold SQL（SQL 或 query 键）。"""
    if dataset == "bird":
        path = DATA_PATHS["bird"]
    else:
        path = _spider_test_path()
    if not path.exists():
        raise FileNotFoundError(f"测试集不存在: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("questions", "data", "examples"):
            if key in data and isinstance(data[key], list):
                return data[key]
    return []


def login(base_url: str, username: str, password: str) -> tuple[str, int]:
    """登录获取 JWT 与 user_id。返回 (token, user_id)。"""
    r = requests.post(
        f"{base_url.rstrip('/')}/api/user/login",
        json={"username": username, "password": password},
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
    """获取当前用户的数据源列表（需传 user_id 以过滤）。"""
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


def nl2sql_chat(base_url: str, token: str, query: str, datasource_id: int, thread_id: str = None) -> dict:
    """调用 ED-SQL 非流式 chat，返回接口 data 字段（含 success, sql, execution_result 等）。"""
    payload = {"query": query, "datasource_id": datasource_id}
    if thread_id:
        payload["thread_id"] = thread_id
    r = requests.post(
        f"{base_url.rstrip('/')}/api/nl2sql/chat",
        json=payload,
        headers={"Authorization": f"Bearer {token}"},
        timeout=120,
    )
    r.raise_for_status()
    body = r.json()
    if not body.get("success"):
        return {"success": False, "error": body.get("detail") or body.get("message", "unknown")}
    return body.get("data") or {}


def normalize_sql(s: str) -> str:
    """简单规范化 SQL 便于比较：小写、合并空白、去末尾分号。"""
    if not s or not isinstance(s, str):
        return ""
    s = s.strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s.rstrip(";")


def run_benchmark(
    dataset: str,
    base_url: str = "http://localhost:8000",
    limit: int = None,
    output_path: Path = None,
) -> dict:
    """
    跑指定数据集的测试集，返回汇总与逐条结果。
    """
    if dataset not in BENCHMARK_USERS:
        raise ValueError(f"未知数据集: {dataset}，可选: {list(BENCHMARK_USERS)}")
    cred = BENCHMARK_USERS[dataset]
    items = load_test_data(dataset)
    if limit is not None and limit > 0:
        items = items[:limit]
    if not items:
        return {"dataset": dataset, "total": 0, "results": [], "metrics": {}}

    token, user_id = login(base_url, cred["username"], cred["password"])
    datasources = get_datasources(base_url, token, user_id)
    db_id_to_ds = {ds["database_name"]: ds for ds in datasources}
    # Spider 可能用绝对路径存 database_name，再建一份 name -> ds 的映射
    name_to_ds = {ds["name"]: ds for ds in datasources}

    results = []
    exact_match = 0
    for i, item in enumerate(items):
        db_id = item.get("db_id")
        question = item.get("question") or item.get("question_id")
        gold_sql = item.get("SQL") or item.get("query") or ""
        if not db_id:
            results.append({"index": i, "error": "missing db_id", "gold_sql": gold_sql})
            continue
        ds = db_id_to_ds.get(db_id) or name_to_ds.get(db_id)
        if not ds:
            results.append({"index": i, "db_id": db_id, "error": "datasource not found", "gold_sql": gold_sql})
            continue
        datasource_id = ds["id"]
        start = time.time()
        try:
            data = nl2sql_chat(base_url, token, question, datasource_id)
            elapsed = time.time() - start
            pred_sql = (data.get("sql") or "").strip()
            success = data.get("success", False)
            em = normalize_sql(pred_sql) == normalize_sql(gold_sql)
            if em:
                exact_match += 1
            results.append({
                "index": i,
                "question_id": item.get("question_id", i),
                "db_id": db_id,
                "question": question[:80] + "..." if len(question) > 80 else question,
                "gold_sql": gold_sql,
                "pred_sql": pred_sql,
                "success": success,
                "exact_match": em,
                "elapsed_sec": round(elapsed, 2),
                "error": data.get("error"),
            })
        except Exception as e:
            results.append({
                "index": i,
                "db_id": db_id,
                "error": str(e),
                "gold_sql": gold_sql,
            })
    total = len(results)
    metrics = {
        "total": total,
        "exact_match": exact_match,
        "exact_match_rate": round(exact_match / total, 4) if total else 0,
    }
    out = {"dataset": dataset, "base_url": base_url, "metrics": metrics, "results": results}
    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
        print(f"结果已写入: {output_path}")
    return out


def main():
    parser = argparse.ArgumentParser(description="ED-SQL 评测：在 BIRD-dev / Spider-2.0-Lite 上跑测试集")
    parser.add_argument("--dataset", choices=["bird", "spider"], required=True, help="数据集")
    parser.add_argument("--base-url", default="http://localhost:8000", help="ED-SQL 服务地址")
    parser.add_argument("--limit", type=int, default=None, help="最多跑多少条（默认全部）")
    parser.add_argument("--output", "-o", type=str, default=None, help="结果 JSON 输出路径")
    args = parser.parse_args()
    output_path = Path(args.output) if args.output else None
    if not output_path and args.dataset:
        output_path = REPO_ROOT / "experiments" / "benchmark" / "results" / f"{args.dataset}_results.json"
    result = run_benchmark(args.dataset, base_url=args.base_url, limit=args.limit, output_path=output_path)
    print(f"数据集: {result['dataset']}, 总数: {result['metrics']['total']}, "
          f"Exact Match: {result['metrics']['exact_match']}, "
          f"EM 率: {result['metrics']['exact_match_rate']}")


if __name__ == "__main__":
    main()
