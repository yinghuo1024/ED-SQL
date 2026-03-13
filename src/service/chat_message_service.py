"""
聊天消息服务 - 增删改查
"""
from typing import Optional, List, Tuple
from sqlmodel import select, func
from sqlalchemy import or_
from src.core.system_database import get_system_db
from src.models.do import ChatMessage, ChatSession
from src.models.dto.request import ChatMessageCreate, ChatMessageUpdate


def _escape_like(value: str) -> str:
    """转义 LIKE 模式中的 % 和 _，避免被当作通配符。"""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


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

    @staticmethod
    def search_by_content(
        keyword: str,
        user_id: int,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Tuple[ChatMessage, ChatSession]]:
        """
        按消息内容关键词搜索当前用户可见的消息（仅搜索 message.content）。
        仅返回当前用户所属会话或未绑定用户的会话中的消息。
        结果按消息创建时间倒序。
        使用两阶段查询避免 MySQL sort buffer 溢出：先按 (id, create_time) 排序分页，再取完整行。
        """
        if not keyword or not keyword.strip():
            return []
        kw = keyword.strip()
        pattern = f"%{_escape_like(kw)}%"
        with get_system_db().get_session() as session:
            # 阶段1：只选 id，按 create_time 排序分页，大幅减少排序占用内存（不包含 content/metadata）
            id_statement = (
                select(ChatMessage.id)
                .join(ChatSession, ChatMessage.session_id == ChatSession.id)
                .where(
                    or_(
                        ChatSession.user_id == user_id,
                        ChatSession.user_id.is_(None),
                    )
                )
                .where(ChatMessage.content.ilike(pattern, escape="\\"))
                .order_by(ChatMessage.create_time.desc())
                .limit(limit)
                .offset(offset)
            )
            id_rows = session.exec(id_statement).all()
            ordered_ids = [r for r in id_rows]
            if not ordered_ids:
                return []
            # 阶段2：按 id 列表取完整消息和会话，不再在 SQL 中 ORDER BY，
            # 避免 sort buffer 溢出；顺序由 ordered_ids 在 Python 中保证
            statement = (
                select(ChatMessage, ChatSession)
                .join(ChatSession, ChatMessage.session_id == ChatSession.id)
                .where(ChatMessage.id.in_(ordered_ids))
            )
            rows = list(session.exec(statement).all())
            # 保持与阶段1相同的顺序（按 create_time 降序）
            by_id = {msg.id: (msg, sess) for msg, sess in rows}
            return [by_id[mid] for mid in ordered_ids if mid in by_id]

    @staticmethod
    def count_search_by_content(keyword: str, user_id: int) -> int:
        """按消息内容关键词统计匹配条数（当前用户可见的会话）。"""
        if not keyword or not keyword.strip():
            return 0
        kw = keyword.strip()
        pattern = f"%{_escape_like(kw)}%"
        with get_system_db().get_session() as session:
            statement = (
                select(func.count(ChatMessage.id))
                .join(ChatSession, ChatMessage.session_id == ChatSession.id)
                .where(
                    or_(
                        ChatSession.user_id == user_id,
                        ChatSession.user_id.is_(None),
                    )
                )
                .where(ChatMessage.content.ilike(pattern, escape="\\"))
            )
            result = session.exec(statement).one()
            return result if result else 0

