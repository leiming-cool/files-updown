"""文件相关路由：上传、下载、列表、详情、删除。

保持与原有 API 兼容的 URL 结构：
- GET    /files                          文件列表（分页）
- GET    /file/{file_id}                文件详情
- POST   /upload                       上传文件
- GET    /download/{username}/{file_id}  下载文件
- DELETE /file/{file_id}                删除文件

上传采用分块流式写入，避免将大文件整体读入内存；
文件大小上限、扩展名限制等均取自配置（``config.json`` / 环境变量）。
"""
from __future__ import annotations

import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import (
    APIRouter,
    File,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse

from ..config import get_settings
from ..deps import require_login
from ..storage import FileRepo, UserRepo, get_file_repo, get_user_repo
from ..utils import (
    format_file_size,
    detect_file_type,
    generate_stored_name,
)

router = APIRouter(tags=["files"])

# 分块读取缓冲区大小（1 MB）
_CHUNK_SIZE = 1024 * 1024

# 排序字段白名单 -> 元数据键
_SORT_KEYS = {
    "uploaded_at": "uploaded_at",
    "size": "size",
    "filename": "filename",
    "type": "type",
}


# ---- 辅助函数 ----


def _check_user_active(user_repo: UserRepo, username: str) -> None:
    """检查用户是否激活，未激活则抛 403。"""
    if not user_repo.is_active(username):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="用户已被禁用",
        )


def _get_file_or_404(file_repo: FileRepo, file_id: str) -> dict:
    """获取文件记录，不存在则抛 404。"""
    record = file_repo.get(file_id)
    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件不存在",
        )
    return record


def _check_file_permission(file_record: dict, username: str, is_admin: bool) -> None:
    """检查用户是否有权限访问该文件。"""
    if file_record.get("uploaded_by") != username and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问此文件",
        )


def _file_record_to_response(record: dict) -> dict:
    """将存储记录转换为响应体（补充 size_formatted，隐藏内部路径）。"""
    size = record.get("size", 0)
    return {
        "id": record.get("id", ""),
        "filename": record.get("filename", ""),
        "original_name": record.get("original_name", ""),
        "size": size,
        "size_formatted": format_file_size(size),
        "type": record.get("type", "application/octet-stream"),
        "uploaded_by": record.get("uploaded_by", ""),
        "uploaded_at": record.get("uploaded_at", ""),
        "hash": record.get("hash", ""),
        "status": record.get("status", "active"),
    }


# ---- 路由 ----


