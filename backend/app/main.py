"""FastAPI 应用入口"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from tortoise import Tortoise

from app.api.auth import router as auth_router
from app.api.boards import router as boards_router
from app.api.comments import router as comments_router
from app.api.health import router as health_router
from app.api.profile import router as profile_router
from app.api.system import router as system_router
from app.api.tasks import items_router, router as tasks_router
from app.api.teams import router as teams_router
from app.api.users import router as users_router
from app.api.images import task_images_router, images_router
from app.api.attachments import comment_attachments_router, attachments_router
from app.api.trash import router as trash_router, team_router as team_trash_router
from app.core.config import STATIC_DIR, TORTOISE_ORM, settings
from app.core.exceptions import register_exception_handlers
from app.services.permission import permission_service

# API 标签元数据
tags_metadata = [
    {
        "name": "健康检查",
        "description": "API 健康状态检查接口",
    },
    {
        "name": "系统管理",
        "description": "系统级别操作，如系统激活、初始化等",
    },
    {
        "name": "认证",
        "description": "用户认证相关操作，包括登录、获取当前用户信息",
    },
    {
        "name": "个人设置",
        "description": "当前用户的资料、密码、头像管理",
    },
    {
        "name": "用户管理",
        "description": "用户账户管理操作（仅管理员），包括创建、编辑、禁用用户",
    },
    {
        "name": "团队管理",
        "description": "团队和成员管理操作，包括创建团队、添加成员、修改角色等",
    },
    {
        "name": "看板管理",
        "description": "看板和列表管理操作，包括创建看板、管理列表（泳道）",
    },
    {
        "name": "任务管理",
        "description": "任务CRUD和排序操作，包括创建任务、更新状态、移动任务",
    },
    {
        "name": "子任务管理",
        "description": "任务清单项（子任务）管理，支持添加、完成、删除子任务",
    },
    {
        "name": "评论管理",
        "description": "任务评论功能，支持添加和查看评论",
    },
    {
        "name": "任务图片",
        "description": "任务描述中的图片上传和获取",
    },
    {
        "name": "评论附件",
        "description": "评论附件上传、下载和删除",
    },
    {
        "name": "回收站",
        "description": "已删除项目的恢复和永久删除",
    },
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化数据库
    await Tortoise.init(config=TORTOISE_ORM)
    await Tortoise.generate_schemas()
    # 初始化权限服务
    await permission_service.init()
    yield
    # 关闭时断开数据库连接
    await Tortoise.close_connections()


# 创建 FastAPI 应用实例
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
## 企业级任务看板系统 API

### 功能特性
- **团队协作**：支持多团队、多成员的协作管理
- **看板管理**：灵活的看板和泳道（列表）配置
- **任务追踪**：完整的任务生命周期管理
- **权限控制**：基于角色的访问控制（管理员/成员）

### 认证方式
使用 JWT Bearer Token 认证，请在请求头中添加：
```
Authorization: Bearer <token>
```

### 错误码说明
- `400` - 请求参数错误
- `401` - 未认证或Token过期
- `403` - 权限不足
- `404` - 资源不存在
- `409` - 资源冲突
- `500` - 服务器内部错误
""",
    openapi_tags=tags_metadata,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# 配置 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 挂载静态文件
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

# 注册异常处理器
register_exception_handlers(app)

# 注册路由
app.include_router(health_router)
app.include_router(system_router)
app.include_router(auth_router)
app.include_router(profile_router)
app.include_router(teams_router)
app.include_router(users_router)
app.include_router(boards_router)
app.include_router(tasks_router)
app.include_router(items_router)
app.include_router(comments_router)
app.include_router(task_images_router)
app.include_router(images_router)
app.include_router(comment_attachments_router)
app.include_router(attachments_router)
app.include_router(trash_router)
app.include_router(team_trash_router)

# 前端静态文件目录（Docker 生产环境使用）
FRONTEND_DIR = STATIC_DIR / "frontend"

# 如果前端目录存在，挂载前端静态文件并添加 SPA 路由
if FRONTEND_DIR.exists():
    # 挂载前端静态资源（js、css、图片等）
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIR / "assets"),
        name="frontend-assets",
    )

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        """服务前端 SPA 应用，所有未匹配的路由返回 index.html"""
        # 检查是否是静态文件请求
        file_path = FRONTEND_DIR / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        # 其他请求返回 index.html（Vue Router history 模式）
        return FileResponse(FRONTEND_DIR / "index.html")
