# ED-SQL

[中文 README](README.md)

An LLM-powered data analysis system that provides **NL2SQL (natural language to SQL)**, **schema management/vectorization**, **RAG retrieval**, and **multi-agent collaboration**, exposed via a **FastAPI** backend and an optional **Vue + Vite** frontend.

## Key Features

- **Data Agent (main task)**: Streaming chat endpoint (SSE), supports normal mode and report mode (`enforce_report`).
- **NL2SQL (sub task)**: Turn natural language questions into SQL for a specified datasource.
- **Schema management**: Datasource CRUD, schema sync, vectorization, schema linking.
- **Excel schema ingestion**: Vectorize schema directly from an Excel file (see `data/数据表结构模板.xlsx`).
- **RAG (Milvus)**: Retrieval backed by Milvus (supports Milvus Lite / remote Milvus).
- **Web UI (optional)**: `frontend/` provides a UI (default port `3001`) and proxies `/api` to the backend.

## Repository Layout

```
data-agent/
├── src/
│   ├── agents/               # Agent implementations (DataAgent / Nl2SqlAgent)
│   ├── core/                 # config, LLM, vector store, system DB, etc.
│   ├── data_agent/           # DataAgent graph & config
│   ├── memory/               # context/memory management
│   ├── models/               # models (DO/DTO)
│   ├── nl2sql/               # NL2SQL core (graph, schema_linking, ...)
│   ├── prompts/              # prompt templates
│   ├── rag/                  # RAG implementations
│   ├── server/               # FastAPI routes & request models
│   ├── service/              # service layer (datasource/schema/...)
│   └── utils/
├── frontend/                 # Vue + Vite UI
├── conf.yml                  # sample config in repo (note: code loads conf.yaml by default)
├── server.py                 # backend entry
├── pyproject.toml
└── uv.lock
```

## Requirements

- **Python**: >= 3.12
- **Dependency manager**: `uv` recommended
- **Frontend (optional)**: Node.js >= 18
- **External services (optional)**: Milvus / Neo4j / MySQL or PostgreSQL

## Quickstart (Backend)

### 1) Install dependencies

```bash
uv sync
```

### 2) Configuration (important)

#### LLM config file: `conf.yaml`

The code loads **LLM and rerank settings from `conf.yaml`** (see `src/core/llms/llm.py`, `src/core/rerank.py`). This repository ships `conf.yml`, so you need to **copy/rename** it:

```bash
copy conf.yml conf.yaml
```

Minimal example (for reference):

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

RERANK_MODEL:
  base_url: https://dashscope.aliyuncs.com/api/v1/services/rerank/text-rerank/text-rerank
  model: qwen3-rerank
  api_key: $RERANK_MODEL__api_key
```

#### Environment variables: `.env`

Create a `.env` file in the project root (auto-loaded). Common entries:

```bash
# LLM keys (used by conf.yaml via $VARNAME)
BASIC_MODEL__api_key=your_key
REASONING_MODEL__api_key=your_key
CODE_MODEL__api_key=your_key
RERANK_MODEL__api_key=your_key

# System DB (stores datasources & schema metadata). Use sqlite first to validate setup.
DATABASE_URI=sqlite:///./data_agent.db

# CORS (align with frontend dev server port 3001)
ALLOWED_ORIGINS=http://localhost:3001

# Milvus (optional; can be a remote URI or a local *.db path for Milvus Lite)
# MILVUS_URI=http://localhost:19530
# MILVUS_COLLECTION=documents

# Neo4j (optional)
# NEO4J_URI=bolt://localhost:7687
# NEO4J_USER=neo4j
# NEO4J_PASSWORD=12345678
```

### 3) Run the backend

On Windows (PowerShell):

```bash
uv run .\server.py --host 0.0.0.0 --port 8000 --log-level info
```

API docs:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Quickstart (Frontend, optional)

```bash
cd frontend
npm install
npm run dev
```

The frontend runs on `http://localhost:3001` and proxies `/api` to `http://localhost:8000` (see `frontend/vite.config.ts`).

## Main APIs

### Data Agent

- `POST /api/data_agent/chat/stream`: streaming chat (SSE)

### NL2SQL

- `POST /api/nl2sql/chat`: non-streaming
- `POST /api/nl2sql/chat/stream`: streaming (SSE)

### Schema / Datasource

- `POST /api/nl2sql/schema/datasource/create`: create datasource
- `POST /api/nl2sql/schema/sync/{datasource_id}`: sync schema into system DB (and initialize)
- `POST /api/nl2sql/schema/vectorize/{datasource_id}`: vectorize schema (dense + sparse)
- `POST /api/nl2sql/schema/link/{datasource_id}`: schema linking
- `GET /api/nl2sql/schema/template`: download Excel template
- `POST /api/nl2sql/schema/excel`: upload Excel and vectorize schema directly

## Examples

### NL2SQL (non-streaming)

```python
import requests

resp = requests.post(
    "http://localhost:8000/api/nl2sql/chat",
    json={
        "query": "Top 10 products by revenue",
        "database_name": "your_database_name",
        "thread_id": "__default__",
    },
    timeout=120,
)
print(resp.json())
```

### Vectorize schema from Excel

```bash
curl -X POST "http://localhost:8000/api/nl2sql/schema/excel" ^
  -H "accept: application/json" ^
  -H "Content-Type: multipart/form-data" ^
  -F "file=@data/数据表结构.xlsx"
```

## Contributing

- Fork the repository
- Create a branch (`feat/xxx` or `fix/xxx`)
- Commit and open a Pull Request

## License

No license has been declared in this repository yet (TBD).
