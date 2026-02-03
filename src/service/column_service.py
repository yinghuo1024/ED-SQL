"""
列信息服务 - 增删改查
"""
from typing import Optional, List
from sqlmodel import select
from src.core.system_database import get_system_db
from src.models.do import Column
from src.models.dto.request import ColumnCreate, ColumnUpdate


class ColumnService:
    """列信息服务类"""

    @staticmethod
    def create(column: ColumnCreate) -> Column:
        """创建列信息"""
        with get_system_db().get_session() as session:
            db_column = Column(**column.model_dump())
            session.add(db_column)
            session.commit()
            session.refresh(db_column)
            return db_column

    @staticmethod
    def get_by_id(column_id: int) -> Optional[Column]:
        """根据ID获取列信息"""
        with get_system_db().get_session() as session:
            return session.get(Column, column_id)

    @staticmethod
    def get_all(limit: int = 100, offset: int = 0, table_id: Optional[int] = None) -> List[Column]:
        """获取列信息列表"""
        with get_system_db().get_session() as session:
            statement = select(Column)
            if table_id is not None:
                statement = statement.where(Column.table_id == table_id)
            statement = statement.order_by(Column.position.asc()).limit(limit).offset(offset)
            return list(session.exec(statement).all())

    @staticmethod
    def count(table_id: Optional[int] = None) -> int:
        """获取列信息总数"""
        from sqlmodel import func
        with get_system_db().get_session() as session:
            statement = select(func.count(Column.id))
            if table_id is not None:
                statement = statement.where(Column.table_id == table_id)
            result = session.exec(statement).one()
            return result if result else 0

    @staticmethod
    def get_by_table_id(table_id: int) -> List[Column]:
        """根据表ID获取所有列信息"""
        with get_system_db().get_session() as session:
            statement = (
                select(Column)
                .where(Column.table_id == table_id)
                .order_by(Column.position.asc())
            )
            return list(session.exec(statement).all())

    @staticmethod
    def get_primary_keys(table_id: int) -> List[Column]:
        """获取表的主键列"""
        with get_system_db().get_session() as session:
            statement = (
                select(Column)
                .where(Column.table_id == table_id)
                .where(Column.is_primary_key == True)
                .order_by(Column.position.asc())
            )
            return list(session.exec(statement).all())

    @staticmethod
    def get_foreign_keys(table_id: int) -> List[Column]:
        """获取表的外键列"""
        with get_system_db().get_session() as session:
            statement = (
                select(Column)
                .where(Column.table_id == table_id)
                .where(Column.is_foreign_key == True)
                .order_by(Column.position.asc())
            )
            return list(session.exec(statement).all())

    @staticmethod
    def update(column_id: int, column_update: ColumnUpdate) -> Optional[Column]:
        """更新列信息"""
        with get_system_db().get_session() as session:
            db_column = session.get(Column, column_id)
            if not db_column:
                return None
            
            update_data = column_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_column, field, value)
            
            session.add(db_column)
            session.commit()
            session.refresh(db_column)
            return db_column

    @staticmethod
    def delete(column_id: int) -> bool:
        """删除列信息"""
        with get_system_db().get_session() as session:
            db_column = session.get(Column, column_id)
            if not db_column:
                return False
            
            session.delete(db_column)
            session.commit()
            return True

    @staticmethod
    def delete_by_table_id(table_id: int) -> int:
        """根据表ID删除所有列信息"""
        with get_system_db().get_session() as session:
            statement = select(Column).where(Column.table_id == table_id)
            columns = list(session.exec(statement).all())
            count = len(columns)
            for column in columns:
                session.delete(column)
            session.commit()
            return count

    @staticmethod
    def get_by_name_and_table(name: str, table_id: int) -> Optional[Column]:
        """根据列名和表ID获取列信息"""
        with get_system_db().get_session() as session:
            statement = (
                select(Column)
                .where(Column.name == name)
                .where(Column.table_id == table_id)
            )
            return session.exec(statement).first()

    @staticmethod
    def create_or_update(column: ColumnCreate) -> Column:
        """创建或更新列信息（基于 table_id + name 的唯一性）"""
        # 根据 table_id + name 查找是否已存在
        existing_column = ColumnService.get_by_name_and_table(column.name, column.table_id)
        if existing_column:
            # 如果存在，则更新（只更新非空字段，保留原有的非空值）
            update_data = column.model_dump(by_alias=False)
            # 过滤掉值为 None 的字段，保留数据库中已有的值
            update_data = {k: v for k, v in update_data.items() if v is not None}
            return ColumnService.update(existing_column.id, ColumnUpdate(**update_data))
        # 如果不存在，则创建
        return ColumnService.create(column)
