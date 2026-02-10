# 实验目录说明

本目录用于存放论文实验相关代码与数据，与主项目代码隔离，便于复现与维护。

## 子目录作用

| 目录 | 作用 |
|------|------|
| **benchmark/** | 评测脚本。调用 ED-SQL 接口（如 `/api/nl2sql/chat`），在测试集上跑题，计算准确率、执行匹配率、延迟等指标，输出原始结果或汇总 JSON/CSV。 |
| **scripts/** | 后处理与可视化。读取 benchmark 输出，画图（准确率曲线、对比图）、生成论文用表格、统计与消融结果汇总。 |
| **data/** | 测试集与标注。存放 NL2SQL 评测用的（问题, 标准 SQL / 标准答案）等，体量大时可配合 `.gitignore` 或 git-lfs。 |

## 实验步骤

### 1. 将数据库对接到对应用户

- **BIRD-dev → bird 用户**（在项目根目录执行）：
  ```bash
  # 需先准备好 BIRD 的 MySQL 及 dev.json。可选环境变量：BIRD_MYSQL_HOST, BIRD_MYSQL_PORT, BIRD_MYSQL_USER, BIRD_MYSQL_PASSWORD
  python -m experiments.data.bird_dev.load_datasource
  ```
- **Spider-2.0-Lite → spider 用户**：
  ```bash
  # 需先准备好 Spider 2.0 Lite 的 dev.json/test.json 及 database/<db_id>/<db_id>.sqlite
  python -m experiments.data.spider_2.0_lite.load_datasource
  ```

### 2. 在测试集上跑评测

先启动 ED-SQL 服务，再执行：

```bash
# BIRD-dev 测试集（可选 --limit 限制条数，--output 指定输出路径）
python -m experiments.benchmark.run --dataset bird --limit 10 --output experiments/benchmark/results/bird_results.json

# Spider-2.0-Lite 测试集
python -m experiments.benchmark.run --dataset spider --limit 10 --output experiments/benchmark/results/spider_results.json
```

评测结果会包含每条题目的预测 SQL、标准 SQL、是否 Exact Match 及汇总指标（exact_match_rate 等）。

## 使用建议

- 运行 benchmark 前需先启动 ED-SQL 服务（如 `python server.py`）。
- 实验依赖（pandas、matplotlib 等）可放在本目录下的 `requirements.txt` 或项目根目录 `pyproject.toml` 的 optional 依赖中，与主服务依赖隔离。
