"""
用户 CRUD 接口
"""
from typing import Optional, Any
from fastapi import APIRouter, HTTPException, Query, Path

from src.core.auth import create_token
from src.models.dto.request import UserCreate, UserUpdate, UserLogin
from src.models.dto.response import GeneralResponse
from src.service.user_service import UserService
from src.utils.hash_utils import hash_password

router = APIRouter(prefix="/api/user", tags=["user"])


def _user_to_response(user: Any) -> dict:
    """将 User 转为响应 dict，不包含 password_hash"""
    d = user.model_dump()
    d.pop("password_hash", None)
    return d


@router.post("/login", response_model=GeneralResponse)
async def login(request: UserLogin):
    """
    用户登录。
    - **username**: 用户名
    - **password**: 明文密码
    成功返回用户信息（不含密码）及 token，后续请求需在 Header 中携带 Authorization: Bearer <token>。
    """
    user = UserService.verify_login(request.username, request.password)
    if not user:
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    try:
        token = create_token(user.id, user.username or "")
    except ValueError as e:
        raise HTTPException(status_code=500, detail="服务端认证配置异常，无法签发 token")
    data = _user_to_response(user)
    data["token"] = token
    return GeneralResponse(
        success=True,
        data=data,
        message="登录成功",
    )


@router.post("", response_model=GeneralResponse)
async def create_user(request: UserCreate):
    """
    创建用户。
    - **username**: 用户名（唯一）
    - **email**: 邮箱（可选）
    - **password**: 明文密码（可选，与 password_hash 二选一，提供则服务端哈希后存储）
    - **password_hash**: 密码哈希（可选）
    - **status**: 状态，默认 active
    """
    try:
        existing = UserService.get_by_username(request.username)
        if existing:
            raise HTTPException(status_code=400, detail=f"用户名 {request.username} 已存在")
        # 若传了明文密码则哈希后写入，不把 password 传给 create
        create_data = request.model_dump(exclude_unset=True)
        plain = create_data.pop("password", None)
        if plain:
            create_data["password_hash"] = hash_password(plain)
        user = UserService.create(UserCreate(**create_data))
        return GeneralResponse(
            success=True,
            data=_user_to_response(user),
            message="用户创建成功",
        )
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"请求参数错误: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建用户失败: {str(e)}")


@router.get("", response_model=GeneralResponse)
async def list_users(
    limit: int = Query(100, description="每页数量", ge=1, le=500),
    offset: int = Query(0, description="偏移量", ge=0),
    status: Optional[str] = Query(None, description="按状态筛选"),
):
    """获取用户列表。"""
    try:
        users = UserService.get_all(limit=limit, offset=offset, status=status)
        total = UserService.count(status=status)
        return GeneralResponse(
            success=True,
            data={"items": [_user_to_response(u) for u in users], "total": total},
            message="用户列表获取成功",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"获取用户列表失败: {str(e)}")


@router.get("/{user_id}", response_model=GeneralResponse)
async def get_user(
    user_id: int = Path(..., description="用户ID"),
):
    """根据 ID 获取用户详情。"""
    user = UserService.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail=f"用户 {user_id} 不存在")
    return GeneralResponse(
        success=True,
        data=_user_to_response(user),
        message="用户获取成功",
    )


@router.put("/{user_id}", response_model=GeneralResponse)
async def update_user(
    user_id: int = Path(..., description="用户ID"),
    request: UserUpdate = ...,
):
    """更新用户（只更新传入的字段）。若传 password 则哈希后更新密码。"""
    try:
        if request.username is not None:
            existing = UserService.get_by_username(request.username)
            if existing and existing.id != user_id:
                raise HTTPException(status_code=400, detail=f"用户名 {request.username} 已被占用")
        update_data = request.model_dump(exclude_unset=True)
        plain = update_data.pop("password", None)
        if plain:
            update_data["password_hash"] = hash_password(plain)
        user = UserService.update(user_id, UserUpdate(**update_data))
        if not user:
            raise HTTPException(status_code=404, detail=f"用户 {user_id} 不存在")
        return GeneralResponse(
            success=True,
            data=_user_to_response(user),
            message="用户更新成功",
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"更新用户失败: {str(e)}")


@router.delete("/{user_id}", response_model=GeneralResponse)
async def delete_user(
    user_id: int = Path(..., description="用户ID"),
):
    """删除用户（会级联删除该用户的记忆）。"""
    success = UserService.delete(user_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"用户 {user_id} 不存在")
    return GeneralResponse(
        success=True,
        message=f"用户 {user_id} 已删除",
    )
