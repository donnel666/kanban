"""认证API路由"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Request, status

from app.core.config import settings
from app.core.deps import CurrentUser
from app.core.security import create_access_token, verify_password
from app.models import User, LogModule, LogAction
from app.schemas.auth import LoginRequest, TokenData
from app.schemas.permission import UserPermissionsResponse
from app.schemas.user import UserResponse
from app.services import SystemLogService
from app.services.permission import permission_service

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/login", response_model=dict)
async def login(request: LoginRequest, req: Request):
    """用户登录"""
    # 获取客户端信息（支持代理场景）
    forwarded_for = req.headers.get("x-forwarded-for")
    client_ip = forwarded_for.split(",")[0].strip() if forwarded_for else (req.client.host if req.client else None)
    user_agent = req.headers.get("user-agent")

    # 查找用户
    user = await User.get_or_none(username=request.username)

    # 验证用户存在和密码正确
    if user is None or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户名或密码错误",
        )

    # 检查用户是否启用
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="账户已禁用",
        )

    # 生成Token
    expire_minutes = (
        settings.ACCESS_TOKEN_REMEMBER_MINUTES
        if request.remember_me
        else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    expires_delta = timedelta(minutes=expire_minutes)
    expires_at = datetime.now(timezone.utc) + expires_delta
    access_token = create_access_token(
        data={"sub": str(user.id)}, expires_delta=expires_delta
    )
    token_data = TokenData(access_token=access_token, expires_at=expires_at)

    # 记录登录日志
    await SystemLogService.log(
        module=LogModule.USER,
        action=LogAction.LOGIN,
        description=f"用户 {user.display_name} 登录系统，IP: {client_ip or '未知'}",
        operator=user,
    )

    return {
        "code": 0,
        "message": "登录成功",
        "data": token_data.model_dump(),
    }


@router.get("/me", response_model=dict)
async def get_current_user_info(current_user: CurrentUser):
    """获取当前用户信息"""
    user_response = UserResponse(
        id=current_user.id,
        username=current_user.username,
        display_name=current_user.display_name,
        role=current_user.role,
        is_active=current_user.is_active,
        avatar_url=current_user.avatar_url,
        created_at=current_user.created_at,
        updated_at=current_user.updated_at,
    )

    return {
        "code": 0,
        "message": "ok",
        "data": user_response.model_dump(),
    }


@router.get("/permissions", response_model=dict)
async def get_user_permissions(current_user: CurrentUser):
    """获取当前用户的权限数据"""
    permissions = await permission_service.get_user_permissions(current_user.id)

    return {
        "code": 0,
        "message": "ok",
        "data": permissions,
    }
