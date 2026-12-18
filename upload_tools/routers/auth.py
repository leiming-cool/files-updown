"""认证相关路由：登录、注册、登出、当前用户、密码管理。

所有端点同时注册 ``/xxx`` 与 ``/api/xxx`` 两种路径，兼容前端不同的
``API_BASE_URL`` 写法（部分页面不带 ``/api`` 前缀）。

输入同时兼容表单（``application/x-www-form-urlencoded`` /
``multipart/form-data``）与 JSON（见 ``utils.read_request_data``）。
"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, HTTPException, Request, status

from ..config import get_settings
from ..deps import require_login, is_admin
from ..schemas import TokenResponse, MessageResponse
from ..security import hash_password, verify_password, generate_token
from ..storage import get_user_repo, get_session_repo
from ..utils import read_request_data, public_user

router = APIRouter(tags=["auth"])


# ---- 路由 ----


@router.post("/login")
@router.post("/api/login")
async def login(request: Request):
    """用户登录：验证用户名密码，签发访问令牌。"""
    data = await read_request_data(request)
    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "").strip()

    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名和密码不能为空",
        )

    user_repo = get_user_repo()
    user = user_repo.get(username)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
        )

    if not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="用户已被禁用",
        )

    if not verify_password(password, user.get("password", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="密码错误",
        )

    # 签发令牌
    token = generate_token()
    get_session_repo().put(token, username)

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        username=username,
    )


@router.post("/register")
@router.post("/api/register")
async def register(request: Request):
    """用户注册：验证邀请码，创建新用户。"""
    settings = get_settings()

    if not settings.allow_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="注册功能已关闭",
        )

    # 邀请码校验
    if settings.require_invite_code:
        # 未配置邀请码时全部拒绝
        if not settings.invite_code:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="邀请码未配置",
            )

    data = await read_request_data(request)
    username = str(data.get("username") or "").strip()
    password = str(data.get("password") or "").strip()
    invite_code = str(data.get("invite_code") or "").strip()

    if not username or not password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名和密码不能为空",
        )

    if settings.require_invite_code and invite_code != settings.invite_code:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="邀请码错误",
        )

    if len(username) < 3 or len(password) < 6:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名至少 3 个字符，密码至少 6 个字符",
        )

    user_repo = get_user_repo()
    if user_repo.get(username):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="用户已存在",
        )

    user_repo.put(username, {
        "username": username,
        "password": hash_password(password),
        "is_active": True,
        "full_name": username,
        "email": "",
        "created_at": datetime.now().isoformat(),
    })

    return MessageResponse(message="注册成功")


@router.post("/logout")
@router.post("/api/logout")
async def logout(request: Request):
    """用户登出：从会话存储中移除令牌。"""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header.removeprefix("Bearer ").strip()
        if token:
            get_session_repo().delete(token)
    return MessageResponse(message="登出成功")


@router.get("/me")
@router.get("/api/me")
async def get_me(request: Request):
    """获取当前登录用户信息（不含密码）。"""
    username = require_login(request)
    user_repo = get_user_repo()
    user_data = user_repo.get(username)
    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )
    return public_user(user_data)


@router.post("/change-password")
@router.post("/api/change-password")
async def change_password(request: Request):
    """修改密码：验证旧密码，设置新密码（仅当前用户）。"""
    data = await read_request_data(request)
    old_password = str(data.get("old_password") or "").strip()
    new_password = str(data.get("new_password") or "").strip()

    if not old_password or not new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="旧密码和新密码不能为空",
        )

    username = require_login(request)
    user_repo = get_user_repo()
    user_data = user_repo.get(username)
    if not user_data:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    if not verify_password(old_password, user_data.get("password", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="旧密码错误",
        )

    user_repo.set_password(username, hash_password(new_password))
    return MessageResponse(message="密码修改成功")


@router.post("/reset-password")
@router.post("/api/reset-password")
async def reset_password(request: Request):
    """重置密码：管理员可重置任意用户；普通用户仅能重置自己的密码（无需旧密码）。"""
    data = await read_request_data(request)
    target_username = str(data.get("username") or "").strip()
    new_password = str(data.get("new_password") or "").strip()

    if not target_username or not new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名和新密码不能为空",
        )

    # 未指定 username 时默认重置当前登录用户
    operator = require_login(request)
    if not target_username:
        target_username = operator

    # 只能重置自己的密码，管理员可重置任何用户
    if target_username != operator and not is_admin(operator):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只能修改自己的密码",
        )

    user_repo = get_user_repo()
    if not user_repo.get(target_username):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    user_repo.set_password(target_username, hash_password(new_password))

    # 密码已变更，强制该用户所有会话失效
    get_session_repo().delete_user_sessions(target_username)

    return MessageResponse(message=f"用户 {target_username} 的密码已重置")