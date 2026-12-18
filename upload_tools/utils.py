"""通用工具函数：请求体解析、文件大小格式化、文件类型检测、安全文件名。"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from fastapi import Request


async def read_request_data(request: Request) -> Dict[str, Any]:
    """读取请求体，同时兼容 ``application/x-www-form-urlencoded``、
    ``multipart/form-data`` 与 ``application/json`` 三种提交方式。

    表单提交时所有值均为字符串；JSON 提交时保留原始类型。
    """
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        try:
            data = await request.json()
        except (json.JSONDecodeError, Exception):
            return {}
        return data if isinstance(data, dict) else {}

    # 表单 / multipart：取每个字段的首个值（标准表单均为标量）
    try:
        form = await request.form()
        return {key: form.getlist(key)[0] for key in form.keys() if form.getlist(key)}
    except Exception:
        return {}


def public_user(user: Dict[str, Any]) -> Dict[str, Any]:
    """将存储用户记录转换为公开响应。

    只保留对外可见字段，绝不返回 ``password`` 等敏感字段。
    """
    return {
        "username": user.get("username", ""),
        "full_name": user.get("full_name", ""),
        "email": user.get("email", ""),
        "is_active": user.get("is_active", True),
        "created_at": user.get("created_at"),
    }

# 魔数 -> MIME 类型
_MAGIC_BYTES = {
    b"\x89PNG": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
    b"GIF87a": "image/gif",
    b"GIF89a": "image/gif",
    b"%PDF": "application/pdf",
    b"PK\x03\x04": "application/zip",
    b"\x1f\x8b": "application/gzip",
    b"Rar!": "application/x-rar",
    b"7z\xbc\xaf": "application/x-7z-compressed",
}

# 扩展名 -> MIME 类型
_EXTENSION_MAP = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xls": "application/vnd.ms-excel",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".ppt": "application/vnd.ms-powerpoint",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".txt": "text/plain",
    ".csv": "text/csv",
    ".json": "application/json",
    ".xml": "application/xml",
    ".html": "text/html",
    ".css": "text/css",
    ".js": "application/javascript",
    ".py": "text/x-python",
    ".java": "text/x-java",
    ".c": "text/x-c",
    ".cpp": "text/x-c++",
    ".h": "text/x-c",
    ".sh": "application/x-sh",
    ".yaml": "application/x-yaml",
    ".yml": "application/x-yaml",
    ".md": "text/markdown",
    ".zip": "application/zip",
    ".rar": "application/x-rar",
    ".7z": "application/x-7z-compressed",
    ".tar": "application/x-tar",
    ".gz": "application/gzip",
    ".exe": "application/x-msdos-program",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".mp4": "video/mp4",
    ".avi": "video/x-msvideo",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
}

_DEFAULT_MIME = "application/octet-stream"


def format_file_size(size: int) -> str:
    """将字节数格式化为人类可读字符串。"""
    if size == 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB"]
    i = 0
    size_f = float(size)
    while size_f >= 1024 and i < len(units) - 1:
        size_f /= 1024
        i += 1
    return f"{size_f:.2f} {units[i]}"


def detect_file_type(filename: str, content: bytes) -> str:
    """检测文件类型：优先魔数，其次扩展名。"""
    # 先按魔数检测（读取头部几个字节）
    if content:
        header = content[:16]
        for magic, mime in _MAGIC_BYTES.items():
            if header.startswith(magic):
                return mime

    # 再按扩展名检测
    ext = Path(filename).suffix.lower() if filename else ""
    return _EXTENSION_MAP.get(ext, _DEFAULT_MIME)


def sanitize_filename(filename: str) -> str:
    """清理文件名，移除路径分隔符和危险字符。"""
    if not filename:
        return "unnamed"
    # 移除路径分隔符
    name = filename.replace("/", "_").replace("\\", "_")
    # 移除危险字符
    name = re.sub(r'[<>:"|?*\x00-\x1f]', "", name)
    # 移除前导点（隐藏文件）
    name = name.lstrip(".")
    # 限制长度
    if len(name) > 255:
        name = name[:255]
    return name or "unnamed"


def generate_stored_name(original_name: str) -> str:
    """生成安全存储文件名：清理后的原名 + 时间戳 + 随机串。

    时间戳保证可读性与可排序性，随机串保证同一秒内同名文件不冲突。
    扩展名（含点）始终保留，避免 ``test.txt`` 被存成 ``..._txt``。
    """
    # 仅取路径的最后一部分作为文件名，杜绝路径穿越
    name = Path(original_name).name if original_name else "file"
    cleaned = sanitize_filename(name)
    # 用 Path 拆分主名与扩展名（扩展名自带点，如 ``.txt``）
    path = Path(cleaned)
    stem, ext = path.stem, path.suffix.lower()
    if not stem:  # 无有效主名（如纯扩展名）
        stem = "file"
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique = generate_unique_prefix(6)
    return f"{stem}_{stamp}_{unique}{ext}"


def generate_unique_prefix(n: int = 8) -> str:
    """生成 n 位随机十六进制前缀。"""
    import secrets

    return secrets.token_hex(n // 2)