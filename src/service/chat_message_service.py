"""
聊天消息服务 - 增删改查
"""
from typing import Optional, List
from sqlmodel import select, func
from src.core.system_database import get_system_db
from src.models.do import ChatMessage
from src.models.dto.request import ChatMessageCreate, ChatMessageUpdate


class ChatMessageService:
    """聊天消息服务类"""

    @staticmethod
    def create(message: ChatMessageCreate) -> ChatMessage:
        """创建聊天消息"""
        with get_system_db().get_session() as session:
            db_message = ChatMessage(**message.model_dump())
            session.add(db_message)
            session.commit()
            session.refresh(db_message)
            return db_message

    @staticmethod
    def get_by_id(message_id: int) -> Optional[ChatMessage]:
        """根据ID获取聊天消息"""
        with get_system_db().get_session() as session:
            return session.get(ChatMessage, message_id)

    @staticmethod
    def get_by_session_id(session_id: str, limit: int = 100, offset: int = 0) -> List[ChatMessage]:
        """根据会话ID获取聊天消息列表"""
        with get_system_db().get_session() as session:
            statement = (
                select(ChatMessage)
                .where(ChatMessage.session_id == session_id)
                .order_by(ChatMessage.create_time.asc())
                .limit(limit)
                .offset(offset)
            )
            return list(session.exec(statement).all())

    @staticmethod
    def count_by_session_id(session_id: str) -> int:
        """获取某会话下的消息总数"""
        with get_system_db().get_session() as session:
            statement = select(func.count(ChatMessage.id)).where(ChatMessage.session_id == session_id)
            result = session.exec(statement).one()
            return result if result else 0

    @staticmethod
    def update(message_id: int, message_update: ChatMessageUpdate) -> Optional[ChatMessage]:
        """更新聊天消息"""
        with get_system_db().get_session() as session:
            db_message = session.get(ChatMessage, message_id)
            if not db_message:
                return None
            
            update_data = message_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_message, field, value)
            
            session.add(db_message)
            session.commit()
            session.refresh(db_message)
            return db_message

    @staticmethod
    def delete(message_id: int) -> bool:
        """删除聊天消息"""
        with get_system_db().get_session() as session:
            db_message = session.get(ChatMessage, message_id)
            if not db_message:
                return False
            
            session.delete(db_message)
            session.commit()
            return True

    @staticmethod
    def delete_by_session_id(session_id: str) -> int:
        """根据会话ID删除所有聊天消息"""
        with get_system_db().get_session() as session:
            statement = select(ChatMessage).where(ChatMessage.session_id == session_id)
            messages = list(session.exec(statement).all())
            count = len(messages)
            for message in messages:
                session.delete(message)
            session.commit()
            return count

