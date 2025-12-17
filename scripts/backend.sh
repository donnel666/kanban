#!/bin/bash
# 启动后端服务

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT/backend"

# 确保data目录存在
mkdir -p data

# 检查并安装依赖
if [ ! -d ".venv" ]; then
    echo "安装后端依赖..."
    uv sync
fi

echo "启动后端服务..."
echo "API文档: http://localhost:8000/docs"
echo "默认管理员: admin / admin123"

uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
