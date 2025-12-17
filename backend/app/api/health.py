"""健康检查端点"""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["健康检查"])


@router.get("/health")
async def health_check():
    """健康检查端点，用于验证服务运行状态"""
    return {
        "code": 0,
        "message": "成功",
        "data": {
            "status": "healthy",
            "service": "kanban-api"
        }
    }
