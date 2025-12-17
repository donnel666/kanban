#!/bin/bash
# Docker 镜像构建脚本

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

cd "$PROJECT_ROOT"

# 镜像名称
IMAGE_NAME="kanban"

# 获取版本号：优先使用参数，其次使用 git tag，最后使用 git commit hash
if [ -n "$1" ]; then
    VERSION="$1"
elif git describe --tags --exact-match 2>/dev/null; then
    VERSION=$(git describe --tags --exact-match 2>/dev/null)
elif git describe --tags 2>/dev/null; then
    VERSION=$(git describe --tags 2>/dev/null)
else
    VERSION=$(git rev-parse --short HEAD 2>/dev/null || echo "dev")
fi

echo "开始构建 Docker 镜像..."
echo "镜像名称: ${IMAGE_NAME}"
echo "版本标签: ${VERSION}"

# 构建镜像并打上版本标签
docker build -t "${IMAGE_NAME}:${VERSION}" .

# 同时打上 latest 标签
docker tag "${IMAGE_NAME}:${VERSION}" "${IMAGE_NAME}:latest"

# 导出镜像为 tar 文件
TAR_FILE="${PROJECT_ROOT}/kanban.docker.tar"
echo "导出镜像到 ${TAR_FILE}..."
docker save -o "${TAR_FILE}" "${IMAGE_NAME}:${VERSION}" "${IMAGE_NAME}:latest"

echo ""
echo "构建完成！"
echo "镜像标签："
echo "  - ${IMAGE_NAME}:${VERSION}"
echo "  - ${IMAGE_NAME}:latest"
echo ""
echo "导出文件："
echo "  - ${TAR_FILE}"
echo ""
echo "导入镜像："
echo "  docker load -i kanban.docker.tar"
echo ""
echo "运行方式："
echo "  docker-compose up -d"
echo ""
echo "或者直接运行："
echo "  docker run -d -p 8000:8000 -v kanban-data:/app/data ${IMAGE_NAME}:latest"
