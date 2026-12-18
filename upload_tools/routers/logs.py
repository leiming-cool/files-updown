"""日志相关路由：查看服务器日志。

日志文件位于数据目录下（``<data_dir>/server.log``），由应用启动时
配置的日志处理器写入（见 ``app.py`` 的 ``_setup_logging``）。
"""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Request

from ..config import get_settings
from ..deps import require_login

router = APIRouter(tags=["logs"])

# 最多返回的日志行数
_MAX_LINES = 100


def _log_file() -> Path:
    """日志文件路径（与 app.py 中写入的路径一致）。"""
    return Path(get_settings().data_dir) / "server.log"


@router.get("/logs")
@router.get("/api/logs")
async def get_logs(request: Request, limit: int = 100):
    """获取服务器日志（默认最近 100 行）。"""
    require_login(request)

    log_file = _log_file()
    if not log_file.is_file():
        return {"logs": [], "total": 0, "max_lines": _MAX_LINES}

    try:
        content = log_file.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return {"logs": [], "total": 0, "error": f"读取日志失败: {exc}"}

    lines = content.splitlines()
    # 默认取最后 limit 行，可通过 ?limit= 调整
    line_limit = max(1, min(limit, 1000))
    return {"logs": lines[-line_limit:], "total": len(lines)}