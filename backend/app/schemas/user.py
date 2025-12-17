"""用户相关的请求/响应模式"""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.models.user import UserRole


class UserBase(BaseModel):
    """用户基础信息"""
    username: str = Field(..., description="用户名")
    display_name: str = Field(..., description="显示名称")
    role: UserRole = Field(..., description="用户角色")
    avatar_url: str | None = Field(None, description="头像地址")


class UserResponse(UserBase):
    """用户响应（不含密码）"""
    id: int = Field(..., description="用户ID")
    is_active: bool = Field(..., description="是否启用")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")

    class Config:
        from_attributes = True


# ==================== 用户管理 Schema ====================


class UserCreate(BaseModel):
    """创建用户请求"""
    username: str = Field(..., min_length=2, max_length=50, description="用户名")
    password: str = Field(..., min_length=6, max_length=50, description="密码")
    display_name: str = Field(..., min_length=1, max_length=100, description="显示名称")
    role: UserRole = Field(default=UserRole.MEMBER, description="用户角色")

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        """验证用户名格式"""
        v = v.strip()
        if not v:
            raise ValueError("用户名不能为空")
        return v

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, v: str) -> str:
        """验证显示名称"""
        v = v.strip()
        if not v:
            raise ValueError("显示名称不能为空")
        return v


class UserUpdate(BaseModel):
    """更新用户信息请求"""
    username: str | None = Field(None, min_length=3, max_length=50, description="登录用户名")
    display_name: str | None = Field(None, min_length=1, max_length=100, description="显示名称")
    role: UserRole | None = Field(None, description="用户角色")


class UserStatusUpdate(BaseModel):
    """更新用户状态请求"""
    is_active: bool = Field(..., description="是否启用")


class UserPasswordReset(BaseModel):
    """重置用户密码请求"""
    password: str = Field(..., min_length=6, max_length=50, description="新密码")

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        """验证密码"""
        if len(v) < 6:
            raise ValueError("密码长度不足")
        return v


class PaginationMeta(BaseModel):
    """分页元数据"""
    page: int = Field(..., description="当前页码")
    page_size: int = Field(..., description="每页数量")
    total: int = Field(..., description="总数量")
    total_pages: int = Field(..., description="总页数")


class UserListResponse(BaseModel):
    """用户列表响应"""
    items: list[UserResponse] = Field(..., description="用户列表")
    meta: PaginationMeta = Field(..., description="分页信息")


# ==================== 个人设置 Schema ====================


class ProfileUpdate(BaseModel):
    """个人资料更新请求"""
    username: str | None = Field(None, min_length=3, max_length=50, description="登录用户名")
    display_name: str | None = Field(None, min_length=1, max_length=100, description="显示名称")


class PasswordChange(BaseModel):
    """修改密码请求"""
    old_password: str = Field(..., min_length=1, description="旧密码")
    new_password: str = Field(..., min_length=6, max_length=50, description="新密码")

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        """验证新密码长度"""
        if len(v) < 6:
            raise ValueError("密码长度不足")
        return v


class AvatarUploadResponse(BaseModel):
    """头像上传响应"""
    avatar_url: str = Field(..., description="头像访问地址")


class PasswordVerify(BaseModel):
    """密码验证请求"""
    password: str = Field(..., min_length=1, description="密码")
