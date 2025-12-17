"""团队服务层"""

from app.core.config import settings
from app.models import LogModule, LogAction
from app.models.team import Team, TeamMember, TeamRole
from app.models.user import User
from app.repositories.team import (
    TeamMemberRepository,
    TeamRepository,
    team_member_repository,
    team_repository,
)
from app.services.base import BaseService, ConflictError, ForbiddenError, NotFoundError
from app.services.system_log import SystemLogService


class TeamService(BaseService[TeamRepository]):
    """团队服务"""

    def __init__(self):
        super().__init__()
        self.repository = team_repository
        self.member_repository = team_member_repository

    async def get_team(self, team_id: int) -> Team:
        """获取团队"""
        team = await self.repository.get_by_id(team_id)
        if not team:
            self._raise_not_found("团队")
        return team

    async def get_team_with_creator(self, team_id: int) -> Team:
        """获取团队（包含创建者信息）"""
        team = await self.get_team(team_id)
        await team.fetch_related("creator")
        return team

    async def get_user_teams(self, user_id: int) -> list[Team]:
        """获取用户所属的团队列表"""
        teams = await Team.filter(members__user_id=user_id).prefetch_related("creator")
        return list(teams)

    async def create_team(
        self,
        name: str,
        description: str | None,
        creator: User,
    ) -> Team:
        """创建团队"""
        from app.services.permission import permission_service

        # 检查团队名称是否重复
        existing = await self.repository.find_by_name(name)
        if existing:
            self._raise_conflict("团队名称已存在")

        # 创建团队
        team = await self.repository.create(
            name=name,
            description=description,
            creator_id=creator.id,
        )

        # 创建者自动成为管理员
        await self.member_repository.add_member(
            team_id=team.id,
            user_id=creator.id,
            role=TeamRole.ADMIN,
        )

        # 设置创建者权限
        await permission_service.handle_team_created(creator.id, team.id)

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.TEAM,
            action=LogAction.CREATE,
            description=f"创建团队 {team.name}",
            operator=creator,
            target_type="team",
            target_id=team.id,
            new_value={
                "name": team.name,
                "description": team.description,
            },
        )

        # 加载创建者信息
        team.creator = creator
        return team

    async def update_team(
        self,
        team_id: int,
        name: str | None = None,
        description: str | None = None,
        operator: User | None = None,
    ) -> Team:
        """更新团队信息"""
        team = await self.get_team(team_id)

        # 记录变更前的值
        old_value = {
            "name": team.name,
            "description": team.description,
        }

        # 检查名称是否重复
        if name and name != team.name:
            existing = await self.repository.find_by_name(name)
            if existing:
                self._raise_conflict("团队名称已存在")

        update_data = {}
        if name is not None:
            update_data["name"] = name
        if description is not None:
            update_data["description"] = description

        if update_data:
            team = await self.repository.update(team, **update_data)

            # 记录审计日志
            new_value = {
                "name": team.name,
                "description": team.description,
            }
            await SystemLogService.log(
                module=LogModule.TEAM,
                action=LogAction.UPDATE,
                description=f"修改团队 {team.name} 的信息",
                operator=operator,
                target_type="team",
                target_id=team.id,
                old_value=old_value,
                new_value=new_value,
            )

        return team

    async def delete_team(self, team_id: int, operator: User | None = None) -> None:
        """删除团队"""
        from app.services.permission import permission_service
        from app.services.blob import cleanup_blobs_for_tasks, release_blobs
        from app.models.task import Task
        from app.models.board import Board

        team = await self.get_team(team_id)
        team_name = team.name

        # 获取团队下所有看板的任务 blob_id
        board_ids = await Board.filter(team_id=team_id).values_list("id", flat=True)
        task_ids = await Task.filter(board_id__in=list(board_ids)).values_list("id", flat=True) if board_ids else []
        blob_ids = await cleanup_blobs_for_tasks(list(task_ids))

        await self.repository.delete(team)

        # 释放 blob 引用
        await release_blobs(blob_ids)

        # 清理 Casbin 权限和 ResourceOwner 记录
        await permission_service.cleanup_team_permissions(team_id)

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.TEAM,
            action=LogAction.DELETE,
            description=f"删除团队 {team_name}",
            operator=operator,
            target_type="team",
            target_id=team_id,
        )

    async def check_member_permission(
        self,
        team_id: int,
        user_id: int,
    ) -> TeamMember:
        """检查用户是否是团队成员"""
        membership = await self.member_repository.get_membership(team_id, user_id)
        if not membership:
            self._raise_forbidden("不是团队成员")
        return membership

    async def check_admin_permission(
        self,
        team_id: int,
        user_id: int,
    ) -> TeamMember:
        """检查用户是否是团队管理员"""
        membership = await self.check_member_permission(team_id, user_id)
        if membership.role != TeamRole.ADMIN:
            self._raise_forbidden("需要管理员权限")
        return membership

    async def check_creator_permission(
        self,
        team: Team,
        user_id: int,
    ) -> None:
        """检查用户是否是团队创建者"""
        if team.creator_id != user_id:
            self._raise_forbidden("需要创建者权限")


