# ED-SQL Docker 部署指南

本文档介绍如何使用 Docker 将 **ED-SQL（Execution-Driven NL2SQL）** 部署到服务器，包括**仅后端**与**前后端一起**两种方式。

**依赖说明**：MySQL、Milvus、Neo4j 等需在宿主机单独部署，容器通过 `host.docker.internal` 访问宿主机服务。

---

## 部署架构

```
                     ┌─────────────────────────────────────────┐
                     │              宿主机                       │
 浏览器 ────────────►│  前端容器 (ed-sql-frontend) :3001        │
                     │    └─ /api 代理到 ed-sql                 │
                     │  后端容器 (ed-sql) :8000                  │
                     │    └─ host.docker.internal               │
                     │         ├─ MySQL (系统库 + 业务库)        │
                     │         ├─ Milvus (向量检索)              │
                     │         └─ Neo4j (可选，图检索)           │
                     └─────────────────────────────────────────┘
```

| 服务 | 容器名 | 端口映射 | 说明 |
|------|--------|----------|------|
| 后端 | ed-sql | 8000:8000 | FastAPI，提供 `/api`、`/health`、`/docs` |
| 前端 | ed-sql-frontend | 3001:80 | Vue + Nginx，页面请求 `/api` 时转发到后端 |

- **仅部署后端**：只启动 `ed-sql`，通过 `http://服务器:8000/docs` 使用 API。
- **前后端一起**：启动 `ed-sql` + `ed-sql-frontend`，通过 `http://服务器:3001` 使用 Web 界面。

---

## 前置要求

- **Docker** 与 **Docker Compose**（V2 推荐：`docker compose`；V1 使用 `docker-compose`）
- **服务器**：Linux（推荐 Ubuntu 20.04+、CentOS 7+）
- **宿主机已部署**：MySQL（系统库 + 业务库）、Milvus（按需）、Neo4j（按需）

---

## 1. 准备环境

确认 Docker 已安装：

```bash
docker --version
docker compose version
# 或旧版： docker-compose --version
```

