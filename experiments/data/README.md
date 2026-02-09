# 实验数据集说明

本目录存放 NL2SQL 评测用数据集。当前计划在以下两个数据集上进行实验：

---

## 1. BIRD-dev

| 项目 | 说明 |
|------|------|
| **全称** | Big Bench for Large-scale Database Grounded Text-to-SQL（dev 划分） |
| **特点** | 大规模、多领域，含复杂 schema 与困难 SQL；强调数据库内容理解与推理 |
| **子目录** | `bird-dev/` — 请将 BIRD 的 dev 集数据置于此目录 |
| **获取** | [BIRD Benchmark](https://bird-bench.github.io/)（GitHub / 官方链接） |

常见文件：`dev.json`（或按表拆分的 JSON）、对应数据库文件或 schema 描述。具体格式以官方为准。

---

## 2. Spider-2.0-Lite

| 项目 | 说明 |
|------|------|
| **全称** | Spider 2.0 的 Lite 子集 |
| **特点** | 跨域 Text-to-SQL，Lite 通常为精简/子集，便于快速评测与消融 |
| **子目录** | `spider-2.0-lite/` — 请将 Spider 2.0 Lite 数据置于此目录 |
| **获取** | Spider 2.0 或 Spider 1.0 官方仓库中的 Lite 划分（请以你实际使用的版本为准） |

常见文件：`*.json`（含 `question`、`query`/`SQL`、`db_id` 等）、各库的 schema 或 sqlite 文件。

---

## 使用说明

- 数据文件**不随仓库提交**（体量大、可能涉及许可）。请自行下载后放入对应子目录。
- Benchmark 脚本（`experiments/benchmark/`）读取本目录下的数据，调用 ED-SQL 接口进行评测；请保证数据路径与脚本中的配置一致（如 `data/bird-dev/dev.json`、`data/spider-2.0-lite/...`）。
