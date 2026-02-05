# 使用Python 3.12官方镜像
FROM python:3.12-slim

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_HTTP_TIMEOUT=300 \
    UV_HTTP_RETRIES=5 \
    UV_INDEX_URL=https://mirrors.aliyun.com/pypi/simple/

# 安装系统依赖（如果需要）
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 安装uv（用于依赖管理，使用阿里云镜像）
RUN pip install -i https://mirrors.aliyun.com/pypi/simple/ uv

# 复制依赖文件和 README（构建包时需要）
COPY pyproject.toml ./
COPY README.md ./
COPY uv.lock* ./

# 使用uv安装依赖（uv pip install会自动使用uv.lock如果存在，默认不安装可选依赖）
RUN uv pip install --system .

# 复制项目文件
COPY . .

# 暴露端口（与 README / 前端代理一致）
EXPOSE 8000

# 健康检查（使用 /health 端点）
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

# 启动命令（不启用 reload，适合生产）
CMD ["python", "server.py", "--host", "0.0.0.0", "--port", "8000", "--log-level", "info"]

