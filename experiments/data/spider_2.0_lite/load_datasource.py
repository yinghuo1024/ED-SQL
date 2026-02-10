"""
将 Spider-2.0-Lite 的数据库注册到 ED-SQL 数据源，并绑定到用户「spider」下。

使用前请确保：
1. 已安装项目依赖，且能导入 src（在项目根目录执行：python -m experiments.data.spider_2.0_lite.load_datasource）
2. Spider 2.0 Lite 数据已放入本目录，结构建议为：
   - dev.json 或 test.json（含 question / db_id / query 等）
   - database/<db_id>/<db_id>.sqlite
3. 环境变量（可选）：
   - SPIDER_DATABASE_DIR: 数据库根目录，默认为本目录下的 database
"""

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.models.dto.request import DataSourceCreate
from src.service.datasource_service import DataSourceService
from src.service.user_service import UserService
from src.models.dto.request import UserCreate
from src.utils.hash_utils import hash_password


def get_or_create_spider_user():
    """获取或创建用户名为 spider 的用户。"""
    user = UserService.get_by_username("spider")
    if user:
        return user
    user = UserService.create(
        UserCreate(
            username="spider",
            email="spider@experiment.local",
            password_hash=hash_password("spider_exp"),
            status="active",
        )
    )
    print(f"已创建用户: spider (id={user.id})")
    return user


def collect_db_ids_from_json(json_path: Path) -> list[str]:
    """从 Spider 格式的 JSON（含 db_id）中收集不重复的 db_id。"""
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return sorted({item.get("db_id") for item in data if item.get("db_id")})
    if isinstance(data, dict):
        # 部分数据集格式为 {"questions": [...], "db_ids": [...]} 等
        if "db_id" in data:
            return [data["db_id"]]
        for key in ("questions", "data", "examples"):
            if key in data and isinstance(data[key], list):
                return sorted({x.get("db_id") for x in data[key] if x.get("db_id")})
    return []


def collect_db_ids_from_dir(database_dir: Path) -> list[str]:
    """扫描 database_dir 下子目录，每个子目录名视为 db_id（若其内有 <db_id>.sqlite）。"""
    if not database_dir.is_dir():
        return []
    db_ids = []
    for sub in database_dir.iterdir():
        if not sub.is_dir():
            continue
        db_id = sub.name
        sqlite_file = sub / f"{db_id}.sqlite"
        if sqlite_file.exists():
            db_ids.append(db_id)
    return sorted(db_ids)


def load_spider_datasources(
    data_dir: Path,
    database_dir: Path = None,
    questions_json: Path = None,
    dry_run: bool = False,
):
    """
    将 Spider-2.0-Lite 中出现的所有 db_id 注册为数据源（SQLite），绑定到用户 spider。

    :param data_dir: Spider 数据根目录（如 experiments/data/spider_2.0_lite）
    :param database_dir: 数据库文件根目录，默认 data_dir/database
    :param questions_json: 题目 JSON 路径，用于收集 db_id；默认在 data_dir 下找 dev.json / test.json
    :param dry_run: 仅打印不写入
    """
    database_dir = database_dir or data_dir / "database"
    database_dir = Path(os.environ.get("SPIDER_DATABASE_DIR", str(database_dir)))
    if not database_dir.is_dir():
        print(f"目录不存在: {database_dir}，请先放置 Spider 的 database 目录")
        return

    db_ids = []
    if questions_json and questions_json.exists():
        db_ids = collect_db_ids_from_json(questions_json)
    if not db_ids:
        for name in ("dev.json", "test.json", "train_spider.json"):
            p = data_dir / name
            if p.exists():
                db_ids = collect_db_ids_from_json(p)
                break
    if not db_ids:
        db_ids = collect_db_ids_from_dir(database_dir)
    if not db_ids:
        print("未找到任何 db_id（请放置 dev.json/test.json 或 database/<db_id>/<db_id>.sqlite）")
        return

    spider_user = get_or_create_spider_user()
    created = 0
    skipped = 0
    for db_id in db_ids:
        sqlite_path = database_dir / db_id / f"{db_id}.sqlite"
        if not sqlite_path.exists():
            print(f"  [跳过] 文件不存在: {sqlite_path}")
            skipped += 1
            continue
        # SQLite 使用绝对路径，DataSourceService 会原样使用
        db_name = str(sqlite_path.resolve())
        existing = DataSourceService.get_by_database_name(db_name)
        if not existing:
            # 也按 database_name 为 db_id 查一次（可能之前用相对路径注册的）
            existing = DataSourceService.get_by_database_name(db_id)
        if existing:
            if existing.user_id != spider_user.id:
                print(f"  [跳过] 数据源已存在且归属其他用户: {db_id}")
            skipped += 1
            continue
        if dry_run:
            print(f"  [dry-run] 将创建: {db_id} -> {sqlite_path}")
            created += 1
            continue
        try:
            DataSourceService.create(
                DataSourceCreate(
                    name=db_id,
                    type="sqlite",
                    host="",
                    port=0,
                    database_name=db_name,
                    username="",
                    password="",
                    description=f"Spider-2.0-Lite: {db_id}",
                    user_id=spider_user.id,
                )
            )
            created += 1
            print(f"  已注册: {db_id}")
        except Exception as e:
            print(f"  注册失败 {db_id}: {e}")
    print(f"完成: 新建 {created}, 跳过 {skipped}, 共 {len(db_ids)} 个 db_id")


def main():
    data_dir = Path(__file__).resolve().parent
    questions_json = None
    for name in ("dev.json", "test.json"):
        p = data_dir / name
        if p.exists():
            questions_json = p
            break
    dry_run = "--dry-run" in sys.argv
    load_spider_datasources(data_dir, questions_json=questions_json, dry_run=dry_run)


if __name__ == "__main__":
    main()
