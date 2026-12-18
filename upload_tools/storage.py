"""基于 JSON 文件的轻量级数据存储。

提供三个仓储（Repository）：
- ``UserRepo``     用户账户
- ``FileRepo``     文件元数据
- ``SessionRepo``  会话令牌

所有仓储都以 ``data_dir`` 下的 JSON 文件为后端，通过文件锁 + 原子写入
保证并发安全。如需替换为数据库，只要保持这些接口不变即可。
"""
from __future__ import annotations

import json
import os
import tempfile
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from .config import get_settings


class JsonStore:
    """线程安全的 JSON 文件存储基类。"""

    def __init__(self, filename: str):
        self._path = Path(get_settings().data_dir) / filename
        self._lock = threading.RLock()
        self._path.parent.mkdir(parents=True, exist_ok=True)

    def _read(self) -> Dict[str, Any]:
        if not self._path.is_file():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _write(self, data: Dict[str, Any]) -> None:
        """原子写入：先写临时文件再替换，避免半写状态。"""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(
            dir=str(self._path.parent), prefix=".tmp_", suffix=".json"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_path, self._path)
        except Exception:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            raise

    def all(self) -> Dict[str, Any]:
        with self._lock:
            return self._read()


class UserRepo(JsonStore):
    """用户账户仓储。"""

    def __init__(self):
        super().__init__("users.json")

    def list_all(self) -> List[Dict[str, Any]]:
        return list(self._read().values())

    def get(self, username: str) -> Optional[Dict[str, Any]]:
        return self._read().get(username)

    def put(self, username: str, data: Dict[str, Any]) -> None:
        with self._lock:
            users = self._read()
            users[username] = data
            self._write(users)

    def delete(self, username: str) -> bool:
        with self._lock:
            users = self._read()
            if username not in users:
                return False
            del users[username]
            self._write(users)
            return True

    def set_password(self, username: str, hashed: str) -> bool:
        with self._lock:
            users = self._read()
            if username not in users:
                return False
            users[username]["password"] = hashed
            self._write(users)
            return True

    def is_active(self, username: str) -> bool:
        user = self.get(username)
        if user is None:
            return False
        return user.get("is_active", True)


class FileRepo(JsonStore):
    """文件元数据仓储。"""

    def __init__(self):
        super().__init__("files.json")

    def list_all(self) -> List[Dict[str, Any]]:
        return list(self._read().values())

    def get(self, file_id: str) -> Optional[Dict[str, Any]]:
        return self._read().get(file_id)

    def put(self, file_id: str, data: Dict[str, Any]) -> None:
        with self._lock:
            files = self._read()
            files[file_id] = data
            self._write(files)

    def delete(self, file_id: str) -> bool:
        with self._lock:
            files = self._read()
            if file_id not in files:
                return False
            del files[file_id]
            self._write(files)
            return True

    def list_by_user(self, username: str) -> List[Dict[str, Any]]:
        return [
            record
            for record in self._read().values()
            if record.get("uploaded_by") == username
        ]


class SessionRepo(JsonStore):
    """会话令牌仓储（token -> username）。"""

    def __init__(self):
        super().__init__("sessions.json")

    def get(self, token: str) -> Optional[str]:
        return self._read().get(token)

    def put(self, token: str, username: str) -> None:
        with self._lock:
            sessions = self._read()
            sessions[token] = username
            self._write(sessions)

    def delete(self, token: str) -> None:
        with self._lock:
            sessions = self._read()
            if token in sessions:
                del sessions[token]
                self._write(sessions)

    def delete_user_sessions(self, username: str) -> int:
        """删除该用户的所有会话，返回删除数量。"""
        with self._lock:
            sessions = self._read()
            to_delete = [k for k, v in sessions.items() if v == username]
            for k in to_delete:
                del sessions[k]
            if to_delete:
                self._write(sessions)
            return len(to_delete)

    def list_all(self) -> Dict[str, str]:
        return self._read()


# ---- 单例 ----
_user_repo = UserRepo()
_file_repo = FileRepo()
_session_repo = SessionRepo()


def get_user_repo() -> UserRepo:
    return _user_repo


def get_file_repo() -> FileRepo:
    return _file_repo


def get_session_repo() -> SessionRepo:
    return _session_repo