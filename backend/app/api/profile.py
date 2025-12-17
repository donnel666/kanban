"""个人设置API路由"""

from fastapi import APIRouter, File, Path, UploadFile

from app.core.deps import CurrentUser
from app.models.user import User
from app.schemas.response import success
from app.schemas.user import (
    AvatarUploadResponse,
    PasswordChange,
    PasswordVerify,
    ProfileUpdate,
    UserResponse,
)
from app.core.rate_limit import check_password_verify_rate_limit
from app.services import ServiceException, user_service
from app.services.base import BaseService

router = APIRouter(prefix="/api/profile", tags=["个人设置"])


def build_user_payload(user: User) -> dict:
    """构建当前用户返回数据"""
    return UserResponse(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        avatar_url=user.avatar_url,
        created_at=user.created_at,
        updated_at=user.updated_at,
    ).model_dump()


@router.put("", response_model=dict)
async def update_profile(data: ProfileUpdate, current_user: CurrentUser):
    """更新个人资料（用户名和显示名称）"""
    try:
        updated_user = await user_service.update_profile(
            user=current_user,
            username=data.username,
            display_name=data.display_name,
        )
        return success(data=build_user_payload(updated_user), message="更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.put("/password", response_model=dict)
async def change_password(data: PasswordChange, current_user: CurrentUser):
    """修改个人密码"""
    try:
        await user_service.change_password(
            user=current_user,
            old_password=data.old_password,
            new_password=data.new_password,
        )
        return success(message="密码修改成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.post("/avatar", response_model=dict)
async def upload_avatar(
    current_user: CurrentUser,
    file: UploadFile = File(..., description="头像文件（jpg/png，<=2MB）"),
):
    """上传头像"""
    try:
        avatar_url = await user_service.update_avatar(
            user=current_user,
            file=file,
        )
        return success(
            data=AvatarUploadResponse(avatar_url=avatar_url).model_dump(),
            message="头像上传成功",
        )
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.get("/check-username/{username}", response_model=dict)
async def check_username(
    current_user: CurrentUser,
    username: str = Path(..., min_length=3, max_length=50, description="用户名"),
):
    """检查用户名是否可用（排除当前用户）"""
    exists = await user_service.check_username_exists(username, current_user.id)
    return success(data={"available": not exists})


@router.post("/verify-password", response_model=dict)
async def verify_password(data: PasswordVerify, current_user: CurrentUser):
    """验证当前用户密码"""
    await check_password_verify_rate_limit(current_user.id)
    valid = await user_service.verify_user_password(current_user, data.password)
    return success(data={"valid": valid})
