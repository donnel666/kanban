"""用户服务层"""

from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from tortoise.expressions import Q

from app.core.config import AVATAR_DIR, BASE_DIR, settings
from app.core.security import get_password_hash, verify_password
from app.models import LogModule, LogAction
from app.models.user import User, UserRole
from app.repositories.base import PaginationResult
from app.repositories.user import UserRepository, user_repository
from app.services.base import BaseService, ConflictError, NotFoundError
from app.services.permission import permission_service
from app.services.system_log import SystemLogService


class UserService(BaseService[UserRepository]):
    """用户服务"""

    def __init__(self):
        super().__init__()
        self.repository = user_repository

    async def get_user(self, user_id: int) -> User:
        """获取用户"""
        user = await self.repository.get_by_id(user_id)
        if not user:
            self._raise_not_found("用户")
        return user

    async def get_users_paginated(
        self,
        page: int = 1,
        page_size: int = 20,
        keyword: str = "",
    ) -> PaginationResult[User]:
        """分页获取用户列表"""
        q_filters = None
        if keyword and keyword.strip():
            q_filters = Q(username__icontains=keyword) | Q(
                display_name__icontains=keyword
            )

        return await self.repository.paginate(
            page=page,
            page_size=page_size,
            q_filters=q_filters,
            order_by="-created_at",
        )

    async def search_users(
        self,
        keyword: str,
        current_user_id: int,
        limit: int = 20,
    ) -> list[User]:
        """搜索用户"""
        if not keyword or not keyword.strip():
            return []

        return await self.repository.search_users(
            keyword=keyword.strip(),
            exclude_user_id=current_user_id,
            limit=limit,
            active_only=True,
        )

    async def create_user(
        self,
        username: str,
        password: str,
        display_name: str,
        role: UserRole = UserRole.MEMBER,
        operator: User | None = None,
    ) -> User:
        """创建用户
        
        权限规则：
        - 系统管理员只能有一个，不允许创建
        - 只有系统管理员可以创建普通管理员
        - 普通管理员只能创建普通成员
        """
        # 检查用户名是否已存在
        existing = await self.repository.find_by_username(username)
        if existing:
            self._raise_conflict("用户名已存在")

        # 权限检查：不允许创建系统管理员
        if role == UserRole.SYSTEM_ADMIN:
            self._raise_bad_request("不允许创建系统管理员")

        # 权限检查：只有系统管理员可以创建普通管理员
        if role == UserRole.ADMIN:
            if not operator or operator.role != UserRole.SYSTEM_ADMIN:
                self._raise_bad_request("只有系统管理员可以创建管理员")

        # 创建用户
        user = await self.repository.create(
            username=username,
            hashed_password=get_password_hash(password),
            display_name=display_name,
            role=role,
        )

        # 同步全局角色到 Casbin（系统管理员或普通管理员）
        if role in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN):
            await permission_service.sync_user_global_role(user.id, role)

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.USER,
            action=LogAction.CREATE,
            description=f"创建用户 {user.display_name}",
            operator=operator,
            target_type="user",
            target_id=user.id,
            new_value={
                "username": user.username,
                "display_name": user.display_name,
                "role": user.role.value,
            },
        )

        return user

    async def update_user(
        self,
        user_id: int,
        username: str | None = None,
        display_name: str | None = None,
        role: UserRole | None = None,
        operator: User | None = None,
    ) -> User:
        """更新用户信息
        
        权限规则：
        - 不允许将用户设置为系统管理员
        - 不允许修改系统管理员的角色
        - 只有系统管理员可以设置/取消普通管理员
        """
        user = await self.get_user(user_id)

        # 记录变更前的值
        old_value = {
            "username": user.username,
            "display_name": user.display_name,
            "role": user.role.value,
        }

        update_data = {}

        if username is not None:
            cleaned_username = username.strip()
            if cleaned_username != user.username:
                existing = await self.repository.find_by_username(cleaned_username)
                if existing:
                    self._raise_bad_request("用户名已存在")
                update_data["username"] = cleaned_username
        
        if display_name is not None:
            update_data["display_name"] = display_name
        
        if role is not None:
            # 权限检查：不允许设置为系统管理员
            if role == UserRole.SYSTEM_ADMIN:
                self._raise_bad_request("不允许设置为系统管理员")
            
            # 权限检查：不允许修改系统管理员的角色
            if user.role == UserRole.SYSTEM_ADMIN:
                self._raise_bad_request("不允许修改系统管理员的角色")
            
            # 权限检查：只有系统管理员可以设置/取消普通管理员
            if role == UserRole.ADMIN or user.role == UserRole.ADMIN:
                if not operator or operator.role != UserRole.SYSTEM_ADMIN:
                    self._raise_bad_request("只有系统管理员可以设置或取消管理员")
            
            update_data["role"] = role

        if update_data:
            old_role = user.role
            user = await self.repository.update(user, **update_data)

            # 如果角色发生变化，同步到 Casbin
            if role is not None and role != old_role:
                await permission_service.sync_user_global_role(user.id, role)

            # 记录审计日志
            new_value = {
                "username": user.username,
                "display_name": user.display_name,
                "role": user.role.value,
            }
            await SystemLogService.log(
                module=LogModule.USER,
                action=LogAction.UPDATE,
                description=f"修改用户 {user.display_name} 的信息",
                operator=operator,
                target_type="user",
                target_id=user.id,
                old_value=old_value,
                new_value=new_value,
            )

        return user

    async def update_user_status(
        self,
        user_id: int,
        is_active: bool,
        operator: User,
    ) -> User:
        """更新用户状态"""
        if user_id == operator.id:
            self._raise_conflict("无法禁用自己的账户")

        user = await self.get_user(user_id)
        old_status = user.is_active
        user = await self.repository.update(user, is_active=is_active)

        # 记录审计日志
        action_desc = "启用" if is_active else "禁用"
        await SystemLogService.log(
            module=LogModule.USER,
            action=LogAction.ENABLE if is_active else LogAction.DISABLE,
            description=f"{action_desc}用户 {user.display_name}",
            operator=operator,
            target_type="user",
            target_id=user.id,
            old_value={"is_active": old_status},
            new_value={"is_active": is_active},
        )

        return user

    async def reset_user_password(
        self,
        user_id: int,
        new_password: str,
        operator: User,
    ) -> User:
        """重置用户密码"""
        user = await self.get_user(user_id)
        await self.repository.update(
            user, hashed_password=get_password_hash(new_password)
        )

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.USER,
            action=LogAction.RESET_PASSWORD,
            description=f"重置用户 {user.display_name} 的密码",
            operator=operator,
            target_type="user",
            target_id=user.id,
        )

        return user

    async def update_profile(
        self,
        user: User,
        username: str | None = None,
        display_name: str | None = None,
    ) -> User:
        """更新个人资料（当前用户）"""
        update_data = {}
        
        if username is not None:
            cleaned_username = username.strip()
            if cleaned_username != user.username:
                existing = await self.repository.find_by_username(cleaned_username)
                if existing:
                    self._raise_bad_request("用户名已存在")
                update_data["username"] = cleaned_username
        
        if display_name is not None:
            cleaned_name = display_name.strip()
            if not cleaned_name:
                self._raise_bad_request("显示名称不能为空")
            update_data["display_name"] = cleaned_name
        
        if update_data:
            return await self.repository.update(user, **update_data)
        return user

    async def check_username_exists(self, username: str, exclude_id: int | None = None) -> bool:
        """检查用户名是否已存在"""
        user = await self.repository.find_by_username(username.strip())
        if not user:
            return False
        if exclude_id and user.id == exclude_id:
            return False
        return True

    async def change_password(
        self,
        user: User,
        old_password: str,
        new_password: str,
    ) -> None:
        """修改个人密码"""
        if not verify_password(old_password, user.hashed_password):
            self._raise_bad_request("旧密码错误")
        if len(new_password) < 6:
            self._raise_bad_request("密码长度不足")
        await self.repository.update(
            user, hashed_password=get_password_hash(new_password)
        )

    async def verify_user_password(self, user: User, password: str) -> bool:
        """验证用户密码"""
        return verify_password(password, user.hashed_password)

    async def update_avatar(
        self,
        user: User,
        file: UploadFile,
        target_dir: Path = AVATAR_DIR,
        max_size: int = settings.AVATAR_MAX_SIZE,
    ) -> str:
        """上传并更新个人头像"""
        ext_map = {"image/jpeg": ".jpg", "image/png": ".png"}
        content_type = (file.content_type or "").lower()
        ext = ext_map.get(content_type)
        if not ext:
            self._raise_bad_request("仅支持上传jpg或png格式的头像")

        content = await file.read()
        if not content:
            self._raise_bad_request("上传文件不能为空")
        if len(content) > max_size:
            self._raise_bad_request("头像大小不能超过2MB")

        target_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{uuid4()}{ext}"
        file_path = target_dir / filename
        file_path.write_bytes(content)

        old_avatar_url = user.avatar_url
        avatar_url = f"/static/avatars/{filename}"
        user = await self.repository.update(user, avatar_url=avatar_url)

        if old_avatar_url and old_avatar_url.startswith("/static/avatars/"):
            old_file = (BASE_DIR / old_avatar_url.lstrip("/")).resolve()
            if old_file.exists() and old_file.is_file():
                try:
                    old_file.unlink()
                except OSError:
                    self.logger.warning("删除旧头像失败：%s", old_file)

        return user.avatar_url


# 单例实例
user_service = UserService()
