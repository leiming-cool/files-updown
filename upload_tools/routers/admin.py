"""管理员路由：系统级管理操作。

当前提供：管理员重置任意用户密码（不验证旧密码，但需管理员身份）。
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request, status

from ..deps import require_admin
from ..storage import get_user_repo, get_session_repo
from ..security import hash_password
from ..utils import read_request_data

router = APIRouter(tags=["admin"])


@router.post("/admin/reset")
@router.post("/api/admin/reset")
async def admin_reset_password(request: Request):
    """管理员重置其他用户密码（管理员身份，无需旧密码）。"""
    require_admin(request)

    data = await read_request_data(request)
    target_username = str(data.get("username") or "").strip()
    new_password = str(data.get("new_password") or "").strip()

    if not target_username or not new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="用户名和新密码不能为空",
        )

    user_repo = get_user_repo()
    if not user_repo.get(target_username):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="用户不存在",
        )

    user_repo.set_password(target_username, hash_password(new_password))

    # 强制该用户所有会话失效
    get_session_repo().delete_user_sessions(target_username)

    return {
        "success": True,
        "message": f"用户 {target_username} 的密码已重置",
    }