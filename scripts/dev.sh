#!/bin/bash
# 开发环境一键启动脚本

set -e

# 获取脚本所在目录的父目录（项目根目录）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # 无颜色

echo -e "${GREEN}=== Kanban 开发环境启动 ===${NC}"

# 检查后端依赖
echo -e "${YELLOW}检查后端依赖...${NC}"
cd "$PROJECT_ROOT/backend"
if [ ! -d ".venv" ]; then
    echo -e "${YELLOW}安装后端依赖...${NC}"
    uv sync
fi

# 确保data目录存在
mkdir -p "$PROJECT_ROOT/backend/data"

# 检查前端依赖
echo -e "${YELLOW}检查前端依赖...${NC}"
cd "$PROJECT_ROOT/frontend"
if [ ! -d "node_modules" ]; then
    echo -e "${YELLOW}安装前端依赖...${NC}"
    pnpm install
fi

# 启动后端
echo -e "${GREEN}启动后端服务 (端口 8000)...${NC}"
cd "$PROJECT_ROOT/backend"
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

# 等待后端启动
sleep 3

# 启动前端
echo -e "${GREEN}启动前端服务 (端口 5173)...${NC}"
cd "$PROJECT_ROOT/frontend"
pnpm run dev &
FRONTEND_PID=$!

echo -e "${GREEN}=== 服务已启动 ===${NC}"
echo -e "后端: http://localhost:8000"
echo -e "前端: http://localhost:5173"
echo -e "API文档: http://localhost:8000/docs"
echo -e ""
echo -e "${YELLOW}首次使用请访问前端完成系统激活，设置管理员账号${NC}"
echo -e ""
echo -e "按 Ctrl+C 停止所有服务"

# 捕获退出信号，停止所有子进程
cleanup() {
    echo -e "\n${RED}停止服务...${NC}"
    kill $BACKEND_PID 2>/dev/null || true
    kill $FRONTEND_PID 2>/dev/null || true
    exit 0
}

trap cleanup SIGINT SIGTERM

# 等待子进程
wait
