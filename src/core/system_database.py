"""
    系统级数据库连接
    用于存储用户信息、数据源及其所属的模式信息等
"""

import logging
import os
from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlmodel import SQLModel, Session

from .config import get_config

logger = logging.getLogger(__name__)

# SQLModel 基类，用于定义系统数据库模型
SystemBase = SQLModel

class SystemDatabaseService:
    _instance: Optional['SystemDatabaseService'] = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if hasattr(self, '_initialized') and self._initialized:
            return

        self.engine = None
        self.SessionLocal = None
        self._initialized = False
        self.config = get_config().database

        database_uri = self.config.uri
        if not database_uri:
            logger.warning("系统数据库连接URI未配置，请设置环境变量 'DATA_AGENT_DATABASE_URI'")
            self._initialized = True
            return

        try:
            self.engine = create_engine(
                database_uri,
                pool_size=10,
                max_overflow=20,
                pool_recycle=3600,
                pool_timeout=30,
                pool_pre_ping=True,
                echo=False,
            )
            # SQLModel 使用 SQLAlchemy 的 sessionmaker，但类型为 Session
            self.SessionLocal = sessionmaker(
                bind=self.engine,
                class_=Session,
                expire_on_commit=False
            )
            self._initialized = True
            logger.info("系统数据库连接池初始化成功")
        except Exception as e:
            logger.error(f"初始化系统数据库连接池失败: {e}")
            self.engine = None
            self.SessionLocal = None
            self._initialized = True

    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        if self.SessionLocal is None:
            raise RuntimeError("系统数据库连接池未初始化，请设置环境变量 'DATA_AGENT_DATABASE_URI'")
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_engine(self):
        if self.engine is None:
            raise RuntimeError("系统数据库连接池未初始化，请设置环境变量 'DATA_AGENT_DATABASE_URI'")
        return self.engine


_system_db_service: Optional[SystemDatabaseService] = None


def get_system_db() -> SystemDatabaseService:
    global _system_db_service
    if _system_db_service is None:
        _system_db_service = SystemDatabaseService()
    return _system_db_service
