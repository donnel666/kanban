"""用户数据模型"""

from enum import Enum

from tortoise import fields
from tortoise.models import Model


class UserRole(str, Enum):
    """用户角色枚举"""
    SYSTEM_ADMIN = "system_admin"  # 系统管理员，拥有全部权限
    ADMIN = "admin"  # 普通管理员，可管理用户等
    MEMBER = "member"  # 普通成员


class User(Model):
    """用户模型"""

    id = fields.IntField(pk=True)
    username = fields.CharField(max_length=50, unique=True, description="登录用户名")
    hashed_password = fields.CharField(max_length=255, description="密码哈希值")
    display_name = fields.CharField(max_length=100, description="显示名称")
    role = fields.CharEnumField(UserRole, default=UserRole.MEMBER, description="用户角色")
    is_active = fields.BooleanField(default=True, description="是否启用")
    avatar_url = fields.CharField(
        max_length=255, null=True, description="头像地址，允许为空"
    )
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "users"
        table_description = "用户表"

    def __str__(self) -> str:
        return f"User({self.username})"