class TeamMemberService(BaseService[TeamMemberRepository]):
    """团队成员服务"""

    def __init__(self):
        super().__init__()
        self.repository = team_member_repository

    async def get_team_members(self, team_id: int) -> list[TeamMember]:
        """获取团队成员列表"""
        return await self.repository.get_team_members(team_id)

    async def add_member(
        self,
        team: Team,
        user_id: int,
        operator: User | None = None,
    ) -> TeamMember:
        """添加团队成员"""
        from app.services.permission import permission_service

        # 检查要添加的用户是否存在
        user = await User.get_or_none(id=user_id)
        if not user:
            self._raise_not_found("用户")

        # 检查成员数量限制
        member_count = await self.repository.count_members(team.id)
        if member_count >= settings.MAX_TEAM_MEMBERS:
            self._raise_conflict("团队成员已达上限")

        # 检查用户是否已是成员
        existing = await self.repository.get_membership(team.id, user_id)
        if existing:
            self._raise_conflict("用户已是团队成员")

        # 添加成员（只能添加为普通成员）
        member = await self.repository.add_member(
            team_id=team.id,
            user_id=user_id,
            role=TeamRole.MEMBER,
        )
        member.user = user

        # 同步成员权限到 Casbin
        await permission_service.add_team_member(user_id, team.id)

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.TEAM,
            action=LogAction.ADD_MEMBER,
            description=f"添加成员 {user.display_name} 到团队 {team.name}",
            operator=operator,
            target_type="team",
            target_id=team.id,
            extra={"member_id": user_id, "member_name": user.display_name},
        )

        return member

    async def add_members_batch(
        self,
        team: Team,
        user_ids: list[int],
        operator: User | None = None,
    ) -> tuple[list[int], list[dict]]:
        """批量添加团队成员"""
        from app.services.permission import permission_service

        success_ids: list[int] = []
        failed: list[dict] = []

        # 获取当前成员数量
        current_count = await self.repository.count_members(team.id)

        # 批量查询用户是否存在
        users = await User.filter(id__in=user_ids)
        user_map = {user.id: user for user in users}

        # 批量查询已是成员的用户
        existing_members = await TeamMember.filter(team_id=team.id, user_id__in=user_ids)
        existing_user_ids = {m.user_id for m in existing_members}

        # 处理每个用户
        members_to_create = []
        for user_id in user_ids:
            # 检查用户是否存在
            if user_id not in user_map:
                failed.append({"user_id": user_id, "reason": "用户不存在"})
                continue

            # 检查是否已是成员
            if user_id in existing_user_ids:
                failed.append({"user_id": user_id, "reason": "用户已是团队成员"})
                continue

            # 检查成员数量限制（当前成员 + 已准备添加的 + 1 > 上限时拒绝）
            if current_count + len(members_to_create) + 1 > settings.MAX_TEAM_MEMBERS:
                failed.append({"user_id": user_id, "reason": "团队成员已达上限"})
                continue

            members_to_create.append(
                TeamMember(team_id=team.id, user_id=user_id, role=TeamRole.MEMBER)
            )
            success_ids.append(user_id)

        # 批量创建成员
        if members_to_create:
            await TeamMember.bulk_create(members_to_create)

        # 批量同步成员权限到 Casbin
        for user_id in success_ids:
            await permission_service.add_team_member(user_id, team.id)

        # 记录审计日志
        if success_ids:
            member_names = [user_map[uid].display_name for uid in success_ids]
            await SystemLogService.log(
                module=LogModule.TEAM,
                action=LogAction.ADD_MEMBER,
                description=f"批量添加 {len(success_ids)} 名成员到团队 {team.name}",
                operator=operator,
                target_type="team",
                target_id=team.id,
                extra={"member_ids": success_ids, "member_names": member_names},
            )

        return success_ids, failed

    async def update_member_role(
        self,
        team: Team,
        user_id: int,
        role: TeamRole,
        operator: User | None = None,
    ) -> TeamMember:
        """更新成员角色"""
        from app.services.permission import permission_service

        # 不能修改创建者的角色
        if user_id == team.creator_id:
            self._raise_conflict("无法修改团队创建者的角色")

        # 获取成员
        member = await self.repository.get_membership(team.id, user_id)
        if not member:
            self._raise_not_found("成员")

        old_role = member.role

        # 如果是降级为普通成员，检查是否至少保留一名管理员
        if role == TeamRole.MEMBER and member.role == TeamRole.ADMIN:
            admin_count = await TeamMember.filter(team_id=team.id, role=TeamRole.ADMIN).count()
            if admin_count <= 1:
                self._raise_conflict("团队必须至少保留一名管理员")

        # 更新角色
        member = await self.repository.update(member, role=role)
        await member.fetch_related("user")

        # 同步权限系统
        if old_role != role:
            if role == TeamRole.ADMIN:
                # 提升为管理员，添加 team_admin 角色
                await permission_service.add_team_admin(user_id, team.id)
            elif old_role == TeamRole.ADMIN:
                # 降级为普通成员，移除 team_admin 角色
                await permission_service.remove_team_admin(user_id, team.id)

            # 记录审计日志
            await SystemLogService.log(
                module=LogModule.TEAM,
                action=LogAction.CHANGE_ROLE,
                description=f"修改成员 {member.user.display_name} 在团队 {team.name} 的角色",
                operator=operator,
                target_type="team",
                target_id=team.id,
                old_value={"role": old_role.value},
                new_value={"role": role.value},
                extra={"member_id": user_id, "member_name": member.user.display_name},
            )

        return member

    async def remove_member(
        self,
        team: Team,
        user_id: int,
        operator: User | None = None,
    ) -> None:
        """移除团队成员"""
        # 不能移除创建者
        if user_id == team.creator_id:
            self._raise_conflict("无法移除团队创建者")

        # 获取成员
        member = await self.repository.get_membership(team.id, user_id)
        if not member:
            self._raise_not_found("成员")
        await member.fetch_related("user")
        member_name = member.user.display_name

        # 如果是管理员，检查是否至少保留一名管理员
        if member.role == TeamRole.ADMIN:
            admin_count = await TeamMember.filter(team_id=team.id, role=TeamRole.ADMIN).count()
            if admin_count <= 1:
                self._raise_conflict("团队必须至少保留一名管理员")

        await self.repository.delete(member)

        # 撤销 Casbin 中的团队权限（安全：防止移除后仍保留权限）
        from app.services.permission import permission_service
        await permission_service.remove_team_admin(user_id, team.id)
        await permission_service.remove_team_member(user_id, team.id)

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.TEAM,
            action=LogAction.REMOVE_MEMBER,
            description=f"从团队 {team.name} 移除成员 {member_name}",
            operator=operator,
            target_type="team",
            target_id=team.id,
            extra={"member_id": user_id, "member_name": member_name},
        )

    async def leave_team(
        self,
        team: Team,
        user: User,
    ) -> None:
        """离开团队"""
        # 创建者不能离开
        if team.creator_id == user.id:
            self._raise_conflict("团队创建者无法离开，请先删除团队或转让")

        # 检查用户是否是成员
        member = await self.repository.get_membership(team.id, user.id)
        if not member:
            self._raise_conflict("您不是此团队成员")

        await self.repository.delete(member)

        # 撤销 Casbin 中的团队权限（安全：防止离开后仍保留权限）
        from app.services.permission import permission_service
        await permission_service.remove_team_admin(user.id, team.id)
        await permission_service.remove_team_member(user.id, team.id)

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.TEAM,
            action=LogAction.REMOVE_MEMBER,
            description=f"用户 {user.display_name} 离开团队 {team.name}",
            operator=user,
            target_type="team",
            target_id=team.id,
            extra={"member_id": user.id, "member_name": user.display_name},
        )


# 单例实例
team_service = TeamService()
team_member_service = TeamMemberService()
