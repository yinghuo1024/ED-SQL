"""
聊天会话服务 - 增删改查
"""
from typing import Optional, List
from sqlmodel import select, func
from src.core.system_database import get_system_db
from src.models.do import ChatSession, ChatMessage
from src.models.dto.request import ChatSessionCreate, ChatSessionUpdate


class ChatSessionService:
    """聊天会话服务类"""

    @staticmethod
    def create(session: ChatSessionCreate) -> ChatSession:
        """创建聊天会话"""
        with get_system_db().get_session() as db_session:
            db_session_obj = ChatSession(**session.model_dump())
            db_session.add(db_session_obj)
            db_session.commit()
            db_session.refresh(db_session_obj)
            return db_session_obj

    @staticmethod
    def get_by_id(session_id: str, user_id: Optional[int] = None) -> Optional[ChatSession]:
        """根据ID获取聊天会话。若传入 user_id 则校验归属，非所属用户返回 None。"""
        with get_system_db().get_session() as session:
            s = session.get(ChatSession, session_id)
            if s is None:
                return None
            if user_id is not None and s.user_id is not None and s.user_id != user_id:
                return None
            return s

    @staticmethod
    def get_all(limit: int = 100, offset: int = 0, user_id: Optional[int] = None) -> List[ChatSession]:
        """获取聊天会话列表"""
        with get_system_db().get_session() as session:
            statement = select(ChatSession)
            if user_id is not None:
                statement = statement.where(ChatSession.user_id == user_id)
            statement = statement.order_by(ChatSession.update_time.desc()).limit(limit).offset(offset)
            return list(session.exec(statement).all())

    @staticmethod
    def get_pinned(user_id: Optional[int] = None) -> List[ChatSession]:
        """获取置顶的聊天会话列表"""
        with get_system_db().get_session() as session:
            statement = select(ChatSession).where(ChatSession.is_pinned == 1)
            if user_id is not None:
                statement = statement.where(ChatSession.user_id == user_id)
            statement = statement.order_by(ChatSession.update_time.desc())
            return list(session.exec(statement).all())

    @staticmethod
    def count(user_id: Optional[int] = None) -> int:
        """获取会话总数（可选按 user_id 筛选）"""
        with get_system_db().get_session() as session:
            statement = select(func.count(ChatSession.id))
            if user_id is not None:
                statement = statement.where(ChatSession.user_id == user_id)
            result = session.exec(statement).one()
            return result if result else 0

    @staticmethod
    def update(session_id: str, session_update: ChatSessionUpdate, user_id: Optional[int] = None) -> Optional[ChatSession]:
        """更新聊天会话。若传入 user_id 则校验归属，非所属用户返回 None。"""
        with get_system_db().get_session() as session:
            db_session = session.get(ChatSession, session_id)
            if not db_session:
                return None
            if user_id is not None and db_session.user_id is not None and db_session.user_id != user_id:
                return None
            update_data = session_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_session, field, value)
            session.add(db_session)
            session.commit()
            session.refresh(db_session)
            return db_session

    @staticmethod
    def delete(session_id: str, user_id: Optional[int] = None) -> bool:
        """删除聊天会话及其所属全部消息。若传入 user_id 则校验归属，非所属用户返回 False。"""
        with get_system_db().get_session() as session:
            db_session = session.get(ChatSession, session_id)
            if not db_session:
                return False
            if user_id is not None and db_session.user_id is not None and db_session.user_id != user_id:
                return False
            # 先删除该会话下的所有消息，再删除会话（同一事务）
            statement = select(ChatMessage).where(ChatMessage.session_id == session_id)
            for msg in session.exec(statement).all():
                session.delete(msg)
            session.delete(db_session)
            session.commit()
            return True

    @staticmethod
    def unbind_datasource(datasource_id: int) -> int:
        """将绑定到指定数据源的所有会话解绑（置 datasource_id 为 None）。返回解绑数量。"""
        with get_system_db().get_session() as session:
            statement = select(ChatSession).where(ChatSession.datasource_id == datasource_id)
            sessions = list(session.exec(statement).all())
            for s in sessions:
                s.datasource_id = None
                session.add(s)
            session.commit()
            return len(sessions)

    @staticmethod
    def archive(session_id: str, user_id: Optional[int] = None) -> Optional[ChatSession]:
        """归档聊天会话。若传入 user_id 则校验归属。"""
        return ChatSessionService.update(session_id, ChatSessionUpdate(status="archived"), user_id=user_id)

