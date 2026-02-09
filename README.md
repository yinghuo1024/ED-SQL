# ED-SQL

[English](README.en.md)

**ED-SQL（Execution-Driven NL2SQL）**：基于大语言模型的**执行驱动**自然语言转 SQL 系统。通过「生成 → 验证 → 执行 → 出错则修正」的闭环，在指定数据源上完成问答并返回 SQL 与执行结果。

本分支仅实现 **ED-SQL** 方法，不包含 Data Agent、报告模式或多代理主任务。

---

## ED-SQL 方法概览

| 阶段 | 说明 |
|------|------|
| **Planner** | ReAct Agent，通过工具调用决定下一步（Schema 链接 / SQL 生成 / 列值探索） |
| **Schema Linking** | 基于 Token 的 Schema 检索，得到与问题相关的表/列候选（M_schema） |
| **SQL 生成** | 根据用户问题与 M_schema 由 LLM 生成 SQL，支持基于验证/执行结果的修订 |
| **验证** | 对生成的 SQL 做语法与安全校验，不通过则生成修订计划 |
| **执行** | 在目标数据源上执行 SQL，失败时反馈错误并驱动下一轮修正 |

整体为 **LangGraph 工作流**：主图包含 `planner` 与 `tools` 节点；工具内部调用 **schema_linker** 子图与 **sql_generator** 子图（generate → validate → execute）。实现见 `src/graph/builder.py`、`src/graph/sub_nodes.py` 与 `src/nl2sql/execution_driven_sql.py`。

---

## 功能与能力

| 能力 | 说明 |
|------|------|
| **ED-SQL 对话** | 非流式 `/api/nl2sql/chat`、流式 `/api/nl2sql/chat/stream`，入参为 `query`、`datasource_id`、`thread_id` |
| **Schema 管理** | 数据源 CRUD、同步数据库 Schema、向量化、Schema Linking，为 ED-SQL 提供 M_schema |
| **Excel 导入** | 从 Excel（`data/数据表结构模板.xlsx`）导入表结构并向量化（如 Milvus），供检索使用 |
| **前端** | Vue + Vite 管理/对话 UI，默认端口 3001，`/api` 代理到后端 |

---

## 项目结构

```
data-agent/
├── src/
│   ├── agents/             # NL2SQL Agent 封装（调用图、流式）
│   ├── core/               # 配置、LLM、向量库、系统库、数据库等
│   ├── graph/              # ED-SQL 图：builder（execution_driven）、main_nodes、sub_nodes
│   ├── memory/             # 上下文与检查点（图状态持久化）
│   ├── models/             # 数据模型（DO / DTO）
│   ├── nl2sql/             # ED-SQL 核心：execution_driven_sql（生成/验证/执行）、base_nl2sql
│   ├── prompts/            # 提示词模板（如 sql_generation）
│   ├── schema_linking/     # Schema 链接（TokenExploratory 等），供 planner 工具调用
│   ├── server/             # FastAPI 路由与请求模型
│   ├── service/            # 数据源、Schema、样本等业务服务
│   ├── tools/              # Schema 探索、链接、SQL 生成等（planner 可用工具）
│   └── utils/              # 通用工具
├── frontend/               # Vue + Vite 前端
├── data/                   # 示例数据与 Excel 模板
├── conf.yaml               # LLM/服务配置（需自行填写 API Key 等）
├── .env.example            # 环境变量示例
├── server.py               # 后端启动入口（ED-SQL API）
├── pyproject.toml
└── uv.lock
```

---

## 环境要求

