"""FastAPI 应用工厂。

提供 ``create_app()`` 工厂函数，用于创建和配置 FastAPI 应用实例。
同时在模块加载时完成日志初始化（控制台 + 数据目录下的 ``server.log``）。
"""
from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from .config import get_settings
from .routers import (
    auth_router,
    files_router,
    users_router,
    admin_router,
    logs_router,
    pages_router,
)

logger = logging.getLogger("upload_tools")


_logging_configured = False


def _setup_logging() -> None:
    """配置日志：数据目录下的 ``server.log``，交互式终端同时输出到控制台。

    日志文件路径与 ``/logs`` 接口读取的路径保持一致（见 ``routers/logs.py``）。
    重复调用（如热重载）时不会重复添加处理器。
    """
    global _logging_configured
    if _logging_configured:
        return
    _logging_configured = True

    settings = get_settings()
    log_file = Path(settings.data_dir) / "server.log"
    log_file.parent.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(logging.INFO)

    # 文件处理器（始终启用）
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    )
    root.addHandler(file_handler)

    # 控制台处理器（仅当 stdout 是交互式终端时）
    if hasattr(sys.stdout, "isatty") and sys.stdout.isatty():
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
        root.addHandler(console)


def _init_default_users() -> None:
    """初始化默认用户（如果用户数据库为空）。

    默认创建 admin 管理员账户。密码可通过环境变量
    ``UPLOAD_TOOLS_ADMIN_PASSWORD`` 指定，否则使用随机生成的密码
    并打印到日志。
    """
    import os

    from .storage import get_user_repo
    from .security import hash_password

    user_repo = get_user_repo()
    if user_repo.list_all():
        # 已有用户，跳过初始化
        return

    # 从环境变量读取密码，未设置则生成随机密码
    default_password = os.environ.get("UPLOAD_TOOLS_ADMIN_PASSWORD", "")
    if not default_password:
        import secrets

        default_password = secrets.token_urlsafe(16)

    user_repo.put("admin", {
        "username": "admin",
        "password": hash_password(default_password),
        "is_active": True,
        "full_name": "系统管理员",
        "email": "",
        "created_at": datetime.now().isoformat(),
    })

    # 安全提示：将默认密码写入日志（仅首次启动时）
    logger.warning("=" * 50)
    logger.warning("初始管理员账户已创建")
    logger.warning("用户名: admin")
    logger.warning("密码: %s", default_password)
    logger.warning("请登录后立即修改密码！")
    logger.warning("=" * 50)


class NoCacheHTMLMiddleware(BaseHTTPMiddleware):
    """对 HTML 页面禁用缓存，确保浏览器每次都获取最新内容。"""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        content_type = response.headers.get("content-type", "")
        if "text/html" in content_type:
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期：启动时初始化数据与日志，关闭时记录状态。"""
    settings = get_settings()
    settings.ensure_dirs()
    _setup_logging()

    # 初始化默认用户
    _init_default_users()

    # 打印配置信息
    logger.info("=" * 50)
    logger.info("文件上传下载服务启动中")
    logger.info("监听地址: http://%s:%d", settings.host, settings.port)
    logger.info("上传目录: %s", settings.upload_dir)
    logger.info("下载目录: %s", settings.download_dir)
    logger.info("数据文件: %s", settings.data_dir)
    logger.info("=" * 50)

    yield

    logger.info("=" * 50)
    logger.info("文件上传下载服务已停止")
    logger.info("=" * 50)


def create_app() -> FastAPI:
    """创建并配置 FastAPI 应用实例。"""
    settings = get_settings()

    app = FastAPI(
        title="文件上传下载服务",
        description="基于 FastAPI 的文件上传、下载、管理 Web 服务",
        version="3.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # ---- 中间件 ----
    app.add_middleware(NoCacheHTMLMiddleware)

    # ---- 静态文件 ----
    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.is_dir():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    # ---- 注册路由 ----
    # 页面路由（/、/login、/register 等）
    app.include_router(pages_router)

    # API 路由（同时支持 /xxx 和 /api/xxx 两种前缀）
    app.include_router(auth_router)
    app.include_router(files_router)
    app.include_router(users_router)
    app.include_router(admin_router)
    app.include_router(logs_router)

    return app


# 全局应用实例（用于 uvicorn 直接启动）
app = create_app()


def main() -> None:
    """主函数：启动服务器。"""
    import uvicorn

    settings = get_settings()
    uvicorn.run(
        "upload_tools.app:app",
        host=settings.host,
        port=settings.port,
        log_level=settings.log_level.lower(),
        reload=False,
    )


if __name__ == "__main__":
    main()