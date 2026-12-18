"""FastAPI 依赖：认证与权限。

提供一组一致的辅助函数，均从 ``Authorization: Bearer <token>`` 头解析当前用户：

- ``get_current_username(request)``  解析用户名，未登录返回 ``None``
- ``require_login(request)``        要求已登录，返回用户名，否则抛 401
- ``require_admin(request)``       要求管理员，返回用户名，否则抛 401/403
- ``is_admin(username)``           判断是否管理员

管理员判定规则：用户名为 ``admin`` 的内置账户（与旧版行为一致）。
"""
from __future__ import annotations

from typing import Optional

from fastapi import HTTPException, Request, status

from .storage import get_session_repo

# 内置管理员账户名
ADMIN_USERNAME = "admin"


def get_current_username(request: Request) -> Optional[str]:
    """从 Authorization 头解析用户名，无效或未登录返回 ``None``。"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth.removeprefix("Bearer ").strip()
    if not token:
        return None
    return get_session_repo().get(token)


def require_login(request: Request) -> str:
    """要求已登录，返回用户名；未登录抛 401。"""
    username = get_current_username(request)
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未登录或会话已过期",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return username


def is_admin(username: str) -> bool:
    """判断是否管理员（内置 admin 账户）。"""
    return username == ADMIN_USERNAME


def require_admin(request: Request) -> str:
    """要求管理员权限，返回用户名；未登录抛 401，非管理员抛 403。"""
    username = require_login(request)
    if not is_admin(username):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要管理员权限",
        )
    return username