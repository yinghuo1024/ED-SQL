"""
示例服务 - 增删改查
"""
from typing import Optional, List
from sqlmodel import Session, select
from src.core.system_database import get_system_db
from src.models.do import Example
from src.models.dto.request import ExampleCreate, ExampleUpdate


class ExampleService:
    """示例服务类"""

    @staticmethod
    def create(example: ExampleCreate) -> Example:
        """创建示例"""
        with get_system_db().get_session() as session:
            db_example = Example(**example.model_dump())
            session.add(db_example)
            session.commit()
            session.refresh(db_example)
            return db_example

    @staticmethod
    def get_by_id(example_id: int) -> Optional[Example]:
        """根据ID获取示例"""
        with get_system_db().get_session() as session:
            return session.get(Example, example_id)

    @staticmethod
    def get_all(limit: int = 100, offset: int = 0, database_name: Optional[str] = None) -> List[Example]:
        """获取示例列表"""
        with get_system_db().get_session() as session:
            statement = select(Example)
            if database_name:
                statement = statement.where(Example.database_name == database_name)
            statement = statement.order_by(Example.created_at.desc()).limit(limit).offset(offset)
            return list(session.exec(statement).all())

    @staticmethod
    def get_by_database_name(database_name: str, limit: int = 100, offset: int = 0) -> List[Example]:
        """根据数据库名称获取示例列表"""
        with get_system_db().get_session() as session:
            statement = (
                select(Example)
                .where(Example.database_name == database_name)
                .order_by(Example.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            return list(session.exec(statement).all())

    @staticmethod
    def update(example_id: int, example_update: ExampleUpdate) -> Optional[Example]:
        """更新示例"""
        with get_system_db().get_session() as session:
            db_example = session.get(Example, example_id)
            if not db_example:
                return None
            
            update_data = example_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_example, field, value)
            
            session.add(db_example)
            session.commit()
            session.refresh(db_example)
            return db_example

    @staticmethod
    def delete(example_id: int) -> bool:
        """删除示例"""
        with get_system_db().get_session() as session:
            db_example = session.get(Example, example_id)
            if not db_example:
                return False
            
            session.delete(db_example)
            session.commit()
            return True

    @staticmethod
    def delete_by_database_name(database_name: str) -> int:
        """根据数据库名称删除所有示例"""
        with get_system_db().get_session() as session:
            statement = select(Example).where(Example.database_name == database_name)
            examples = list(session.exec(statement).all())
            count = len(examples)
            for example in examples:
                session.delete(example)
            session.commit()
            return count

    @staticmethod
    def get_by_query_and_database_name(query: str, database_name: str) -> Optional[Example]:
        """根据查询语句和数据库名称获取示例"""
        with get_system_db().get_session() as session:
            statement = select(Example).where(Example.query == query, Example.database_name == database_name)
            return session.exec(statement).first()

