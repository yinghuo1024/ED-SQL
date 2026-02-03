"""
表信息服务 - 增删改查
"""
from typing import Optional, List
from sqlmodel import Session, select
from src.core.system_database import get_system_db
from src.models.do import Table
from src.models.dto.request import TableCreate, TableUpdate


class TableService:
    """表信息服务类"""

    @staticmethod
    def create(table: TableCreate) -> Table:
        """创建表信息"""
        with get_system_db().get_session() as session:
            db_table = Table(**table.model_dump())
            session.add(db_table)
            session.commit()
            session.refresh(db_table)
            return db_table

    @staticmethod
    def get_by_id(table_id: int) -> Optional[Table]:
        """根据ID获取表信息"""
        with get_system_db().get_session() as session:
            return session.get(Table, table_id)

    @staticmethod
    def get_all(limit: int = 100, offset: int = 0, data_source_id: Optional[int] = None) -> List[Table]:
        """获取表信息列表"""
        with get_system_db().get_session() as session:
            statement = select(Table)
            if data_source_id is not None:
                statement = statement.where(Table.data_source_id == data_source_id)
            statement = statement.order_by(Table.created_at.desc()).limit(limit).offset(offset)
            return list(session.exec(statement).all())

    @staticmethod
    def count(data_source_id: Optional[int] = None) -> int:
        """获取表信息总数"""
        from sqlmodel import func
        with get_system_db().get_session() as session:
            statement = select(func.count(Table.id))
            if data_source_id is not None:
                statement = statement.where(Table.data_source_id == data_source_id)
            result = session.exec(statement).one()
            return result if result else 0

    @staticmethod
    def get_by_name_and_datasource(name: str, data_source_id: int) -> Optional[Table]:
        """根据表名和数据源ID获取表信息"""
        with get_system_db().get_session() as session:
            statement = (
                select(Table)
                .where(Table.name == name)
                .where(Table.data_source_id == data_source_id)
            )
            return session.exec(statement).first()

    @staticmethod
    def update(table_id: int, table_update: TableUpdate) -> Optional[Table]:
        """更新表信息"""
        with get_system_db().get_session() as session:
            db_table = session.get(Table, table_id)
            if not db_table:
                return None
            
            update_data = table_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_table, field, value)
            
            session.add(db_table)
            session.commit()
            session.refresh(db_table)
            return db_table

    @staticmethod
    def delete(table_id: int) -> bool:
        """删除表信息"""
        with get_system_db().get_session() as session:
            db_table = session.get(Table, table_id)
            if not db_table:
                return False
            
            session.delete(db_table)
            session.commit()
            return True

    @staticmethod
    def delete_by_datasource_id(data_source_id: int) -> int:
        """根据数据源ID删除所有表信息"""
        with get_system_db().get_session() as session:
            statement = select(Table).where(Table.data_source_id == data_source_id)
            tables = list(session.exec(statement).all())
            count = len(tables)
            for table in tables:
                session.delete(table)
            session.commit()
            return count

    @staticmethod
    def create_or_update(table: TableCreate) -> Table:
        """创建或更新表信息（基于 data_source_id + name 的唯一性）"""
        # 根据 data_source_id + name 查找是否已存在
        existing_table = TableService.get_by_name_and_datasource(table.name, table.data_source_id)
        if existing_table:
            # 如果存在，则更新（只更新非空字段，保留原有的非空值）
            update_data = table.model_dump(by_alias=False)
            # 过滤掉值为 None 的字段，保留数据库中已有的值
            update_data = {k: v for k, v in update_data.items() if v is not None}
            return TableService.update(existing_table.id, TableUpdate(**update_data))
        # 如果不存在，则创建
        return TableService.create(table)

