# 实验目录说明

本目录用于存放论文实验相关代码与数据，与主项目代码隔离，便于复现与维护。

## 子目录作用

| 目录 | 作用 |
|------|------|
| **benchmark/** | 评测脚本。调用 ED-SQL 接口（如 `/api/nl2sql/chat`），在测试集上跑题，计算准确率、执行匹配率、延迟等指标，输出原始结果或汇总 JSON/CSV。 |
| **scripts/** | 后处理与可视化。读取 benchmark 输出，画图（准确率曲线、对比图）、生成论文用表格、统计与消融结果汇总。 |
| **data/** | 测试集与标注。存放 NL2SQL 评测用的（问题, 标准 SQL / 标准答案）等，体量大时可配合 `.gitignore` 或 git-lfs。 |

## 使用建议

- 运行 benchmark 前需先启动 ED-SQL 服务（如 `python server.py`）。
- 实验依赖（pandas、matplotlib 等）可放在本目录下的 `requirements.txt` 或项目根目录 `pyproject.toml` 的 optional 依赖中，与主服务依赖隔离。
