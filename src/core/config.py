"""应用配置管理 - 统一管理所有环境变量"""
from pathlib import Path as PathLib
from dataclasses import dataclass, field
from typing import Optional

from src.core.loader import get_bool_env, get_int_env, get_str_env


@dataclass(frozen=True)
class DatabasePoolConfig:
    """数据库连接池配置"""
    pool_size: int = field(default_factory=lambda: get_int_env("DB_POOL_SIZE", 10))
    max_overflow: int = field(default_factory=lambda: get_int_env("DB_MAX_OVERFLOW", 20))
    pool_recycle: int = field(default_factory=lambda: get_int_env("DB_POOL_RECYCLE", 3600))
    pool_timeout: int = field(default_factory=lambda: get_int_env("DB_POOL_TIMEOUT", 30))
    pool_pre_ping: bool = field(default_factory=lambda: get_bool_env("DB_POOL_PRE_PING", True))
    echo: bool = field(default_factory=lambda: get_bool_env("DB_ECHO_SQL", False))

@dataclass(frozen=True)
class DatabaseConfig:
    """数据库配置"""
    uri: str = field(default_factory=lambda: get_str_env("DATABASE_URI", ""))
    database_name: str = field(default_factory=lambda: get_str_env("DATABASE_NAME", ""))


@dataclass(frozen=True)
class SQLiteConfig():
    """SQLite 数据源配置：所有 SQLite 库文件统一放在此目录下"""
    dir_name: str = field(default_factory=lambda: get_str_env("SQLITE_DIR", "sqlite"))
    path: str = field(default_factory=lambda: get_str_env("SQLITE_PATH", ""))

@dataclass(frozen=True)
class MilvusConfig:
    """Milvus向量数据库配置"""
    uri: str = field(default_factory=lambda: get_str_env("MILVUS_URI", "http://localhost:19530"))
    user: str = field(default_factory=lambda: get_str_env("MILVUS_USER", ""))
    password: str = field(default_factory=lambda: get_str_env("MILVUS_PASSWORD", ""))
    database_name: str = field(default_factory=lambda: get_str_env("MILVUS_DATABASE_NAME", "DataAgent"))
    collection: str = field(default_factory=lambda: get_str_env("MILVUS_COLLECTION", "documents"))
    vector_field: str = field(default_factory=lambda: get_str_env("MILVUS_VECTOR_FIELD", "embedding"))
    id_field: str = field(default_factory=lambda: get_str_env("MILVUS_ID_FIELD", "id"))
    content_field: str = field(default_factory=lambda: get_str_env("MILVUS_CONTENT_FIELD", "content"))
    title_field: str = field(default_factory=lambda: get_str_env("MILVUS_TITLE_FIELD", "title"))
    url_field: str = field(default_factory=lambda: get_str_env("MILVUS_URL_FIELD", "url"))
    embedding_dim: int = field(default_factory=lambda: get_int_env("MILVUS_EMBEDDING_DIM", 0))
    top_k: int = field(default_factory=lambda: get_int_env("MILVUS_TOP_K", 10))
    auto_load_examples: bool = field(default_factory=lambda: get_bool_env("MILVUS_AUTO_LOAD_EXAMPLES", True))
    examples_dir: str = field(default_factory=lambda: get_str_env("MILVUS_EXAMPLES_DIR", "examples"))
    chunk_size: int = field(default_factory=lambda: get_int_env("MILVUS_CHUNK_SIZE", 4000))


@dataclass(frozen=True)
class Neo4jConfig:
    """Neo4j图数据库配置"""
    uri: str = field(default_factory=lambda: get_str_env("NEO4J_URI", "bolt://localhost:7687"))
    user: str = field(default_factory=lambda: get_str_env("NEO4J_USER", "neo4j"))
    password: str = field(default_factory=lambda: get_str_env("NEO4J_PASSWORD", "12345678"))


@dataclass(frozen=True)
class AgentConfig:
    """Agent相关配置"""
    recursion_limit: int = field(default_factory=lambda: get_int_env("AGENT_RECURSION_LIMIT", 25))


@dataclass(frozen=True)
class LangGraphConfig:
    """LangGraph相关配置"""
    checkpoint_saver: bool = field(default_factory=lambda: get_bool_env("LANGGRAPH_CHECKPOINT_SAVER", False))
    checkpoint_db_url: str = field(default_factory=lambda: get_str_env("LANGGRAPH_CHECKPOINT_DB_URL", "mongodb://localhost:27017"))


@dataclass(frozen=True)
class SearchConfig:
    """搜索相关配置"""
    search_api: str = field(default_factory=lambda: get_str_env("SEARCH_API", "tavily"))
    brave_search_api_key: str = field(default_factory=lambda: get_str_env("BRAVE_SEARCH_API_KEY", ""))
    rag_provider: str = field(default_factory=lambda: get_str_env("RAG_PROVIDER", ""))


@dataclass(frozen=True)
class ServerConfig:
    """服务器相关配置"""
    allowed_origins: str = field(default_factory=lambda: get_str_env("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:3001"))


@dataclass(frozen=True)
class AuthConfig:
    """认证相关配置（JWT）"""
    secret: str = field(default_factory=lambda: get_str_env("AUTH_SECRET", ""))
    expire_seconds: int = field(default_factory=lambda: get_int_env("AUTH_EXPIRE_SECONDS", 7 * 24 * 3600))

@dataclass(frozen=True)
class EmbeddingConfig:
    """Embedding相关配置"""
    api_key: str = field(default_factory=lambda: get_str_env("EMBEDDING_API_KEY", ""))
    base_url: str = field(default_factory=lambda: get_str_env("EMBEDDING_BASE_URL", ""))
    model_name: str = field(default_factory=lambda: get_str_env("EMBEDDING_MODEL_NAME", ""))
    dimension: int = field(default_factory=lambda: get_int_env("EMBEDDING_DIMENSION", 1024))

@dataclass(frozen=True)
class RerankConfig:
    """Rerank相关配置"""
    api_key: str = field(default_factory=lambda: get_str_env("RERANK_API_KEY", ""))
    base_url: str = field(default_factory=lambda: get_str_env("RERANK_BASE_URL", ""))
    model_name: str = field(default_factory=lambda: get_str_env("RERANK_MODEL_NAME", ""))

@dataclass(frozen=True)
class AppConfig:
    """应用主配置类 - 统一管理所有配置"""
    project_root: PathLib = field(default_factory=lambda: PathLib(__file__).parent.parent.parent)
    database_pool: DatabasePoolConfig = field(default_factory=DatabasePoolConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    milvus: MilvusConfig = field(default_factory=MilvusConfig)
    neo4j: Neo4jConfig = field(default_factory=Neo4jConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    langgraph: LangGraphConfig = field(default_factory=LangGraphConfig)
    search: SearchConfig = field(default_factory=SearchConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    auth: AuthConfig = field(default_factory=AuthConfig)
    embedding: EmbeddingConfig = field(default_factory=EmbeddingConfig)
    rerank: RerankConfig = field(default_factory=RerankConfig)
    sqlite: SQLiteConfig = field(default_factory=SQLiteConfig)


# 全局配置实例（单例模式）
_config_instance: Optional[AppConfig] = None


def get_config() -> AppConfig:
    """获取全局配置实例"""
    global _config_instance
    if _config_instance is None:
        _config_instance = AppConfig()
    return _config_instance