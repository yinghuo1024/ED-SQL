# ED-SQL Docker 部署指南

本文档介绍如何使用 Docker 将 **ED-SQL（Execution-Driven NL2SQL）** 项目部署到服务器。

MySQL、Milvus、Neo4j 等依赖服务需在宿主机单独部署，容器通过 `host.docker.internal` 访问宿主机上的服务。

## 前置要求

- Docker 和 Docker Compose
- 服务器：Linux（推荐 Ubuntu 20.04+ 或 CentOS 7+）
- 宿主机已部署：MySQL、Milvus、Neo4j（按需）

---

## 1. 准备环境

确保已安装 Docker 和 Docker Compose：

```bash
docker --version
docker-compose --version
```

参考 [Docker 官方文档](https://docs.docker.com/get-docker/) 安装。

---

## 2. 配置文件

### 2.1 复制并编辑 `.env`

```bash
cp .env.example .env
# 编辑 .env，填写 API Key 和数据库连接
```

**必填项**（与 `conf.yaml` 中的 `$XXX__api_key` 对应）：

```bash
BASIC_MODEL__api_key=your-key
REASONING_MODEL__api_key=your-key
CODE_MODEL__api_key=your-key
EMBEDDING_MODEL__api_key=your-key
RERANKING_MODEL__api_key=your-key
```

**数据库与外部服务**（宿主机上的服务需用 `host.docker.internal` 作为主机名）：

```bash
# 系统库（数据源、Schema 等元数据）
# 注意：容器访问宿主机 MySQL 时，将 127.0.0.1 改为 host.docker.internal
DATABASE_URI=mysql+pymysql://root:123456@host.docker.internal:3306/data_agent
DATABASE_NAME=data_agent

# CORS（前端地址，多个用逗号分隔）
ALLOWED_ORIGINS=http://localhost:3001,http://localhost:8000

# Milvus（Schema 向量检索）
MILVUS_URI=http://host.docker.internal:19530

# Neo4j（可选，Schema 图检索）
NEO4J_URI=bolt://host.docker.internal:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=12345678
```

> **说明**：`host.docker.internal` 会解析为宿主机地址。docker-compose 已配置 `host-gateway`，Windows / macOS / Linux 均支持。

### 2.2 配置 `conf.yaml`

项目根目录需有 `conf.yaml`，配置 LLM 的 base_url、model、api_key 等。API Key 建议用环境变量：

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

NEO4J:
  uri: bolt://localhost:7687
  user: neo4j
  password: 12345678
```

---

## 3. 构建与启动

```bash
docker-compose build
docker-compose up -d
```

### 查看状态与日志

```bash
docker-compose ps
docker-compose logs -f ed-sql
```

---

## 4. 验证部署

```bash
# 健康检查
curl http://localhost:8000/health

# API 文档
# 浏览器访问 http://your-server-ip:8000/docs
```

---

## 5. 常用管理命令

```bash
# 停止
docker-compose stop

# 重启
docker-compose restart

# 停止并删除容器
docker-compose down

# 查看日志
docker-compose logs -f ed-sql

# 进入容器
docker-compose exec ed-sql bash

# 资源使用
docker stats ed-sql
```

---

## 6. 生产环境建议

### 6.1 资源限制

已在 `docker-compose.yml` 中配置，可按需调整：

```yaml
deploy:
  resources:
    limits:
      cpus: '2'
      memory: 4G
```

### 6.2 日志轮转

已配置 JSON 日志驱动，限制单文件 10MB、保留 3 个：

```yaml
logging:
  driver: "json-file"
  options:
    max-size: "10m"
    max-file: "3"
```

### 6.3 敏感信息

建议用 Docker Secrets 或外部密钥管理，避免将 API Key 写入 `.env` 并提交到仓库。

### 6.4 前端部署

前端为 Vue + Vite，需单独构建并部署。**详细步骤见 [前端部署教程](docs/FRONTEND_DEPLOYMENT.md)**，包括：

- 本地构建：`cd frontend && npm install && npm run build`
- Nginx 静态部署 + `/api` 反向代理到后端
- 可选：Docker 部署前端
- CORS、HTTPS、常见问题排查

简要步骤：将 `frontend/dist/` 部署到 Nginx 根目录，配置 `location /api` 代理到 `http://ed-sql-host:8000`。

---

## 7. 故障排查

### 检查服务状态

```bash
docker-compose ps
docker-compose logs --tail=100 ed-sql
```

### 常见问题

1. **端口被占用**
   ```bash
   # 修改 docker-compose.yml 端口映射
   ports:
     - "8001:8000"
   ```

2. **容器启动失败**
   ```bash
   docker-compose logs ed-sql
   docker-compose build --no-cache
   docker-compose up -d
   ```

3. **数据库连接失败**
   - 检查 `.env` 中 `DATABASE_URI`、`NEO4J_URI`、`MILVUS_URI` 是否使用 `host.docker.internal`
   - 确认宿主机上的 MySQL、Milvus、Neo4j 已启动且监听 `0.0.0.0`（非仅 127.0.0.1）

4. **API Key 未生效**
   - 确认 `conf.yaml` 使用 `$BASIC_MODEL__api_key` 等占位符
   - 确认 `.env` 中已设置对应变量

5. **内存不足**
   ```bash
   docker stats ed-sql
   # 适当增加 deploy.resources.limits.memory
   ```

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

更多接口见 Swagger UI：`http://localhost:8000/docs`。

---

## 9. 更新部署

```bash
git pull
docker-compose build
docker-compose up -d
```

---

## 10. 备份与恢复

```bash
# 备份配置
tar -czf config-backup-$(date +%Y%m%d).tar.gz conf.yaml .env docker-compose.yml
```

---

## 11. 安全建议

- 不要将 `.env` 提交到代码仓库
- 定期更新镜像与依赖
- 配置防火墙，限制 8000 端口访问
- 使用 HTTPS（通过 Nginx 等反向代理）
- 视情况增加 API 限流
