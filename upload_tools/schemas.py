"""Pydantic 数据模型（请求 / 响应体）。

仅定义当前 API 实际使用的响应模型。请求体通过 ``utils.read_request_data``
从表单 / JSON 中解析，因此此处不再重复定义请求模型。
"""
from __future__ import annotations

from pydantic import BaseModel


class TokenResponse(BaseModel):
    """登录成功后签发的令牌响应。"""

    access_token: str
    token_type: str = "bearer"
    username: str


class MessageResponse(BaseModel):
    """通用消息响应（用于注册、登出、密码修改等操作）。"""

    message: str