"""页面路由：返回前端 HTML 页面。"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["pages"], include_in_schema=False)

# 静态文件目录
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def _html(filename: str) -> HTMLResponse:
    """读取并返回 HTML 文件内容。"""
    file_path = STATIC_DIR / filename
    if not file_path.is_file():
        return HTMLResponse(content="<h1>页面不存在</h1>", status_code=404)
    return HTMLResponse(content=file_path.read_text(encoding="utf-8"))


@router.get("/", include_in_schema=False)
async def index():
    """主页：文件管理界面。"""
    return _html("index.html")


@router.get("/login", include_in_schema=False)
async def login_page():
    """登录页面。"""
    return _html("login.html")


@router.get("/register", include_in_schema=False)
async def register_page():
    """注册页面。"""
    return _html("register.html")


@router.get("/forgot-password", include_in_schema=False)
async def forgot_password_page():
    """密码重置页面。"""
    return _html("forgot-password.html")


@router.get("/reset-password", include_in_schema=False)
async def reset_password_page():
    """密码重置确认页面（需要已登录）。"""
    return _html("forgot-password.html")