安装参考：[Docker 官方文档](https://docs.docker.com/get-docker/)。

---

## 2. 配置文件

部署前需在项目根目录准备 `.env` 和 `conf.yaml`。

### 2.1 复制并编辑 `.env`

```bash
cp .env.example .env
# 编辑 .env，填写 API Key 和数据库连接
```

**LLM / 嵌入 / 重排 API Key**（与 `conf.yaml` 中 `$XXX__api_key` 对应）：

```bash
BASIC_MODEL__api_key=your-key
REASONING_MODEL__api_key=your-key
CODE_MODEL__api_key=your-key
EMBEDDING_MODEL__api_key=your-key
RERANKING_MODEL__api_key=your-key
```

**数据库与外部服务**（容器访问宿主机时，主机名使用 `host.docker.internal`）：

```bash
# 系统库（数据源、Schema 等元数据）
DATABASE_URI=mysql+pymysql://root:密码@host.docker.internal:3306/data_agent
DATABASE_NAME=data_agent

# CORS：前端访问来源，多个用逗号分隔（部署前端时必配）
ALLOWED_ORIGINS=http://localhost:3001,http://你的服务器IP或域名

# Milvus（Schema 向量检索）
MILVUS_URI=http://host.docker.internal:19530

# Neo4j（可选）
NEO4J_URI=bolt://host.docker.internal:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=你的密码
```

更多项（连接池、Milvus 集合与嵌入模型等）见项目根目录 **`.env.example`**。  
> `host.docker.internal` 会解析为宿主机地址；当前 `docker-compose.yml` 已配置 `host-gateway`，Linux / macOS / Windows 均支持。

### 2.2 配置 `conf.yaml`

项目根目录需有 `conf.yaml`，配置 LLM 的 base_url、model、api_key 等。API Key 建议用环境变量占位符：

```yaml
BASIC_MODEL:
  base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
  model: qwen3-max
  api_key: $BASIC_MODEL__api_key
  max_retries: 3

REASONING_MODEL:
  base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
  model: qwen3-max
  api_key: $REASONING_MODEL__api_key
  max_retries: 3

CODE_MODEL:
  base_url: https://dashscope.aliyuncs.com/compatible-mode/v1
  model: qwen3-max
  api_key: $CODE_MODEL__api_key
  max_retries: 3

# 若 Neo4j 在宿主机，uri 可写为 bolt://host.docker.internal:7687，或由 .env 覆盖
NEO4J:
  uri: bolt://localhost:7687
  user: neo4j
  password: 12345678
```

---

## 3. 构建与启动

在项目根目录（含 `docker-compose.yml` 的目录）执行。

### 3.1 前后端一起构建并启动（推荐）

```bash
docker compose build
docker compose up -d
```

会构建并启动 **ed-sql**（后端）和 **ed-sql-frontend**（前端）。

### 3.2 仅后端

若只需 API、不需要 Web 界面：

```bash
docker compose build ed-sql
docker compose up -d ed-sql
```

如需临时去掉前端，可在 `docker-compose.yml` 中注释掉 `ed-sql-frontend` 整个 service 块。

### 3.3 仅前端（后端已运行）

后端已在本机或其它地方运行时，可只构建并启动前端：

```bash
docker compose build ed-sql-frontend
docker compose up -d ed-sql-frontend
```

此时需确保前端容器能访问后端（同机默认通过服务名 `ed-sql`；若后端在宿主机，需修改 `frontend/nginx.conf` 中 `proxy_pass` 为 `http://host.docker.internal:8000` 并重建前端镜像）。

### 3.4 查看状态与日志

```bash
docker compose ps
docker compose logs -f ed-sql          # 后端
docker compose logs -f ed-sql-frontend  # 前端
```

---

## 4. 验证部署

| 项目 | 地址 | 说明 |
|------|------|------|
| 后端健康检查 | `http://服务器:8000/health` | 应返回正常状态 |
| 后端 API 文档 | `http://服务器:8000/docs` | Swagger UI |
| 前端页面 | `http://服务器:3001` | 仅当前端服务已启动时 |

```bash
curl http://localhost:8000/health
```

若部署了前端，在浏览器打开 `http://服务器IP:3001`，并确认 `.env` 中 `ALLOWED_ORIGINS` 包含该访问地址（如 `http://服务器IP:3001`），否则会出现 CORS 错误。

---

## 5. 常用管理命令

```bash
# 停止所有服务
docker compose stop

# 停止并删除容器（不删镜像）
docker compose down

# 重启
docker compose restart
# 或只重启某一服务
docker compose restart ed-sql

# 查看日志
docker compose logs -f ed-sql
docker compose logs -f ed-sql-frontend

# 进入容器
docker compose exec ed-sql bash

# 资源占用
docker stats ed-sql ed-sql-frontend
```

---

## 6. 生产环境建议

### 6.1 资源限制

当前 `docker-compose.yml` 中后端已配置资源限制，可按需调整：

```yaml
# ed-sql 服务下
deploy:
  resources:
    limits:
      cpus: '2'
      memory: 1G
    reservations:
      cpus: '0.5'
      memory: 1G
```

内存不足时可适当提高 `memory`（如 `2G`、`4G`）。

### 6.2 日志轮转

后端已配置 JSON 日志驱动，单文件 10MB、保留 3 个：

```yaml
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"
```

### 6.3 敏感信息

勿将 `.env` 提交到仓库。生产环境建议使用 Docker Secrets 或外部密钥管理存放 API Key。

### 6.4 前端单独部署（非 Docker）

若希望前端用 Nginx 直接部署在宿主机而非容器内，请参考 **[前端部署教程](docs/FRONTEND_DEPLOYMENT.md)**，包括：

- 本地构建：`cd frontend && npm install && npm run build`
- 将 `frontend/dist/` 放到 Nginx 根目录，并配置 `location /api` 反向代理到 `http://后端地址:8000`
- CORS、HTTPS、常见问题

---

## 7. 故障排查

### 7.1 检查服务状态

```bash
docker compose ps
docker compose logs --tail=100 ed-sql
docker compose logs --tail=100 ed-sql-frontend
```

### 7.2 常见问题

1. **端口被占用**  
   修改 `docker-compose.yml` 中对应服务的 `ports`，例如后端改为 `"8001:8000"`。

2. **容器启动失败**  
   ```bash
   docker compose logs ed-sql
   docker compose build --no-cache ed-sql
   docker compose up -d ed-sql
   ```

3. **数据库 / Milvus / Neo4j 连接失败**  
   - 确认 `.env` 中 `DATABASE_URI`、`MILVUS_URI`、`NEO4J_URI` 在容器内使用 `host.docker.internal`。  
   - 确认宿主机上 MySQL、Milvus、Neo4j 已启动且监听 `0.0.0.0`（非仅 127.0.0.1）。

4. **API Key 未生效**  
   - 确认 `conf.yaml` 中使用 `$BASIC_MODEL__api_key` 等占位符。  
   - 确认 `.env` 中已设置对应变量且无多余空格。

5. **前端访问报 CORS**  
   - 在 `.env` 中把前端访问的完整来源加入 `ALLOWED_ORIGINS`（如 `http://服务器IP:3001`），重启后端。

6. **前端页面 502 或 /api 不可用**  
   - 确认后端 `ed-sql` 已启动：`docker compose ps`。  
   - 若前端容器与后端不在同一 Docker 网络，需修改 `frontend/nginx.conf` 中 `proxy_pass` 为实际后端地址并重新构建前端镜像。

7. **内存不足**  
   ```bash
   docker stats ed-sql
   ```  
   适当增大 `deploy.resources.limits.memory`。

---

## 8. 主要 API

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| GET | `/docs` | Swagger UI |
| POST | `/api/nl2sql/chat` | ED-SQL 非流式对话 |
| POST | `/api/nl2sql/chat/stream` | ED-SQL 流式对话（SSE） |
| POST | `/api/nl2sql/schema/datasource/create` | 创建数据源 |
| GET | `/api/nl2sql/schema/datasource` | 数据源列表 |
| POST | `/api/nl2sql/schema/sync/{datasource_id}` | 同步 Schema |
| POST | `/api/nl2sql/schema/vectorize/{datasource_id}` | Schema 向量化 |
| POST | `/api/nl2sql/schema/excel` | Excel 导入表结构 |

更多接口见 Swagger UI：`http://服务器:8000/docs`。

---

## 9. 更新部署

```bash
git pull
docker compose build
docker compose up -d
```

仅更新某一服务时可指定服务名：

```bash
docker compose build ed-sql
docker compose up -d ed-sql
```

---

## 10. 备份与恢复

```bash
# 备份配置与编排
tar -czf config-backup-$(date +%Y%m%d).tar.gz conf.yaml .env docker-compose.yml
```

---

## 11. 安全建议

- 不要将 `.env` 提交到代码仓库。
- 定期更新镜像与依赖。
- 使用防火墙限制 8000、3001 端口访问范围。
- 生产环境建议通过 Nginx 等反向代理提供 HTTPS，并视情况增加 API 限流。
