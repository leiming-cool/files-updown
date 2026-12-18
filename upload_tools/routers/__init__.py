"""API 路由模块。"""
from __future__ import annotations

from .pages import router as pages_router
from .auth import router as auth_router
from .files import router as files_router
from .users import router as users_router
from .admin import router as admin_router
from .logs import router as logs_router

__all__ = [
    "pages_router",
    "auth_router",
    "files_router",
    "users_router",
    "admin_router",
    "logs_router",
]