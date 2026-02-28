"""
从 BIRD dev_tables.json 更新数据源中的表、列信息，并同步主键和外键。

约定：
- table_names_original：原始表名（对应数据源中的表 name）
- table_names：表中文名（对应 name_cn）
- column_names_original：[[table_index, column_name], ...]，列名为原始列名
- column_names：[[table_index, column_name_cn], ...]，列中文名
- primary_keys：主键列索引列表（与 column_names_original 下标一致，可为单整数或 [i,j] 复合主键）
- foreign_keys：[[本表列索引, 被引用列索引], ...]，本表列索引即外键列

用法：
    uv run python experiments/data/update_datasource_from_dev_tables.py [dev_tables.json路径]
    默认路径: experiments/data/bird_dev/dev_tables.json

数据源通过 database_name 与 dev_tables 的 db_id 匹配；若某 db_id 在系统中不存在数据源则跳过。

注意：脚本仅依赖系统库与 DO 模型，不导入 service 层，避免循环依赖。

环境变量：需配置系统库连接，否则会报「连接池未初始化」。在项目根目录 .env 中设置，例如：
  # ==================== data agent database ====================
  DATABASE_URI=mysql+pymysql://root:123456@127.0.0.1:3306/data_agent
  DATABASE_NAME=data_agent
"""

import json
import sys
from pathlib import Path

# 项目根目录
REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# 独立脚本需主动加载 .env，否则 DATABASE_URI 等不会被读取（load_dotenv 仅在 app 启动时调用）
from dotenv import load_dotenv
load_dotenv(REPO_ROOT / ".env")

from sqlmodel import select

from src.core.system_database import get_system_db
from src.models.do import DataSource, Table, Column


def _primary_key_column_indices(primary_keys: list) -> set[int]:
    """将 primary_keys 转为列索引集合（含复合主键中的每一列）。"""
    indices = set()
    for item in primary_keys:
        if isinstance(item, list):
            indices.update(item)
        else:
            indices.add(int(item))
    return indices


def _foreign_key_column_indices(foreign_keys: list) -> set[int]:
    """将 foreign_keys 转为“本表中外键列”的列索引集合。每项 [a, b] 中 a 为本表列索引。"""
    return {int(pair[0]) for pair in foreign_keys}


def _column_type_at(i: int, column_types: list) -> str:
    """取第 i 列的类型（column_types 与 column_names_original 下标一一对应）。"""
    if not column_types or i < 0 or i >= len(column_types):
        return "text"
    return column_types[i] or "text"


def load_dev_tables(path: Path) -> list[dict]:
    """加载 dev_tables.json。"""
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {path}")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, list):
        raise ValueError("dev_tables.json 应为数组")
    return data


