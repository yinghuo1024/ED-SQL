"""
将 BIRD-dev 的数据库注册到 ED-SQL 数据源，并绑定到用户「bird」下。

使用 SQLite：所有相关 .sqlite 文件需放在项目根目录的 sqlite 文件夹下。
要注册的数据库名在 database_name_list 中，文件名需为 {db_id}.sqlite（如 california_schools.sqlite）。

使用前请确保：
1. 已安装项目依赖，且能导入 src（在项目根目录执行：python -m experiments.data.bird_dev.load_datasource）
2. sqlite 目录下存在 database_name_list 中列出的对应 .sqlite 文件
"""
import sys
from pathlib import Path

# 保证项目根在 path 中
REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

SQLITE_DIR = REPO_ROOT / "sqlite"

from src.models.dto.request import DataSourceCreate
from src.service.datasource_service import DataSourceService
from src.service.user_service import UserService
from src.models.dto.request import UserCreate
from src.utils.hash_utils import hash_password


database_name_list = [
    "california_schools",
]

def get_or_create_bird_user():
    """获取或创建用户名为 bird 的用户。"""
    user = UserService.get_by_username("bird")
    if user:
        return user
    # 创建用户（实验用默认密码）
    user = UserService.create(
        UserCreate(
            username="bird",
            email="bird@experiment.local",
            password_hash=hash_password("bird_exp"),
            status="active",
        )
    )
    print(f"已创建用户: bird (id={user.id})")
    return user


def get_db_ids_with_sqlite(db_ids: list[str]) -> list[tuple[str, Path]]:
    """
    对给定的 db_id 列表，只保留在 sqlite 目录下存在对应 .sqlite 文件的项。
    返回 [(db_id, sqlite_file_path), ...]。
    """
    result = []
    for db_id in db_ids:
        candidate = SQLITE_DIR / f"{db_id}.sqlite"
        if candidate.exists():
            result.append((db_id, candidate))
            continue
        alt = SQLITE_DIR / f"{db_id.capitalize()}.sqlite"
        if alt.exists():
            result.append((db_id, alt))
            continue
        print(f"  [跳过] 未找到 sqlite 文件: {db_id} (查找 {candidate} 或 {alt})")
    return result


def load_bird_datasources(
    sqlite_dir: Path = None,
    dry_run: bool = False,
):
    """
    将 database_name_list 中、且在 sqlite 目录下有对应 .sqlite 文件的数据库注册为 SQLite 数据源，绑定到用户 bird。

    :param sqlite_dir: sqlite 目录，默认 REPO_ROOT / "sqlite"
    :param dry_run: 若为 True 仅打印将要创建的 db_id，不写入
    """
    sqlite_dir = sqlite_dir or SQLITE_DIR
    if not sqlite_dir.is_dir():
        raise FileNotFoundError(f"未找到 sqlite 目录: {sqlite_dir}")

    pairs = get_db_ids_with_sqlite(database_name_list)
    if not pairs:
        print("没有在 sqlite 目录下找到与 dev.json 中 db_id 对应的 .sqlite 文件")
        return

    bird_user = get_or_create_bird_user()
    created = 0
    skipped = 0
    for db_id, sqlite_path in pairs:
        # 数据源使用文件名作为 database_name，以便 DataSourceService 解析到项目 sqlite 目录
        database_name = sqlite_path.name
        existing = DataSourceService.get_by_database_name(database_name)
        if existing:
            if existing.user_id != bird_user.id:
                print(f"  [跳过] 数据源已存在且归属其他用户: {db_id}")
            skipped += 1
            continue
        if dry_run:
            print(f"  [dry-run] 将创建: {db_id} -> {database_name}")
            created += 1
            continue
        try:
            DataSourceService.create(
                DataSourceCreate(
                    name=db_id,
                    type="sqlite",
                    database_name=database_name,
                    description=f"BIRD-dev 数据库: {db_id} (SQLite)",
                    user_id=bird_user.id,
                )
            )
            created += 1
            print(f"  已注册: {db_id} -> {database_name}")
        except Exception as e:
            print(f"  注册失败 {db_id}: {e}")
    print(f"完成: 新建 {created}, 跳过 {skipped}, 共 {len(pairs)} 个有对应 sqlite 文件的 db_id")


def main():
    dry_run = "--dry-run" in sys.argv
    load_bird_datasources(dry_run=dry_run)


if __name__ == "__main__":
    main()
