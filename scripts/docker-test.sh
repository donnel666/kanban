#!/bin/bash
# Docker 构建和运行测试脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

IMAGE_NAME="kanban"
CONTAINER_NAME="kanban-test"

echo "=== Docker 构建测试 ==="

# 清理旧容器
echo "清理旧测试容器..."
docker rm -f "$CONTAINER_NAME" 2>/dev/null || true

# 构建镜像
echo "构建镜像..."
docker build -t "${IMAGE_NAME}:test" .

echo ""
echo "=== Docker 运行测试 ==="

# 启动容器
echo "启动测试容器..."
docker run -d \
    --name "$CONTAINER_NAME" \
    -p 8000:8000 \
    -e SECRET_KEY=test-secret-key-for-testing \
    "${IMAGE_NAME}:test"

# 等待服务启动
echo "等待服务启动..."
sleep 5

# 测试健康检查接口
echo "测试健康检查接口..."
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/api/health)

if [ "$HTTP_CODE" = "200" ]; then
    echo "健康检查通过 (HTTP $HTTP_CODE)"
else
    echo "健康检查失败 (HTTP $HTTP_CODE)"
    echo "容器日志："
    docker logs "$CONTAINER_NAME"
    docker rm -f "$CONTAINER_NAME"
    exit 1
fi

# 测试前端页面
echo "测试前端页面..."
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/)

if [ "$HTTP_CODE" = "200" ]; then
    echo "前端页面测试通过 (HTTP $HTTP_CODE)"
else
    echo "前端页面测试失败 (HTTP $HTTP_CODE)"
fi

echo ""
echo "=== 测试完成 ==="
echo "容器名称: $CONTAINER_NAME"
echo "访问地址: http://localhost:8000"
echo ""
echo "停止容器: docker rm -f $CONTAINER_NAME"
