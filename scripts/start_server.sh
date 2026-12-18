#!/bin/bash
# 文件上传下载服务 - 启动脚本
# 用法: ./scripts/start_server.sh [端口]

set -e

# 获取脚本所在目录的上一级（项目根目录）
PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

# 默认端口
PORT="${1:-8000}"

echo "=========================================="
echo "  文件上传下载服务"
echo "=========================================="
echo ""
echo "项目目录: $PROJECT_ROOT"
echo "监听端口: $PORT"
echo ""

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 python3"
    exit 1
fi

# 检查依赖
if ! python3 -c "import fastapi" 2>/dev/null; then
    echo "提示: 正在安装依赖..."
    pip3 install -r requirements.txt
fi

# 启动服务器
echo "正在启动服务器..."
echo ""
exec python3 run.py --host 0.0.0.0 --port "$PORT"