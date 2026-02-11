"""
数据源服务 - 增删改查
"""
import logging
import time
from pathlib import Path
from typing import Optional, List, Union
from urllib.parse import quote_plus
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlmodel import select

from src.core.config import get_config
from src.core.system_database import get_system_db
from src.models.do import DataSource
from src.models.dto.request import DataSourceCreate, DataSourceUpdate
from src.service.user_service import UserService

logger = logging.getLogger(__name__)


class DataSourceService:
    """数据源服务类"""

    @staticmethod
    def create(datasource: DataSourceCreate, username: Optional[str] = None) -> DataSource:
        """创建数据源。username 由路由从 request.state.user 传入，用于 SQLite 路径按用户分目录。"""
        # 校验数据库名唯一性
        existing_datasource = DataSourceService.get_by_database_name(datasource.database_name)
        if existing_datasource:
            raise ValueError(f"数据库 '{datasource.database_name}' 已存在")
        
        connection_url = DataSourceService.build_connection_url(datasource, username)
        datasource.connection_url = connection_url
        with get_system_db().get_session() as session:
            db_datasource = DataSource(**datasource.model_dump())
            session.add(db_datasource)
            session.commit()
            session.refresh(db_datasource)
            return db_datasource

    @staticmethod
    def get_by_id(datasource_id: int, user_id: Optional[int] = None) -> Optional[DataSource]:
        """根据ID获取数据源。若传入 user_id 则校验归属，非所属用户返回 None。"""
        with get_system_db().get_session() as session:
            ds = session.get(DataSource, datasource_id)
            if ds is None:
                return None
            if user_id is not None and ds.user_id is not None and ds.user_id != user_id:
                return None
            return ds

    @staticmethod
    def get_all(limit: int = 100, offset: int = 0, status: Optional[str] = None, user_id: Optional[int] = None) -> List[DataSource]:
        """获取数据源列表（可选按 user_id 筛选，实现多租户隔离）"""
        with get_system_db().get_session() as session:
            statement = select(DataSource)
            if status:
                statement = statement.where(DataSource.status == status)
            if user_id is not None:
                statement = statement.where(DataSource.user_id == user_id)
            statement = statement.order_by(DataSource.create_time.desc()).limit(limit).offset(offset)
            return list(session.exec(statement).all())

    @staticmethod
    def count(status: Optional[str] = None, user_id: Optional[int] = None) -> int:
        """获取数据源总数（可选按 user_id 筛选）"""
        from sqlmodel import func
        with get_system_db().get_session() as session:
            statement = select(func.count(DataSource.id))
            if status:
                statement = statement.where(DataSource.status == status)
            if user_id is not None:
                statement = statement.where(DataSource.user_id == user_id)
            result = session.exec(statement).one()
            return result if result else 0

    @staticmethod
    def get_by_name(name: str) -> Optional[DataSource]:
        """根据名称获取数据源"""
        with get_system_db().get_session() as session:
            statement = select(DataSource).where(DataSource.name == name)
            return session.exec(statement).first()

    @staticmethod
    def get_by_database_name(database_name: str) -> Optional[DataSource]:
        """根据名称获取数据源"""
        with get_system_db().get_session() as session:
            statement = select(DataSource).where(DataSource.database_name == database_name)
            return session.exec(statement).first()

    @staticmethod
    def update(datasource_id: int, datasource_update: DataSourceUpdate, user_id: Optional[int] = None) -> Optional[DataSource]:
        """更新数据源。若传入 user_id 则校验归属，非所属用户返回 None。"""
        with get_system_db().get_session() as session:
            db_datasource = session.get(DataSource, datasource_id)
            if not db_datasource:
                return None
            if user_id is not None and db_datasource.user_id is not None and db_datasource.user_id != user_id:
                return None
            update_data = datasource_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_datasource, field, value)
            session.add(db_datasource)
            session.commit()
            session.refresh(db_datasource)
            return db_datasource
    
    @staticmethod
    def update_description_by_database_name(database_name: str, description: str) -> DataSource:
        """创建或更新数据源信息（基于 name 的唯一性）"""
        # 根据 name 查找是否已存在

        datasource = DataSourceService.get_by_database_name(database_name)
        if not datasource:
            datasource = DataSourceService.create(
                DataSourceCreate(
                    name = database_name, 
                    database_name=database_name, 
                    description=description
                )
            )
            return datasource
        
        datasource.description = description
        return DataSourceService.update(datasource.id, DataSourceUpdate(description=description))

    @staticmethod
    def delete(datasource_id: int, user_id: Optional[int] = None) -> bool:
        """
        删除数据源并联动删除其下所有内容。若传入 user_id 则校验归属，非所属用户返回 False。
        联动删除：该数据源下的列信息 → 表信息 → 解绑绑定该数据源的会话 → 清除检索缓存 → 删除 Milvus 向量集合 → 删除数据源记录。
        """
        with get_system_db().get_session() as session:
            db_datasource = session.get(DataSource, datasource_id)
            if not db_datasource:
                return False
            if user_id is not None and db_datasource.user_id is not None and db_datasource.user_id != user_id:
                return False
            datasource_name = db_datasource.name

        # 联动删除：在各自事务中执行，避免长事务与跨服务会话混用
        from src.service.table_service import TableService
        from src.service.column_service import ColumnService
        from src.service.chat_session_service import ChatSessionService
        from src.service.schema_retrieval_service import SchemaRetrievalService
        from src.service.schema_vectorization_service import SchemaVectorizationService

        tables = TableService.get_all(limit=100000, data_source_id=datasource_id)
        for t in tables:
            ColumnService.delete_by_table_id(t.id)
        TableService.delete_by_datasource_id(datasource_id)
        ChatSessionService.unbind_datasource(datasource_id)
        SchemaRetrievalService.clear_cache(datasource_id)
        try:
            vec_service = SchemaVectorizationService(collection_name=datasource_name)
            vec_service.delete_collection()
        except Exception as e:
            logger.warning("删除数据源时清理 Milvus 向量集合失败（可忽略）: %s", e)

        with get_system_db().get_session() as session:
            db_datasource = session.get(DataSource, datasource_id)
            if not db_datasource:
                return False
            session.delete(db_datasource)
            session.commit()
            return True

    @staticmethod
    def update_test_status(datasource_id: int, test_status: str) -> Optional[DataSource]:
        """更新数据源测试状态"""
        return DataSourceService.update(datasource_id, DataSourceUpdate(test_status=test_status))

    @staticmethod
    def test_connection(datasource: DataSource, username: Optional[str] = None) -> dict:
        """
        测试数据源连接。username 由路由从 request.state.user 传入，用于 SQLite 路径按用户分目录。

        Args:
            datasource: 数据源对象
            username: 当前用户名（可选）
        Returns:
            dict: 包含 success (bool) 和 message (str) 的字典
        """
        db_pool = None
        try:
            # 延迟导入，避免与 src.core.database.__init__（会加载 sql_execute）形成循环导入
            from src.core.database.connection_pool import DBConnectionPool

            # 构建连接URI（SQLite 需传入 username 以按用户分目录，由路由从 request.state.user 传入）
            connection_url = datasource.connection_url
            if not connection_url:
                connection_url = DataSourceService.build_connection_url(datasource, username)
            
            # 使用数据源ID和时间戳作为唯一的database_name，避免单例冲突
            # 对于测试连接，每次使用唯一的名称确保创建新的连接池实例
            test_database_name = f"test_datasource_{datasource.id}_{int(time.time() * 1000000)}"
            
            # 创建连接池实例并传入连接URI
            try:
                db_pool = DBConnectionPool(name=test_database_name, uri=connection_url)
            except Exception as e:
                logger.error(f"创建连接池失败: {str(e)}", exc_info=True)
                DataSourceService.update_test_status(datasource.id, "failed")
                return {"success": False, "message": f"创建连接池失败: {str(e)}"}
            
            # 检查连接池是否成功初始化
            if db_pool.engine is None:
                DataSourceService.update_test_status(datasource.id, "failed")
                return {"success": False, "message": "连接池初始化失败，请检查连接参数"}
            
            # 使用连接池的会话进行连接测试
            try:
                with db_pool.get_session() as session:
                    # 执行简单查询验证连接（只读查询，不需要显式提交）
                    result = session.execute(text("SELECT 1"))
                    result.fetchone()  # 确保查询执行
            except SQLAlchemyError as e:
                logger.error(f"数据库连接测试失败: {str(e)}", exc_info=True)
                DataSourceService.update_test_status(datasource.id, "failed")
                return {"success": False, "message": f"数据库连接测试失败: {str(e)}"}
            except RuntimeError as e:
                logger.error(f"会话获取失败: {str(e)}", exc_info=True)
                DataSourceService.update_test_status(datasource.id, "failed")
                return {"success": False, "message": f"会话获取失败: {str(e)}"}
            finally:
                # 清理连接池资源
                try:
                    if db_pool and db_pool.engine:
                        db_pool.engine.dispose()
                except Exception:
                    # 忽略清理时的错误
                    pass
            
            # 连接成功，更新状态
            DataSourceService.update_test_status(datasource.id, "success")
            return {"success": True, "message": "连接测试成功"}
            
        except Exception as e:
            # 其他未预期的错误
            logger.error(f"测试连接时发生未预期的错误: {str(e)}", exc_info=True)
            DataSourceService.update_test_status(datasource.id, "failed")
            return {"success": False, "message": f"测试连接失败: {str(e)}"}

    
    @staticmethod
    def _resolve_sqlite_path(database_name: str, username: Optional[str] = None) -> str:
        """
        根据配置的 path 将 SQLite 的 database_name（数据库名）解析为数据库文件的绝对路径。
        - database_name 仅表示数据库名（如 california_schools、sample），不包含路径。
        - 根目录取自 config.sqlite.path；若 path 为空则使用 project_root / sqlite.dir_name。
        - 路径中加入用户名字子目录（由调用方从 request.state.user 等传入）：base_dir/用户名/name.sqlite（如 bird 则为 base_dir/bird/name.sqlite）。
        - 文件名：database_name 不含 .sqlite 时自动追加 .sqlite。
        """
        name = (database_name or "").strip()
        if not name:
            raise ValueError("SQLite 数据源的 database_name 不能为空")
        # 统一文件名：不含 .sqlite 则追加
        if not name.lower().endswith(".sqlite"):
            name = f"{name}.sqlite"
        config = get_config()
        base_dir = Path(config.sqlite.path) if config.sqlite.path else (config.project_root / config.sqlite.dir_name)
        base_dir = base_dir.resolve()
        user_part = (username or "").strip()
        if user_part:
            base_dir = base_dir / user_part
        base_dir.mkdir(parents=True, exist_ok=True)
        return str((base_dir / name).resolve())

    @staticmethod
    def build_connection_url(datasource: Union[DataSource, DataSourceCreate], username: Optional[str] = None) -> str:
        """
        构建数据库连接URL
        
        支持 MySQL、PostgreSQL 和 SQLite，自动处理特殊字符的URL编码。
        
        Args:
            datasource: 数据源对象（DataSource 或 DataSourceCreate）
            
        Returns:
            str: 格式化的数据库连接URL
            
        Examples:
            MySQL: mysql+pymysql://user:pass@host:3306/database
            PostgreSQL: postgresql+psycopg://user:pass@host:5432/database
            SQLite: sqlite:///./data.db 或 sqlite:////absolute/path/to.db
        """
        db_type = (datasource.type or "").strip().lower()

        # SQLite：database_name 为数据库名（如 california_schools），URI 根据 config.sqlite.path 构建
        if db_type == "sqlite":
            if not (datasource.database_name or "").strip():
                raise ValueError("SQLite 数据源必须填写 database_name（数据库名，如 california_schools 或 sample）")
            # 若未传入 username 但有 user_id，从用户表解析用户名，确保路径按用户分目录
            resolved_username = (username or "").strip()
            if not resolved_username and getattr(datasource, "user_id", None):
                user = UserService.get_by_id(datasource.user_id)
                if user and user.username:
                    resolved_username = (user.username or "").strip()
            path = DataSourceService._resolve_sqlite_path(datasource.database_name.strip(), resolved_username or None)
            if path.startswith("/"):
                return f"sqlite://{path}"
            return f"sqlite:///{path}"

        # URL编码用户名和密码，处理特殊字符（如 @, :, /, # 等）
        encoded_username = quote_plus(datasource.username) if datasource.username else ""
        encoded_password = quote_plus(datasource.password) if datasource.password else ""

        # MySQL 和 PostgreSQL 使用不同的驱动前缀
        if db_type == "mysql":
            scheme = "mysql+pymysql"  # 使用 pymysql 驱动
        elif db_type in ("postgresql", "postgres"):
            scheme = "postgresql+psycopg"  # 使用 psycopg 驱动
        else:
            scheme = db_type if db_type else ""

        # 构建连接URL: scheme://username:password@host:port/database
        connection_url = (
            f"{scheme}://{encoded_username}:{encoded_password}"
            f"@{datasource.host}:{datasource.port}/{datasource.database_name}"
        )
        return connection_url