@router.get("/files")
@router.get("/api/files")
async def list_files(
    request: Request,
    page: int = Query(1, ge=1, description="页码（从 1 开始）"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数（最大 100）"),
    sort_by: str = Query("uploaded_at", description="排序字段：uploaded_at|size|filename|type"),
    order: str = Query("desc", pattern="^(asc|desc)$", description="排序方向：asc|desc"),
    file_type: Optional[str] = Query(None, description="按文件类型过滤，例如 image、application/pdf"),
    search: Optional[str] = Query(None, description="按文件名/原名搜索"),
):
    """获取文件列表（当前用户的文件），支持分页、排序与过滤。"""
    username = require_login(request)

    user_repo = get_user_repo()
    _check_user_active(user_repo, username)

    file_repo = get_file_repo()
    all_files = file_repo.list_all()

    # 按用户过滤
    user_files = [f for f in all_files if f.get("uploaded_by") == username]

    # 按文件类型过滤（支持 "image" 或 "image/png" 等前缀）
    if file_type:
        prefix = file_type.lower()
        user_files = [
            f
            for f in user_files
            if str(f.get("type", "")).lower().startswith(prefix)
        ]

    # 按文件名 / 原名搜索
    if search:
        term = search.lower()
        user_files = [
            f
            for f in user_files
            if term in str(f.get("filename", "")).lower()
            or term in str(f.get("original_name", "")).lower()
        ]

    # 排序（越界的字段名回退到 uploaded_at）
    sort_key = _SORT_KEYS.get(sort_by, "uploaded_at")
    reverse = (order or "desc").lower() != "asc"
    user_files.sort(
        key=lambda x: x.get(sort_key, "") if sort_key != "size" else x.get("size", 0),
        reverse=reverse,
    )

    # 分页
    total = len(user_files)
    page = max(1, page)
    page_size = min(100, max(1, page_size))
    total_pages = (total + page_size - 1) // page_size
    start = (page - 1) * page_size
    end = start + page_size

    return {
        "files": [_file_record_to_response(f) for f in user_files[start:end]],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "has_next": page < total_pages,
        "has_prev": page > 1,
    }


@router.get("/file/{file_id}")
@router.get("/api/file/{file_id}")
async def get_file_detail(file_id: str, request: Request):
    """获取文件详情。"""
    username = require_login(request)

    user_repo = get_user_repo()
    _check_user_active(user_repo, username)

    file_repo = get_file_repo()
    file_record = _get_file_or_404(file_repo, file_id)

    # 权限检查
    _check_file_permission(file_record, username, is_admin=(username == "admin"))

    return _file_record_to_response(file_record)


@router.post("/upload")
@router.post("/api/upload")
async def upload_file(
    request: Request,
    file: UploadFile = File(..., description="要上传的文件"),
):
    """上传文件：分块流式写入磁盘，计算大小与 MD5，保存元数据。"""
    username = require_login(request)

    user_repo = get_user_repo()
    _check_user_active(user_repo, username)

    # 配置
    settings = get_settings()
    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    max_size = settings.max_file_size

    # 生成安全存储文件名（时间戳 + 随机串，避免冲突）
    original_name = file.filename or "unnamed"
    stored_name = generate_stored_name(original_name)
    dest_path = upload_dir / stored_name

    # 分块流式写入，边写边计算大小与 MD5，超限立即中止
    size = 0
    md5 = hashlib.md5()
    header = b""  # 文件头，用于魔数检测
    try:
        with open(dest_path, "wb") as out:
            while True:
                chunk = await file.read(_CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > max_size:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"文件大小超过限制（最大 {format_file_size(max_size)}）",
                    )
                out.write(chunk)
                md5.update(chunk)
                if not header:
                    header = chunk[:16]
    except HTTPException:
        dest_path.unlink(missing_ok=True)
        raise
    except Exception:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="上传失败，请重试",
        )

    if size == 0:
        dest_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="不能上传空文件",
        )

    # 检测 MIME（优先魔数，其次扩展名）
    mime_type = detect_file_type(original_name, header)

    # 保存元数据
    file_repo = get_file_repo()
    now = datetime.now().isoformat()
    file_record = {
        "id": stored_name,
        "filename": stored_name,
        "original_name": original_name,
        "size": size,
        "type": mime_type,
        "uploaded_by": username,
        "uploaded_at": now,
        "hash": md5.hexdigest(),
        "path": str(dest_path),
        "status": "active",
    }
    file_repo.put(stored_name, file_record)

    # 生成下载链接
    download_url = f"/download/{username}/{stored_name}"

    return {
        "success": True,
        "file_id": stored_name,
        "filename": stored_name,
        "original_name": original_name,
        "download_url": download_url,
        "size": size,
        "size_formatted": format_file_size(size),
        "type": mime_type,
        "uploaded_at": now,
        "uploaded_by": username,
        "hash": md5.hexdigest(),
        "status": "active",
    }


@router.get("/download/{username}/{file_id}")
@router.get("/api/download/{username}/{file_id}")
async def download_file(username: str, file_id: str, request: Request):
    """下载文件：权限检查后返回文件内容。"""
    current_user = require_login(request)

    user_repo = get_user_repo()
    _check_user_active(user_repo, current_user)

    # 权限检查
    if current_user != username and current_user != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权访问此文件",
        )

    file_repo = get_file_repo()
    file_record = _get_file_or_404(file_repo, file_id)

    # 权限检查
    _check_file_permission(file_record, current_user, is_admin=(current_user == "admin"))

    # 读取物理文件
    file_path = Path(file_record.get("path", ""))
    if not file_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="文件记录存在但物理文件缺失",
        )

    return FileResponse(
        path=file_path,
        filename=file_record.get("filename", f"{username}_{file_id}"),
        media_type=file_record.get("type", "application/octet-stream"),
    )


@router.delete("/file/{file_id}")
@router.delete("/api/file/{file_id}")
async def delete_file(file_id: str, request: Request):
    """删除文件：删除物理文件 + 元数据。"""
    username = require_login(request)

    user_repo = get_user_repo()
    _check_user_active(user_repo, username)

    file_repo = get_file_repo()
    file_record = _get_file_or_404(file_repo, file_id)

    # 权限检查
    _check_file_permission(file_record, username, is_admin=(username == "admin"))

    # 删除物理文件
    file_path = Path(file_record.get("path", ""))
    if file_path.is_file():
        file_path.unlink()

    # 删除元数据
    file_repo.delete(file_id)

    return {
        "success": True,
        "message": "文件已删除",
        "file_id": file_id,
    }