def update_datasource_from_schema(schema: dict) -> tuple[int, int]:
    """
    用一条 dev_tables 的 schema 更新对应数据源下的表、列及主键/外键。
    返回 (更新的表数, 更新的列数)。使用系统库 Session，不依赖 service 层。
    """
    db_id = schema.get("db_id")
    if not db_id:
        return 0, 0

    with get_system_db().get_session() as session:
        datasource = session.exec(
            select(DataSource).where(DataSource.database_name == db_id)
        ).first()
        if not datasource:
            print(f"  跳过 db_id={db_id}: 未找到匹配的数据源(database_name)")
            return 0, 0

        data_source_id = datasource.id
        table_names_original = schema.get("table_names_original") or []
        table_names = schema.get("table_names") or []
        column_names_original = schema.get("column_names_original") or []
        column_names = schema.get("column_names") or []
        column_types = schema.get("column_types") or []
        primary_keys = schema.get("primary_keys") or []
        foreign_keys = schema.get("foreign_keys") or []

        pk_indices = _primary_key_column_indices(primary_keys)
        fk_indices = _foreign_key_column_indices(foreign_keys)

        # 1) 创建/更新表，并记录 原始表名 -> table_id
        table_name_to_id: dict[str, int] = {}
        for i, orig in enumerate(table_names_original):
            name_cn = table_names[i] if i < len(table_names) else orig
            existing = session.exec(
                select(Table).where(
                    Table.data_source_id == data_source_id,
                    Table.name == orig,
                )
            ).first()
            if existing:
                existing.name_cn = name_cn or None
                session.add(existing)
                table_name_to_id[orig] = existing.id
            else:
                t = Table(
                    data_source_id=data_source_id,
                    name=orig,
                    name_cn=name_cn or None,
                )
                session.add(t)
                session.flush()
                table_name_to_id[orig] = t.id
        session.commit()

        tables_updated = len(table_names_original)

        # 2) 列：按 column_names_original 顺序，跳过 [-1, "*"]；position 为表内顺序
        columns_updated = 0
        table_position: dict[str, int] = {t: 0 for t in table_names_original}
        for col_idx, orig_item in enumerate(column_names_original):
            if orig_item[0] == -1 and orig_item[1] == "*":
                continue
            table_idx = orig_item[0]
            col_name_orig = orig_item[1]
            if table_idx < 0 or table_idx >= len(table_names_original):
                continue
            table_orig_name = table_names_original[table_idx]
            table_id = table_name_to_id.get(table_orig_name)
            if not table_id:
                continue

            col_name_cn = ""
            if col_idx < len(column_names) and column_names[col_idx][0] == table_idx:
                col_name_cn = column_names[col_idx][1] or ""

            col_type = _column_type_at(col_idx, column_types)
            is_pk = col_idx in pk_indices
            is_fk = col_idx in fk_indices
            position = table_position[table_orig_name]
            table_position[table_orig_name] += 1

            existing_col = session.exec(
                select(Column).where(
                    Column.table_id == table_id,
                    Column.name == col_name_orig,
                )
            ).first()
            if existing_col:
                existing_col.name_cn = col_name_cn or None
                existing_col.data_type = col_type
                existing_col.is_primary_key = is_pk
                existing_col.is_foreign_key = is_fk
                existing_col.position = position
                session.add(existing_col)
            else:
                session.add(
                    Column(
                        table_id=table_id,
                        name=col_name_orig,
                        name_cn=col_name_cn or None,
                        data_type=col_type,
                        is_primary_key=is_pk,
                        is_foreign_key=is_fk,
                        position=position,
                    )
                )
            columns_updated += 1
        session.commit()

    return tables_updated, columns_updated


def main() -> None:
    default_path = REPO_ROOT / "experiments" / "data" / "bird_dev" / "dev_tables.json"
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else default_path
    path = path if path.is_absolute() else (REPO_ROOT / path)

    schemas = load_dev_tables(path)
    print(f"已加载 {len(schemas)} 个 schema，开始更新数据源表/列与主键、外键…")

    total_tables = 0
    total_columns = 0
    try:
        for schema in schemas:
            db_id = schema.get("db_id", "?")
            print(f"处理 db_id={db_id} …")
            t, c = update_datasource_from_schema(schema)
            total_tables += t
            total_columns += c
            if t or c:
                print(f"  -> 表 {t}，列 {c}")
        print(f"完成。共更新 表 {total_tables}，列 {total_columns}")
    except RuntimeError as e:
        if "连接池未初始化" in str(e) or "DATA_AGENT_DATABASE_URI" in str(e):
            print("错误: 系统数据库未配置。", file=sys.stderr)
            print("请设置环境变量 DATABASE_URI，或在项目根目录 .env 中配置，例如:", file=sys.stderr)
            print("  DATABASE_URI=sqlite:///./data_agent.db", file=sys.stderr)
            print("  DATABASE_URI=mysql+pymysql://root:123456@127.0.0.1:3306/data_agent", file=sys.stderr)
            sys.exit(1)
        raise


if __name__ == "__main__":
    main()
