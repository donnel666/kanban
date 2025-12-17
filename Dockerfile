# 阶段1：前端构建
FROM node:22-alpine AS frontend-builder

WORKDIR /app/frontend

# 安装 pnpm
RUN corepack enable && corepack prepare pnpm@latest --activate

# 复制前端依赖文件
COPY frontend/package.json frontend/pnpm-lock.yaml ./

# 安装依赖
RUN pnpm install --frozen-lockfile

# 复制前端源代码
COPY frontend/ ./

# 构建前端
RUN pnpm build

# 阶段2：后端运行环境
FROM python:3.13-slim AS runtime

WORKDIR /app

# 安装 uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# 复制后端依赖文件
COPY backend/pyproject.toml backend/uv.lock ./

# 创建虚拟环境并安装依赖（构建时完成，不在运行时下载）
RUN uv venv /app/.venv && \
    . /app/.venv/bin/activate && \
    uv sync --frozen --no-dev

# 复制后端源代码
COPY backend/app ./app

# 从前端构建阶段复制静态文件
COPY --from=frontend-builder /app/frontend/dist ./static/frontend

# 创建数据目录
RUN mkdir -p /app/data

# 设置环境变量
ENV ENV=production
ENV HOST=0.0.0.0
ENV PORT=8000
ENV PATH="/app/.venv/bin:$PATH"

# 暴露端口
EXPOSE 8000

# 启动命令（直接使用虚拟环境中的 uvicorn）
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
