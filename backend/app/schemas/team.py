"""团队相关的请求/响应模式"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.team import TeamRole
from app.schemas.user import UserResponse


class TeamCreate(BaseModel):
    """创建团队请求"""
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=100, description="团队名称")
    description: str | None = Field(None, description="团队描述")


class TeamUpdate(BaseModel):
    """更新团队请求"""
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(None, min_length=1, max_length=100, description="团队名称")
    description: str | None = Field(None, description="团队描述")


class TeamResponse(BaseModel):
    """团队响应"""
    id: int = Field(..., description="团队ID")
    name: str = Field(..., description="团队名称")
    description: str | None = Field(None, description="团队描述")
    creator_id: int = Field(..., description="创建者ID")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")


class TeamWithCreatorResponse(TeamResponse):
    """团队响应（含创建者信息）"""
    creator: UserResponse = Field(..., description="创建者信息")


class TeamMemberCreate(BaseModel):
    """添加成员请求（只能添加为普通成员）"""
    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(..., gt=0, description="用户ID")


class TeamMemberBatchCreate(BaseModel):
    """批量添加成员请求"""
    model_config = ConfigDict(extra="forbid")

    user_ids: list[int] = Field(..., min_length=1, max_length=50, description="用户ID列表（每个ID必须大于0）")


class TeamMemberUpdate(BaseModel):
    """更新成员角色请求"""
    model_config = ConfigDict(extra="forbid")

    role: TeamRole = Field(..., description="成员角色")


class TeamMemberResponse(BaseModel):
    """团队成员响应"""
    id: int = Field(..., description="成员记录ID")
    team_id: int = Field(..., description="团队ID")
    user_id: int = Field(..., description="用户ID")
    role: TeamRole = Field(..., description="成员角色")
    joined_at: datetime = Field(..., description="加入时间")
    user: UserResponse = Field(..., description="用户信息")


class FailedMemberItem(BaseModel):
    """批量添加失败项"""
    user_id: int = Field(..., description="用户ID")
    reason: str = Field(..., description="失败原因")


class TeamMemberBatchResult(BaseModel):
    """批量添加成员结果"""
    success: list[int] = Field(default_factory=list, description="成功添加的用户ID列表")
    failed: list[FailedMemberItem] = Field(default_factory=list, description="失败的用户及原因")
