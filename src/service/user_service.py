"""
用户服务 - 增删改查
"""
from typing import Optional, List
from sqlmodel import select, func
from src.core.system_database import get_system_db
from src.models.do import User
from src.models.dto.request import UserCreate, UserUpdate
from src.utils.hash_utils import verify_password


class UserService:
    """用户服务类"""

    @staticmethod
    def create(user: UserCreate) -> User:
        """创建用户"""
        with get_system_db().get_session() as db_session:
            db_obj = User(**user.model_dump())
            db_session.add(db_obj)
            db_session.commit()
            db_session.refresh(db_obj)
            return db_obj

    @staticmethod
    def get_by_id(user_id: int) -> Optional[User]:
        """根据ID获取用户"""
        with get_system_db().get_session() as session:
            return session.get(User, user_id)

    @staticmethod
    def get_by_username(username: str) -> Optional[User]:
        """根据用户名获取用户"""
        with get_system_db().get_session() as session:
            statement = select(User).where(User.username == username)
            return session.exec(statement).first()

    @staticmethod
    def verify_login(username: str, password: str) -> Optional[User]:
        """
        校验用户名与密码，成功返回用户对象，失败返回 None。
        仅当用户存在、状态为 active 且密码正确时返回用户。
        """
        user = UserService.get_by_username(username)
        if not user or user.status != "active":
            return None
        if not verify_password(password, user.password_hash):
            return None
        return user

    @staticmethod
    def get_all(
        limit: int = 100,
        offset: int = 0,
        status: Optional[str] = None,
    ) -> List[User]:
        """获取用户列表"""
        with get_system_db().get_session() as session:
            statement = select(User)
            if status is not None:
                statement = statement.where(User.status == status)
            statement = statement.order_by(User.id).limit(limit).offset(offset)
            return list(session.exec(statement).all())

    @staticmethod
    def count(status: Optional[str] = None) -> int:
        """获取用户总数（可选按 status 筛选）"""
        with get_system_db().get_session() as session:
            statement = select(func.count(User.id))
            if status is not None:
                statement = statement.where(User.status == status)
            result = session.exec(statement).one()
            return result if result else 0

    @staticmethod
    def update(user_id: int, user_update: UserUpdate) -> Optional[User]:
        """更新用户"""
        with get_system_db().get_session() as session:
            db_user = session.get(User, user_id)
            if not db_user:
                return None

            update_data = user_update.model_dump(exclude_unset=True)
            for field, value in update_data.items():
                setattr(db_user, field, value)

            session.add(db_user)
            session.commit()
            session.refresh(db_user)
            return db_user

    @staticmethod
    def delete(user_id: int) -> bool:
        """删除用户"""
        with get_system_db().get_session() as session:
            db_user = session.get(User, user_id)
            if not db_user:
                return False

            session.delete(db_user)
            session.commit()
            return True
