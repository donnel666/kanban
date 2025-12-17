"""团队管理API路由"""

from fastapi import APIRouter, Path

from app.core.deps import (
    CurrentUser,
    TeamAdminDep,
    TeamCreatorDep,
    TeamDep,
    TeamMemberDep,
)
from app.models.team import Team, TeamMember
from app.models.user import User
from app.schemas.response import success
from app.schemas.team import (
    FailedMemberItem,
    TeamCreate,
    TeamMemberBatchCreate,
    TeamMemberBatchResult,
    TeamMemberCreate,
    TeamMemberResponse,
    TeamMemberUpdate,
    TeamResponse,
    TeamUpdate,
    TeamWithCreatorResponse,
)
from app.schemas.user import UserResponse
from app.services import ServiceException, team_member_service, team_service
from app.services.base import BaseService

router = APIRouter(prefix="/api/teams", tags=["团队管理"])


def build_user_response(user: User) -> dict:
    """构建用户响应数据"""
    return UserResponse(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
    ).model_dump()


def build_team_response(team: Team) -> dict:
    """构建团队响应数据"""
    return TeamResponse(
        id=team.id,
        name=team.name,
        description=team.description,
        creator_id=team.creator_id,
        created_at=team.created_at,
        updated_at=team.updated_at,
    ).model_dump()


def build_team_with_creator_response(team: Team) -> dict:
    """构建带创建者的团队响应数据"""
    return TeamWithCreatorResponse(
        id=team.id,
        name=team.name,
        description=team.description,
        creator_id=team.creator_id,
        created_at=team.created_at,
        updated_at=team.updated_at,
        creator=UserResponse(
            id=team.creator.id,
            username=team.creator.username,
            display_name=team.creator.display_name,
            role=team.creator.role,
            is_active=team.creator.is_active,
            created_at=team.creator.created_at,
            updated_at=team.creator.updated_at,
        ),
    ).model_dump()


def build_member_response(member: TeamMember) -> dict:
    """构建成员响应数据"""
    return TeamMemberResponse(
        id=member.id,
        team_id=member.team_id,
        user_id=member.user_id,
        role=member.role,
        joined_at=member.joined_at,
        user=UserResponse(
            id=member.user.id,
            username=member.user.username,
            display_name=member.user.display_name,
            role=member.user.role,
            is_active=member.user.is_active,
            created_at=member.user.created_at,
            updated_at=member.user.updated_at,
        ),
    ).model_dump()


# ==================== 团队 CRUD ====================


@router.post("", response_model=dict)
async def create_team(data: TeamCreate, current_user: CurrentUser):
    """创建团队"""
    try:
        team = await team_service.create_team(
            name=data.name,
            description=data.description,
            creator=current_user,
        )
        return success(data=build_team_with_creator_response(team), message="创建成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.get("", response_model=dict)
async def get_my_teams(current_user: CurrentUser):
    """获取当前用户所属的团队列表"""
    teams = await team_service.get_user_teams(current_user.id)
    result = [build_team_with_creator_response(team) for team in teams]
    return success(data=result)


@router.get("/{team_id}", response_model=dict)
async def get_team(
    team: TeamDep,
    _membership: TeamMemberDep,
):
    """获取团队详情"""
    await team.fetch_related("creator")
    return success(data=build_team_with_creator_response(team))


@router.put("/{team_id}", response_model=dict)
async def update_team(
    data: TeamUpdate,
    team: TeamAdminDep,
    current_user: CurrentUser,
):
    """更新团队信息（仅管理员）"""
    try:
        updated_team = await team_service.update_team(
            team_id=team.id,
            name=data.name,
            description=data.description,
            operator=current_user,
        )
        return success(data=build_team_response(updated_team), message="更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.delete("/{team_id}", response_model=dict)
async def delete_team(team: TeamCreatorDep, current_user: CurrentUser):
    """删除团队（仅创建者）"""
    await team_service.delete_team(team.id, operator=current_user)
    return success(message="删除成功")


# ==================== 成员管理 ====================


@router.get("/{team_id}/members", response_model=dict)
async def get_team_members(
    team: TeamDep,
    _membership: TeamMemberDep,
):
    """获取团队成员列表"""
    members = await team_member_service.get_team_members(team.id)
    result = [build_member_response(member) for member in members]
    return success(data=result)


@router.post("/{team_id}/members", response_model=dict)
async def add_team_member(
    data: TeamMemberCreate,
    team: TeamAdminDep,
    current_user: CurrentUser,
):
    """添加团队成员（仅管理员，只能添加为普通成员）"""
    try:
        member = await team_member_service.add_member(
            team=team,
            user_id=data.user_id,
            operator=current_user,
        )
        return success(data=build_member_response(member), message="添加成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.post("/{team_id}/members/batch", response_model=dict)
async def add_team_members_batch(
    data: TeamMemberBatchCreate,
    team: TeamAdminDep,
    current_user: CurrentUser,
):
    """批量添加团队成员（仅管理员）"""
    success_ids, failed = await team_member_service.add_members_batch(
        team=team,
        user_ids=data.user_ids,
        operator=current_user,
    )

    failed_items = [FailedMemberItem(**f) for f in failed]
    return success(
        data=TeamMemberBatchResult(
            success=success_ids,
            failed=failed_items,
        ).model_dump(),
        message="批量添加完成",
    )


@router.put("/{team_id}/members/{user_id}", response_model=dict)
async def update_member_role(
    data: TeamMemberUpdate,
    team: TeamAdminDep,
    current_user: CurrentUser,
    user_id: int = Path(..., gt=0, description="用户ID"),
):
    """更新成员角色（仅管理员）"""
    try:
        member = await team_member_service.update_member_role(
            team=team,
            user_id=user_id,
            role=data.role,
            operator=current_user,
        )
        return success(data=build_member_response(member), message="更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.delete("/{team_id}/members/{user_id}", response_model=dict)
async def remove_team_member(
    team: TeamAdminDep,
    current_user: CurrentUser,
    user_id: int = Path(..., gt=0, description="用户ID"),
):
    """移除团队成员（仅管理员）"""
    try:
        await team_member_service.remove_member(team=team, user_id=user_id, operator=current_user)
        return success(message="移除成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.post("/{team_id}/leave", response_model=dict)
async def leave_team(
    team: TeamDep,
    current_user: CurrentUser,
):
    """离开团队"""
    try:
        await team_member_service.leave_team(team=team, user=current_user)
        return success(message="已离开团队")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)
