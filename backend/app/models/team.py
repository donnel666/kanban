"""团队数据模型"""

from enum import Enum

from tortoise import fields
from tortoise.models import Model


class TeamRole(str, Enum):
    """团队成员角色枚举"""
    ADMIN = "admin"
    MEMBER = "member"


class Team(Model):
    """团队模型"""

    id = fields.IntField(pk=True)
    name = fields.CharField(max_length=100, unique=True, description="团队名称")
    description = fields.TextField(null=True, description="团队描述")
    creator = fields.ForeignKeyField(
        "models.User",
        related_name="created_teams",
        on_delete=fields.SET_NULL,
        null=True,
        description="创建者（用户删除后保留团队）"
    )
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "teams"
        table_description = "团队表"

    def __str__(self) -> str:
        return f"Team({self.name})"


class TeamMember(Model):
    """团队成员模型（用户-团队多对多关系）"""

    id = fields.IntField(pk=True)
    team = fields.ForeignKeyField(
        "models.Team",
        related_name="members",
        on_delete=fields.CASCADE,
        description="所属团队"
    )
    user = fields.ForeignKeyField(
        "models.User",
        related_name="team_memberships",
        on_delete=fields.CASCADE,
        description="用户"
    )
    role = fields.CharEnumField(TeamRole, default=TeamRole.MEMBER, description="成员角色")
    joined_at = fields.DatetimeField(auto_now_add=True, description="加入时间")

    class Meta:
        table = "team_members"
        table_description = "团队成员表"
        unique_together = (("team", "user"),)

    def __str__(self) -> str:
        return f"TeamMember(team={self.team_id}, user={self.user_id})"
