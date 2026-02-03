"""
样本服务 - 增删改查
"""
from typing import Optional, List, Dict
from sqlmodel import Session, select
from src.core.system_database import get_system_db
from src.models.do import Sample, Column
from src.models.dto.request import SampleCreate, SampleUpdate

from .column_service import ColumnService
from .table_service import TableService


class SampleService:
    """样本服务类"""

    @staticmethod
    def create(sample: SampleCreate) -> Sample:
        """创建样本"""
        with get_system_db().get_session() as session:
            db_sample = Sample(**sample.model_dump())
            session.add(db_sample)
            session.commit()
            session.refresh(db_sample)
            return db_sample

    @staticmethod
    def get_by_id(sample_id: str) -> Optional[Sample]:
        """根据ID获取样本"""
        with get_system_db().get_session() as session:
            return session.get(Sample, sample_id)

    @staticmethod
    def get_all(limit: int = 100, offset: int = 0, table_id: Optional[int] = None, column_id: Optional[int] = None, sample_type: Optional[str] = None) -> List[Sample]:
        """获取样本列表"""
        with get_system_db().get_session() as session:
            statement = select(Sample)
            # 兼容：按 table_id 间接筛选（通过 Sample.column_id -> Column.table_id）
            if table_id is not None:
                col_ids = list(session.exec(select(Column.id).where(Column.table_id == table_id)).all())
                if not col_ids:
                    return []
                statement = statement.where(Sample.column_id.in_(col_ids))
            if column_id is not None:
                statement = statement.where(Sample.column_id == column_id)
            if sample_type is not None:
                statement = statement.where(Sample.sample_type == sample_type)
            statement = statement.order_by(Sample.created_at.desc()).limit(limit).offset(offset)
            return list(session.exec(statement).all())

    @staticmethod
    def count(table_id: Optional[int] = None, column_id: Optional[int] = None, sample_type: Optional[str] = None) -> int:
        """获取样本总数"""
        from sqlmodel import func
        with get_system_db().get_session() as session:
            statement = select(func.count(Sample.id))
            # 兼容：按 table_id 间接筛选（通过 Sample.column_id -> Column.table_id）
            if table_id is not None:
                col_ids = list(session.exec(select(Column.id).where(Column.table_id == table_id)).all())
                if not col_ids:
                    return 0
                statement = statement.where(Sample.column_id.in_(col_ids))
            if column_id is not None:
                statement = statement.where(Sample.column_id == column_id)
            if sample_type is not None:
                statement = statement.where(Sample.sample_type == sample_type)
            result = session.exec(statement).one()
            return result if result else 0

    @staticmethod
    def get_by_table_id(table_id: int) -> List[Sample]:
        """根据表ID获取样本列表（兼容：通过列ID间接关联）"""
        return SampleService.get_all(limit=1000, offset=0, table_id=table_id)

    @staticmethod
    def get_by_column_id(column_id: int) -> List[Sample]:
        """根据列ID获取样本列表"""
        with get_system_db().get_session() as session:
            statement = (
                select(Sample)
                .where(Sample.column_id == column_id)
                .order_by(Sample.created_at.desc())
            )
            return list(session.exec(statement).all())

    @staticmethod
    def get_by_type(sample_type: str, limit: int = 100, offset: int = 0) -> List[Sample]:
        """根据样本类型获取样本列表"""
        with get_system_db().get_session() as session:
            statement = (
                select(Sample)
                .where(Sample.sample_type == sample_type)
                .order_by(Sample.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            return list(session.exec(statement).all())

    @staticmethod
    def update(sample_id: str, sample_update: SampleUpdate) -> Optional[Sample]:
        """更新样本"""
        with get_system_db().get_session() as session:
            db_sample = session.get(Sample, sample_id)
            if not db_sample:
                return None
            
            update_data = sample_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_sample, field, value)
            
            session.add(db_sample)
            session.commit()
            session.refresh(db_sample)
            return db_sample

    @staticmethod
    def delete(sample_id: str) -> bool:
        """删除样本"""
        with get_system_db().get_session() as session:
            db_sample = session.get(Sample, sample_id)
            if not db_sample:
                return False
            
            session.delete(db_sample)
            session.commit()
            return True

    @staticmethod
    def delete_by_table_id(table_id: int) -> int:
        """根据表ID删除所有样本（兼容：通过列ID间接关联）"""
        with get_system_db().get_session() as session:
            col_ids = list(session.exec(select(Column.id).where(Column.table_id == table_id)).all())
            if not col_ids:
                return 0
            statement = select(Sample).where(Sample.column_id.in_(col_ids))
            samples = list(session.exec(statement).all())
            count = len(samples)
            for sample in samples:
                session.delete(sample)
            session.commit()
            return count

    @staticmethod
    def delete_by_column_id(column_id: int) -> int:
        """根据列ID删除所有样本"""
        with get_system_db().get_session() as session:
            statement = select(Sample).where(Sample.column_id == column_id)
            samples = list(session.exec(statement).all())
            count = len(samples)
            for sample in samples:
                session.delete(sample)
            session.commit()
            return count

    @staticmethod
    def get_by_column_and_type(column_id: int, sample_type: str) -> Optional[Sample]:
        """根据列ID和样本类型获取样本"""
        with get_system_db().get_session() as session:
            statement = (
                select(Sample)
                .where(Sample.column_id == column_id)
                .where(Sample.sample_type == sample_type)
            )
            return session.exec(statement).first()

    @staticmethod
    def get_by_table_and_type(table_id: int, sample_type: str) -> Optional[Sample]:
        """已废弃：Sample 不再直接关联 table_id"""
        raise NotImplementedError("Sample 不再支持通过 table_id 直接查询")

    @staticmethod
    def create_or_update(sample: SampleCreate) -> Sample:
        """创建或更新样本信息（基于 column_id + sample_type 的唯一性）"""
        existing_sample = SampleService.get_by_column_and_type(sample.column_id, sample.sample_type)
        if existing_sample:
            update_data = {k: v for k, v in sample.model_dump().items() if v is not None}
            return SampleService.update(existing_sample.id, SampleUpdate(**update_data))
        return SampleService.create(sample)

    @staticmethod
    def get_table_and_column_from_id(sample_id: str) -> Dict:
        """根据样本ID获取表和列"""
        if not sample_id:
            return {}
        with get_system_db().get_session() as session:
            sample = session.get(Sample, sample_id)
            if not sample:
                return {}
            column = ColumnService.get_by_id(sample.column_id)
            if not column:
                return {}
            table = TableService.get_by_id(column.table_id)
            if not table:
                return {}
            return {
                "id": column.id,
                "table_name": table.name,
                "table_name_cn": table.name_cn or table.name,
                "table_comment": table.comment or table.name_cn or table.name,
                "column_name": column.name,
                "column_name_cn": column.name_cn or column.name,
                "column_comment": column.comment or column.name_cn or column.name,
            }
