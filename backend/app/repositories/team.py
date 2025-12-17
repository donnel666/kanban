"""团队数据访问层"""

from typing import Any

from tortoise.expressions import Q
from tortoise.transactions import in_transaction

from app.models.team import Team, TeamMember, TeamRole
from app.models.user import User
from app.repositories.base import BaseRepository


class TeamRepository(BaseRepository[Team]):
    """团队仓储"""

    model_class = Team

    async def find_by_name(self, name: str) -> Team | None:
        """根据名称查找团队"""
        return await self.find_one(name=name)

    async def get_user_teams(self, user_id: int) -> list[Team]:
        """获取用户所属的团队列表"""
        memberships = await TeamMember.filter(user_id=user_id).prefetch_related("team")
        return [m.team for m in memberships]

    async def search_teams(
        self,
        keyword: str,
        user_id: int | None = None,
    ) -> list[Team]:
        """搜索团队"""
        q_filters = Q(name__icontains=keyword)

        if user_id:
            # 只搜索用户所属的团队
            member_team_ids = await TeamMember.filter(
                user_id=user_id
            ).values_list("team_id", flat=True)
            q_filters &= Q(id__in=member_team_ids)

        return await self.find_many(q_filters=q_filters)


class TeamMemberRepository(BaseRepository[TeamMember]):
    """团队成员仓储"""

    model_class = TeamMember

    async def get_team_members(
        self,
        team_id: int,
        include_user: bool = True,
    ) -> list[TeamMember]:
        """获取团队成员列表"""
        query = self._get_queryset().filter(team_id=team_id)
        if include_user:
            query = query.prefetch_related("user")
        return await query.order_by("joined_at")

    async def get_membership(
        self,
        team_id: int,
        user_id: int,
    ) -> TeamMember | None:
        """获取用户在团队中的成员关系"""
        return await self.find_one(team_id=team_id, user_id=user_id)

    async def is_team_member(self, team_id: int, user_id: int) -> bool:
        """检查用户是否是团队成员"""
        return await TeamMember.exists(team_id=team_id, user_id=user_id)

    async def is_team_admin(self, team_id: int, user_id: int) -> bool:
        """检查用户是否是团队管理员"""
        return await TeamMember.exists(
            team_id=team_id,
            user_id=user_id,
            role=TeamRole.ADMIN,
        )

    async def add_member(
        self,
        team_id: int,
        user_id: int,
        role: TeamRole = TeamRole.MEMBER,
    ) -> TeamMember:
        """添加团队成员"""
        return await self.create(team_id=team_id, user_id=user_id, role=role)

    async def remove_member(self, team_id: int, user_id: int) -> bool:
        """移除团队成员"""
        member = await self.get_membership(team_id, user_id)
        if member:
            await self.delete(member)
            return True
        return False

    async def update_role(
        self,
        team_id: int,
        user_id: int,
        role: TeamRole,
    ) -> TeamMember | None:
        """更新成员角色"""
        member = await self.get_membership(team_id, user_id)
        if member:
            return await self.update(member, role=role)
        return None

    async def count_members(self, team_id: int) -> int:
        """统计团队成员数量"""
        return await self.count(team_id=team_id)

    async def count_admins(self, team_id: int) -> int:
        """统计团队管理员数量"""
        return await self.count(team_id=team_id, role=TeamRole.ADMIN)


# 单例实例
team_repository = TeamRepository()
team_member_repository = TeamMemberRepository()
