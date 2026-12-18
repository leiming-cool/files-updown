"""应用配置管理。

配置来源优先级（从高到低）：
1. 环境变量（``UPLOAD_TOOLS_*``）
2. 项目根目录下的 ``config.json``（可通过 ``UPLOAD_TOOLS_CONFIG`` 指定路径）
3. 代码内置默认值
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, List

# 项目根目录（upload_tools 包的上一层）
PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_DIR.parent

DEFAULT_CONFIG: Dict[str, Any] = {
    "register": {
        "allow_registration": True,
        "require_invite_code": True,
        "invite_code": "FILE2024",
    },
    "upload": {
        "max_file_size": 100 * 1024 * 1024,  # 100MB
        "allowed_extensions": [],  # 空列表表示不限制
    },
    "system": {
        "max_files_per_user": 1000,
        "session_timeout": 86400,  # 秒
    },
    "storage": {
        "data_dir": "",  # 空表示使用 <项目根>/data
        "upload_dir": "",  # 空表示使用 <项目根>/data/uploads
    },
}


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """递归合并字典，override 覆盖 base。"""
    result = dict(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


@dataclass
class Settings:
    """运行时配置对象。"""

    # 注册设置
    allow_registration: bool = True
    require_invite_code: bool = True
    invite_code: str = "FILE2024"

    # 上传设置
    max_file_size: int = 100 * 1024 * 1024
    allowed_extensions: List[str] = field(default_factory=list)

    # 系统设置
    max_files_per_user: int = 1000
    session_timeout: int = 86400

    # 存储路径
    data_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data")
    upload_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "uploads")
    download_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "data" / "downloads")

    # 服务设置
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "info"

    @classmethod
    def load(cls) -> "Settings":
        """从文件与环境变量加载配置。"""
        raw = _deep_merge(DEFAULT_CONFIG, cls._load_file_config())
        raw = cls._override_from_env(raw)

        storage = raw.get("storage", {})
        data_dir = Path(storage.get("data_dir") or (PROJECT_ROOT / "data"))
        upload_dir = Path(storage.get("upload_dir") or (data_dir / "uploads"))
        download_dir = Path(storage.get("download_dir") or (data_dir / "downloads"))

        return cls(
            allow_registration=raw["register"]["allow_registration"],
            require_invite_code=raw["register"]["require_invite_code"],
            invite_code=raw["register"]["invite_code"],
            max_file_size=raw["upload"]["max_file_size"],
            allowed_extensions=raw["upload"]["allowed_extensions"],
            max_files_per_user=raw["system"]["max_files_per_user"],
            session_timeout=raw["system"]["session_timeout"],
            data_dir=data_dir,
            upload_dir=upload_dir,
            download_dir=download_dir,
        )

    @staticmethod
    def _load_file_config() -> Dict[str, Any]:
        """从 config.json 读取配置（如果存在）。"""
        config_path = os.environ.get("UPLOAD_TOOLS_CONFIG", "")
        if config_path:
            path = Path(config_path)
        else:
            path = PROJECT_ROOT / "config.json"
        if not path.is_file():
            return {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    @staticmethod
    def _override_from_env(raw: Dict[str, Any]) -> Dict[str, Any]:
        """用环境变量覆盖配置（UPLOAD_TOOLS_ 前缀）。"""
        register = raw.setdefault("register", {})
        upload = raw.setdefault("upload", {})
        system = raw.setdefault("system", {})
        storage = raw.setdefault("storage", {})

        env_map = {
            "UPLOAD_TOOLS_ALLOW_REGISTRATION": ("register", "allow_registration", bool),
            "UPLOAD_TOOLS_INVITE_CODE": ("register", "invite_code", str),
            "UPLOAD_TOOLS_MAX_FILE_SIZE": ("upload", "max_file_size", int),
            "UPLOAD_TOOLS_ALLOWED_EXTENSIONS": ("upload", "allowed_extensions", str),
            "UPLOAD_TOOLS_MAX_FILES_PER_USER": ("system", "max_files_per_user", int),
            "UPLOAD_TOOLS_SESSION_TIMEOUT": ("system", "session_timeout", int),
            "UPLOAD_TOOLS_DATA_DIR": ("storage", "data_dir", str),
            "UPLOAD_TOOLS_UPLOAD_DIR": ("storage", "upload_dir", str),
        }

        for env_key, (section, key, caster) in env_map.items():
            value = os.environ.get(env_key)
            if value is not None:
                raw[section][key] = caster(value)

        return raw

    def to_dict(self) -> Dict[str, Any]:
        """导出为字典（用于 API / 调试）。"""
        return asdict(self)

    def ensure_dirs(self) -> None:
        """确保数据目录存在。"""
        for directory in (self.data_dir, self.upload_dir, self.download_dir):
            Path(directory).mkdir(parents=True, exist_ok=True)


settings = Settings.load()


def get_settings() -> Settings:
    """获取当前配置（单例）。"""
    return settings


def reload_settings() -> Settings:
    """重新加载配置（用于测试 / 热更新）。"""
    global settings
    settings = Settings.load()
    return settings