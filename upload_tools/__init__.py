"""upload_tools - 文件上传下载服务。

一个基于 FastAPI 的文件上传、下载、管理 Web 服务。
"""
from __future__ import annotations

__version__ = "3.0.0"
__author__ = "files-updown contributors"
__license__ = "Apache-2.0"

from .app import create_app, app  # noqa: F401

__all__ = ["create_app", "app", "__version__"]