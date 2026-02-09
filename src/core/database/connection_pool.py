"""
基于sqlalchemy ORM框架数据库连接池
支持多数据库配置和切换
"""

import logging
import threading
import traceback
from typing import Generator, Tuple
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool
from sqlalchemy.orm import sessionmaker, Session, declarative_base

from src.core.cache import LRUCache
from src.core.config import get_config
from src.utils.hash_utils import hash_uri

logger = logging.getLogger(__name__)
Base = declarative_base()

# 线程锁，确保连接池创建的线程安全
_pool_creation_lock = threading.Lock()

def _dispose_connection_pool(key: Tuple[str, str], pool: 'DBConnectionPool'):
    """
    连接池清理回调函数
    
    Args:
        key: 缓存键
        pool: 连接池实例
    """
    try:
        if pool.engine is not None:
            pool.engine.dispose()
            logger.debug(f"Disposed connection pool for key: {key[0]}")
    except Exception as e:
        logger.warning(f"Error disposing connection pool {key[0]}: {e}")


class DBConnectionPool:
    """
    数据库连接池 (单例模式，使用LRU缓存)
    """

    _cache: LRUCache[Tuple[str, str], 'DBConnectionPool'] = LRUCache(
        max_size=100,
        dispose_callback=lambda key, pool: _dispose_connection_pool(key, pool)
    )

    def __new__(cls, name: str = "", uri: str = ""):
        # 使用 URI 哈希值作为缓存键的一部分，避免暴露敏感信息
        uri_hash = hash_uri(uri) if uri else ""
        key = (name, uri_hash)
        
        # 双重检查锁定模式，确保线程安全
        instance = cls._cache.get(key)
        if instance is not None:
            return instance
        
        # 使用锁确保多线程环境下只创建一个实例
        with _pool_creation_lock:
            # 再次检查，可能在等待锁的过程中其他线程已经创建了
            instance = cls._cache.get(key)
            if instance is not None:
                return instance
            
            # 创建新实例并放入缓存
            instance = super(DBConnectionPool, cls).__new__(cls)
            cls._cache.put(key, instance)
            return instance

    def __init__(self, name: str = "", uri: str = ""):
        # 如果已经初始化过，直接返回
        if hasattr(self, '_initialized') and self._initialized:
            return
            
        try:
            # 如果 URI 为空，记录警告并跳过初始化
            if not uri:
                logger.warning(
                    f"Database URI not configured for '{name}'. "
                    "Skipping initialization."
                )
                self.engine = None
                self.SessionLocal = None
                self.Base = Base
                self._initialized = True
                self.database_name = name
                return

            # 从环境变量获取配置，支持不同环境的灵活配置
            pool_config = get_config().database_pool
            is_sqlite = uri.strip().lower().startswith("sqlite")

            if is_sqlite:
                # SQLite：使用 NullPool 避免多连接锁库，并允许多线程访问同一连接
                self.engine = create_engine(
                    uri,
                    poolclass=NullPool,
                    connect_args={"check_same_thread": False},
                    echo=pool_config.echo,
                )
            else:
                self.engine = create_engine(
                    uri,
                    pool_size=pool_config.pool_size,
                    max_overflow=pool_config.max_overflow,
                    pool_recycle=pool_config.pool_recycle,
                    pool_timeout=pool_config.pool_timeout,
                    pool_pre_ping=pool_config.pool_pre_ping,
                    echo=pool_config.echo,
                )
            self.SessionLocal = sessionmaker(bind=self.engine)
            self.Base = Base
            self._initialized = True
            self.database_name = name

            logger.info(f"Database connection pool initialized for database: {name}")
        except Exception as e:
            traceback.print_exception(e)
            logger.error(f"Error initializing database connection pool: {e}")
            # 设置默认值以避免后续访问错误
            self.engine = None
            self.SessionLocal = None
            self.Base = Base
            self._initialized = True
            self.database_name = name

    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """
        获取数据库会话的上下文管理器
        用法:
        with db_pool.get_session() as session:
            # 使用session进行数据库操作
        """
        if self.SessionLocal is None:
            raise RuntimeError(
                f"Database connection pool not initialized for '{self.database_name}'. "
                f"Please set environment variable 'SQLALCHEMY_DATABASE_URI_{self.database_name}' "
                "or 'SQLALCHEMY_DATABASE_URI' to enable database connection."
            )
        session: Session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception as e:
            traceback.print_exception(e)
            session.rollback()
            raise
        finally:
            session.close()

    def get_engine(self):
        """
        获取数据库引擎
        :return: Engine
        """
        if self.engine is None:
            raise RuntimeError(
                f"Database connection pool not initialized for '{self.database_name}'. "
                f"Please set environment variable 'SQLALCHEMY_DATABASE_URI_{self.database_name}' "
                "or 'SQLALCHEMY_DATABASE_URI' to enable database connection."
            )
        return self.engine


# 提供全局访问点
def get_db_pool(database_name: str = "", database_uri: str = "") -> DBConnectionPool:
    """
    获取数据库连接池实例

    Args:
        database_name: 数据库名称

    Returns:
        DBConnectionPool: 数据库连接池实例
    """
    return DBConnectionPool(database_name, database_uri)

