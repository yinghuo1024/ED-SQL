"""实验用配置：Dev 集路径等，供 evaluation_SL 等脚本使用。"""
from pathlib import Path

# 实验目录 = evaluation 的上级
EXPERIMENTS_DIR = Path(__file__).resolve().parent
REPO_ROOT = EXPERIMENTS_DIR.parent

# Dev 集路径（BIRD dev.json）
DEV_JSON_PATH = REPO_ROOT / "experiments" / "data" / "bird_dev" / "dev.json"
# dev_tables.json：每个 db 的 schema，用于 get_all_schema
DEV_TABLES_PATH = REPO_ROOT / "experiments" / "data" / "bird_dev" / "dev_tables.json"


class DEV:
    """Dev 集配置，与 evaluation_SL 中使用的 DEV.dev_json_path 兼容。"""
    dev_json_path = str(DEV_JSON_PATH)
    dev_tables_path = str(DEV_TABLES_PATH)
