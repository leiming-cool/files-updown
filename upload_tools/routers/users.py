"""用户相关路由：用户列表、详情、创建、删除、密码管理。

安全约定：
- 所有响应只暴露公开字段（username / full_name / email / is_active / created_at），
  绝不返回密码哈希或内部字段。
- 用户列表 / 详情对任意已登录用户开放（与旧版 API 一致）。
- 创建 / 删除用户仅管理员可操作。
- 修改密码：本人（需验证旧密码）或管理员。

输入同时兼容 ``application/x-www-form-urlencoded``、``multipart/form-data``
与 ``application/json``（见 ``utils.read_request_data``）。
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, status

from ..deps import require_login, require_admin, is_admin
from ..security import hash_password, verify_password
from ..storage import get_user_repo, get_session_repo
from ..utils import read_request_data, public_user

router = APIRouter(tags=["users"])


# ---- 路由 ----


@router.get("/users")
@router.get("/api/users")
async def list_users(request: Request):
    """获取用户列表（任意已登录用户，仅公开字段）。"""
    require_login(request)
    user_repo = get_user_repo()
    users = [public_user(u) for u in user_repo.list_all()]
    return {"users": users, "total": len(users)}


@router.get("/users/{username}")
@router.get("/api/users/{username}")
async def get_user(username: str, request: Request):
    """获取用户详情（任意已登录用户，仅公开字段）。"""
    require_login(request)
    user_repo = get_user_repo()
    user_data = user_repo.get(username)
    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )
    return public_user(user_data)


@router.post("/users/create")
@router.post("/api/users/create")
async def create_user(request: Request):
    """创建新用户（仅管理员）。"""
    require_admin(request)

    data = await read_request_data(request)
    new_username = str(data.get("username", "")).strip()
    password = str(data.get("password", "")).strip()
    is_active = data.get("is_active", True)
    if isinstance(is_active, str):
        is_active = is_active.lower() not in ("false", "0", "no", "off")
    email = str(data.get("email", "")).strip()
    full_name = str(data.get("full_name", "")).strip() or new_username

    if not new_username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名和密码不能为空",
        )

    if len(password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="密码至少 6 个字符",
        )

    user_repo = get_user_repo()
    if user_repo.get(new_username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户已存在",
        )

    user_repo.put(new_username, {
        "username": new_username,
        "password": hash_password(password),
        "is_active": bool(is_active),
        "full_name": full_name,
        "email": email,
        "created_at": datetime.now().isoformat(),
    })

    return {
        "success": True,
        "username": new_username,
        "message": "用户创建成功",
    }


@router.delete("/users/{username}")
@router.delete("/api/users/{username}")
async def delete_user(username: str, request: Request):
    """删除用户（仅管理员）。"""
    require_admin(request)
    user_repo = get_user_repo()

    if not user_repo.get(username):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    # 不能删除内置 admin 账户自身（避免把自己锁在门外）
    if username == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="不能删除内置管理员账户",
        )

    user_repo.delete(username)
    get_session_repo().delete_user_sessions(username)

    return {"success": True, "message": f"用户 {username} 已删除"}


@router.post("/users/{username}/change-password")
@router.post("/api/users/{username}/change-password")
async def change_user_password(username: str, request: Request):
    """修改用户密码：本人（需验证旧密码）或管理员。"""
    data = await read_request_data(request)
    new_password = str(data.get("new_password") or "").strip()

    if not new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="新密码不能为空",
        )

    operator = require_login(request)

    # 只能修改自己的密码（除非是管理员）
    if username != operator and not is_admin(operator):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权修改此用户的密码",
        )

    user_repo = get_user_repo()
    user_data = user_repo.get(username)
    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    # 本人修改自己的密码时，必须验证旧密码
    if username == operator:
        old_password = str(data.get("old_password") or "").strip()
        if not old_password:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="修改自己的密码需要验证旧密码",
            )
        if not verify_password(old_password, user_data.get("password", "")):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="旧密码错误",
            )

    user_repo.set_password(username, hash_password(new_password))

    # 密码已变更，强制该用户所有会话失效
    get_session_repo().delete_user_sessions(username)

    return {"success": True, "message": "密码修改成功"}