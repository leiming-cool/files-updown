"""安全相关：密码哈希、令牌生成与校验。

密码使用 PBKDF2-HMAC-SHA256（加盐、迭代 260000 次），替代原方案中
不安全的纯 SHA256。为兼容历史数据，仍支持校验旧的 SHA256 哈希。
"""
from __future__ import annotations

import hashlib
import secrets

# PBKDF2 参数
_PBKDF2_ITERATIONS = 260_000
_PBKDF2_HASH = "sha256"
_TOKEN_BYTES = 32


def hash_password(password: str) -> str:
    """生成加盐的 PBKDF2 哈希，格式:: pbkdf2:iterations$salt$hash"""
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac(
        _PBKDF2_HASH, password.encode("utf-8"), bytes.fromhex(salt), _PBKDF2_ITERATIONS
    ).hex()
    return f"pbkdf2:{_PBKDF2_ITERATIONS}${salt}${dk}"


def verify_password(password: str, stored: str) -> bool:
    """校验密码。

    - 新格式 ``pbkdf2:iterations$salt$hash``：用 PBKDF2 校验
    - 旧格式（64 位十六进制）：兼容历史纯 SHA256 数据
    """
    if not stored:
        return False

    if stored.startswith("pbkdf2:"):
        try:
            _, rest = stored.split(":", 1)
            iterations, salt, dk = rest.split("$")
            calc = hashlib.pbkdf2_hmac(
                _PBKDF2_HASH, password.encode("utf-8"), bytes.fromhex(salt), int(iterations)
            ).hex()
            return calc == dk
        except (ValueError, TypeError):
            return False

    # 兼容旧格式：纯 SHA256
    return hashlib.sha256(password.encode("utf-8")).hexdigest() == stored


def generate_token() -> str:
    """生成 URL-safe 随机令牌。"""
    return secrets.token_urlsafe(_TOKEN_BYTES)


def generate_unique_id(prefix: str = "") -> str:
    """生成带前缀的唯一 ID（用于文件记录等）。"""
    if prefix:
        return f"{prefix}_{secrets.token_urlsafe(16)}"
    return secrets.token_urlsafe(_TOKEN_BYTES)