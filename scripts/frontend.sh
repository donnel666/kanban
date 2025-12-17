#!/bin/bash
# 启动前端服务

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT/frontend"

# 检查并安装依赖
if [ ! -d "node_modules" ]; then
    echo "安装前端依赖..."
    pnpm install
fi

echo "启动前端开发服务..."
echo "访问: http://localhost:5173"

pnpm run dev
