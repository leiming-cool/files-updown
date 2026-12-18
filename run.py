#!/usr/bin/env python3
"""文件上传下载服务 - 启动入口。

使用方法::

    python run.py                 # 默认 0.0.0.0:8000
    python run.py --host 127.0.0.1 --port 9000
    python run.py --reload        # 开发模式（自动重载）
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

# 确保可以导入 upload_tools 包
sys.path.insert(0, str(Path(__file__).resolve().parent))


def main() -> None:
    parser = argparse.ArgumentParser(description="文件上传下载服务")
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="监听地址（默认 0.0.0.0，即所有网卡）",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="监听端口（默认 8000）",
    )
    parser.add_argument(
        "--reload",
        action="store_true",
        help="启用热重载（开发模式）",
    )
    parser.add_argument(
        "--log-level",
        default="info",
        choices=["critical", "error", "warning", "info", "debug", "trace"],
        help="日志级别（默认 info）",
    )

    args = parser.parse_args()

    import uvicorn

    uvicorn.run(
        "upload_tools.app:app",
        host=args.host,
        port=args.port,
        log_level=args.log_level,
        reload=args.reload,
    )


if __name__ == "__main__":
    main()