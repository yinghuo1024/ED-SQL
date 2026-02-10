"""
记忆服务 - 增删改查
"""
from typing import Optional, List
from sqlmodel import select, func
from src.core.system_database import get_system_db
from src.models.do import Memory
from src.models.dto.request import MemoryCreate, MemoryUpdate


class MemoryService:
    """记忆服务类"""

    @staticmethod
    def create(memory: MemoryCreate) -> Memory:
        """创建记忆"""
        with get_system_db().get_session() as db_session:
            data = memory.model_dump()
            data["memory_metadata"] = data.pop("metadata", None)
            db_obj = Memory(**data)
            db_session.add(db_obj)
            db_session.commit()
            db_session.refresh(db_obj)
            return db_obj

    @staticmethod
    def get_by_id(memory_id: int) -> Optional[Memory]:
        """根据ID获取记忆"""
        with get_system_db().get_session() as session:
            return session.get(Memory, memory_id)

    @staticmethod
    def get_all(
        limit: int = 100,
        offset: int = 0,
        session_id: Optional[str] = None,
        user_id: Optional[int] = None,
        memory_type: Optional[str] = None,
    ) -> List[Memory]:
        """获取记忆列表（支持按 session_id / user_id / memory_type 筛选）"""
        with get_system_db().get_session() as session:
            statement = select(Memory)
            if session_id is not None:
                statement = statement.where(Memory.session_id == session_id)
            if user_id is not None:
                statement = statement.where(Memory.user_id == user_id)
            if memory_type is not None:
                statement = statement.where(Memory.memory_type == memory_type)
            statement = statement.order_by(Memory.update_time.desc()).limit(limit).offset(offset)
            return list(session.exec(statement).all())

    @staticmethod
    def count(
        session_id: Optional[str] = None,
        user_id: Optional[int] = None,
        memory_type: Optional[str] = None,
    ) -> int:
        """获取记忆总数（可选筛选）"""
        with get_system_db().get_session() as session:
            statement = select(func.count(Memory.id))
            if session_id is not None:
                statement = statement.where(Memory.session_id == session_id)
            if user_id is not None:
                statement = statement.where(Memory.user_id == user_id)
            if memory_type is not None:
                statement = statement.where(Memory.memory_type == memory_type)
            result = session.exec(statement).one()
            return result if result else 0

    @staticmethod
    def update(memory_id: int, memory_update: MemoryUpdate) -> Optional[Memory]:
        """更新记忆"""
        with get_system_db().get_session() as session:
            db_memory = session.get(Memory, memory_id)
            if not db_memory:
                return None

            update_data = memory_update.model_dump(exclude_unset=True)
            if "metadata" in update_data:
                update_data["memory_metadata"] = update_data.pop("metadata")
            for field, value in update_data.items():
                setattr(db_memory, field, value)

            session.add(db_memory)
            session.commit()
            session.refresh(db_memory)
            return db_memory

    @staticmethod
    def delete(memory_id: int) -> bool:
        """删除记忆"""
        with get_system_db().get_session() as session:
            db_memory = session.get(Memory, memory_id)
            if not db_memory:
                return False

            session.delete(db_memory)
            session.commit()
            return True