- **Python** ≥ 3.12  
- **依赖管理**：推荐 [uv](https://github.com/astral-sh/uv)  
- **前端**（可选）：Node.js ≥ 18  
- **外部服务**（按需）：MySQL / PostgreSQL（系统库 + 业务数据源）、Milvus（Schema 向量检索）、Neo4j（若使用图检索）

---

## 快速开始

### 1. 安装依赖

```bash
uv sync
```

### 2. 配置

#### 2.1 LLM 配置：`conf.yaml`

项目根目录需有 `conf.yaml`。若仓库仅提供 `conf.yml`，请复制并重命名：

```bash
# Windows
copy conf.yml conf.yaml

# Linux / macOS
cp conf.yml conf.yaml
```

在 `conf.yaml` 中配置各模型（API Key 建议用环境变量 `$XXX__api_key` 引用），例如：

```yaml
BASIC_MODEL:
  base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
  model: qwen3-max
  api_key: $BASIC_MODEL__api_key

REASONING_MODEL:
  base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
  model: qwen3-max
  api_key: $REASONING_MODEL__api_key

CODE_MODEL:
  base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
  model: qwen3-max
  api_key: $CODE_MODEL__api_key

EMBEDDING_MODEL:
  base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
  model: text-embedding-v4
  api_key: $EMBEDDING_MODEL__api_key

RERANK_MODEL:
  base_url: https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank
  model: qwen3-rerank
  api_key: $RERANK_MODEL__api_key
```

#### 2.2 环境变量：`.env`

在项目根目录创建 `.env`（可参考 `.env.example`），常用项示例：

```bash
# LLM API Key（与 conf.yaml 中的 $xxx 对应）
BASIC_MODEL__api_key=your_key
REASONING_MODEL__api_key=your_key
CODE_MODEL__api_key=your_key
EMBEDDING_MODEL__api_key=your_key
RERANK_MODEL__api_key=your_key

# 系统库（数据源、Schema 等元数据，建议先用 SQLite 跑通）
DATABASE_URI=sqlite:///./data_agent.db

# CORS（与前端端口一致，默认 3001）
ALLOWED_ORIGINS=http://localhost:3001

# Milvus（按需；Schema 向量检索）
# MILVUS_URI=http://localhost:19530
# MILVUS_COLLECTION=documents

# Neo4j（按需）
# NEO4J_URI=bolt://localhost:7687
# NEO4J_USER=neo4j
# NEO4J_PASSWORD=your_password
```

实际生效变量以 `src/core/config.py` 及相关模块为准。

### 3. 启动后端

```bash
uv run server.py --host 0.0.0.0 --port 8000 --log-level info
```

- **Swagger UI**：<http://localhost:8000/docs>  
- **ReDoc**：<http://localhost:8000/redoc>

### 4. 启动前端（可选）

```bash
cd frontend
npm install
npm run dev
```

前端默认端口 3001，并将 `/api` 代理到 `http://localhost:8000`（见 `frontend/vite.config.ts`）。

---

## 主要 API

### ED-SQL 对话（NL2SQL）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/nl2sql/chat` | ED-SQL 非流式，返回完整结果 |
| POST | `/api/nl2sql/chat/stream` | ED-SQL 流式（SSE） |

请求体示例：`{ "query": "自然语言问题", "datasource_id": 1, "thread_id": "可选，不传则自动生成" }`。

### 数据源与 Schema（为 ED-SQL 提供数据源与 M_schema）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/nl2sql/schema/datasource/create` | 创建数据源 |
| GET  | `/api/nl2sql/schema/datasource` | 数据源列表 |
| GET  | `/api/nl2sql/schema/datasource/{id}` | 数据源详情 |
| PUT  | `/api/nl2sql/schema/datasource/{id}` | 更新数据源 |
| DELETE | `/api/nl2sql/schema/datasource/{id}` | 删除数据源 |
| POST | `/api/nl2sql/schema/datasource/{id}/test-connection` | 测试连接 |
| POST | `/api/nl2sql/schema/sync/{datasource_id}` | 同步数据库 Schema |
| POST | `/api/nl2sql/schema/vectorize/{datasource_id}` | Schema 向量化 |
| POST | `/api/nl2sql/schema/link/{datasource_id}` | Schema Linking |
| GET  | `/api/nl2sql/schema/template` | 下载 Excel 模板 |
| POST | `/api/nl2sql/schema/excel` | 上传 Excel 并向量化 |

表、列、样本等 CRUD：`/api/nl2sql/schema/table`、`/api/nl2sql/schema/column`、`/api/nl2sql/samples`。完整列表见 Swagger UI。

### 对接 SQLite 数据源

数据源类型支持 **mysql**、**postgresql**、**sqlite**。对接 SQLite 时：

- **type** 填 `sqlite`
- **database_name** 填**数据库文件名或相对路径**（推荐只填文件名，如 `sample.db`），系统会**统一解析到项目下的 `sqlite/` 目录**；也可填绝对路径（如 `C:/data/mydb.db`）则不受此限制
- 可通过环境变量 `SQLITE_DIR` 指定 SQLite 库文件目录（默认 `sqlite`），所有相对路径都会落在 `项目根目录/<SQLITE_DIR>/` 下
- host、port、username、password 可忽略（会使用默认值，连接时不会用到）

示例（创建 SQLite 数据源，库文件将落在 `sqlite/sample.db`）：

```bash
curl -X POST "http://localhost:8000/api/nl2sql/schema/datasource/create" \
  -H "Content-Type: application/json" \
  -d '{"name":"本地SQLite","type":"sqlite","database_name":"sample.db"}'
```

创建后调用「同步 Schema」「向量化」「Schema Linking」再使用该 `datasource_id` 进行 ED-SQL 对话。

---

## 调用示例

### ED-SQL 非流式（需先创建数据源并拿到 `datasource_id`）

```python
import requests

resp = requests.post(
    "http://localhost:8000/api/nl2sql/chat",
    json={
        "query": "查询销售额最高的前 10 个产品",
        "datasource_id": 1,
        "thread_id": "__default__",
    },
    timeout=120,
)
print(resp.json())
```

### 从 Excel 向量化 Schema

```bash
# Windows (PowerShell)
curl -X POST "http://localhost:8000/api/nl2sql/schema/excel" `
  -H "accept: application/json" `
  -H "Content-Type: multipart/form-data" `
  -F "file=@data/数据表结构.xlsx"
```

```bash
# Linux / macOS
curl -X POST "http://localhost:8000/api/nl2sql/schema/excel" \
  -H "accept: application/json" \
  -H "Content-Type: multipart/form-data" \
  -F "file=@data/数据表结构.xlsx"
```

---

## 参与贡献

1. Fork 本仓库  
2. 新建分支：`feat/xxx` 或 `fix/xxx`  
3. 提交代码并发起 Pull Request  

---

## 许可证

尚未在仓库中声明许可证（待补充）。
