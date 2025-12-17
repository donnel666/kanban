"""用户管理API路由"""

from fastapi import APIRouter, Path, Query

from app.core.config import settings
from app.core.deps import CurrentUser, SystemAdminDep
from app.models import User
from app.schemas.response import success
from app.schemas.user import (
    PaginationMeta,
    UserCreate,
    UserPasswordReset,
    UserResponse,
    UserStatusUpdate,
    UserUpdate,
)
from app.services import ServiceException, user_service
from app.services.base import BaseService

router = APIRouter(prefix="/api/users", tags=["用户管理"])


def build_user_response(user: User) -> dict:
    """构建用户响应数据"""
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


# ==================== 用户搜索（通用功能） ====================


@router.get("/search", response_model=dict)
async def search_users(
    current_user: CurrentUser,
    q: str = Query("", description="搜索关键词"),
    limit: int = Query(None, ge=1, le=50, description="返回数量限制"),
):
    """搜索用户（按用户名或显示名称模糊匹配，需要认证）"""
    search_limit = limit or settings.USER_SEARCH_LIMIT
    users = await user_service.search_users(
        keyword=q,
        current_user_id=current_user.id,
        limit=search_limit,
    )
    result = [build_user_response(user) for user in users]
    return success(data=result)


@router.get("/all", response_model=dict)
async def get_all_active_users(
    _admin: SystemAdminDep,
):
    """获取所有活跃用户（用于一键全选，仅管理员可用）"""
    users = await User.filter(is_active=True).order_by("id").all()
    result = [build_user_response(user) for user in users]
    return success(data=result)


# ==================== 用户管理（仅管理员） ====================


@router.get("", response_model=dict)
async def get_users(
    _admin: SystemAdminDep,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
    q: str = Query("", description="搜索关键词"),
):
    """获取用户列表（仅管理员，支持分页和搜索）"""
    pagination = await user_service.get_users_paginated(
        page=page,
        page_size=page_size,
        keyword=q,
    )

    result = {
        "items": [build_user_response(user) for user in pagination.items],
        "meta": PaginationMeta(
            page=pagination.page,
            page_size=pagination.page_size,
            total=pagination.total,
            total_pages=pagination.total_pages,
        ).model_dump(),
    }
    return success(data=result)


@router.post("", response_model=dict)
async def create_user(data: UserCreate, admin: SystemAdminDep):
    """创建用户（仅管理员）"""
    try:
        user = await user_service.create_user(
            username=data.username,
            password=data.password,
            display_name=data.display_name,
            role=data.role,
            operator=admin,  # 传递操作者用于权限检查
        )
        return success(data=build_user_response(user), message="创建成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.get("/check-username/{username}", response_model=dict)
async def check_username(
    _admin: SystemAdminDep,
    username: str = Path(..., min_length=3, max_length=50, description="用户名"),
    exclude_id: int | None = Query(None, description="排除的用户ID"),
):
    """检查用户名是否可用"""
    exists = await user_service.check_username_exists(username, exclude_id)
    return success(data={"available": not exists})


@router.get("/{user_id}", response_model=dict)
async def get_user(
    _admin: SystemAdminDep,
    user_id: int = Path(..., gt=0, description="用户ID"),
):
    """获取用户详情（仅管理员）"""
    try:
        user = await user_service.get_user(user_id)
        return success(data=build_user_response(user))
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.put("/{user_id}", response_model=dict)
async def update_user(
    data: UserUpdate,
    admin: SystemAdminDep,
    user_id: int = Path(..., gt=0, description="用户ID"),
):
    """更新用户信息（仅管理员）"""
    try:
        user = await user_service.update_user(
            user_id=user_id,
            username=data.username,
            display_name=data.display_name,
            role=data.role,
            operator=admin,
        )
        return success(data=build_user_response(user), message="更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.put("/{user_id}/status", response_model=dict)
async def update_user_status(
    data: UserStatusUpdate,
    admin: SystemAdminDep,
    user_id: int = Path(..., gt=0, description="用户ID"),
):
    """禁用/启用用户（仅管理员）"""
    try:
        user = await user_service.update_user_status(
            user_id=user_id,
            is_active=data.is_active,
            operator=admin,
        )
        action = "启用" if data.is_active else "禁用"
        return success(data=build_user_response(user), message=f"{action}成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.put("/{user_id}/password", response_model=dict)
async def reset_user_password(
    data: UserPasswordReset,
    admin: SystemAdminDep,
    user_id: int = Path(..., gt=0, description="用户ID"),
):
    """重置用户密码（仅管理员）"""
    try:
        await user_service.reset_user_password(
            user_id=user_id,
            new_password=data.password,
            operator=admin,
        )
        return success(message="密码重置成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)
