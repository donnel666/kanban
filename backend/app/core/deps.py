"""依赖注入：认证和权限相关依赖"""

from typing import Annotated, Callable

from fastapi import Depends, HTTPException, Path, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.security import (
    TokenError,
    TokenExpiredError,
    decode_access_token,
)
from app.models.board import Board, BoardList
from app.models.team import Team, TeamMember, TeamRole
from app.models.user import User, UserRole
from app.services.permission import permission_service

security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)]
) -> User:
    """获取当前用户依赖"""
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="未提供认证凭证",
        )

    token = credentials.credentials

    try:
        payload = decode_access_token(token)
    except TokenExpiredError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token已过期",
        )
    except TokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的Token",
        )

    user_id: str | None = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的Token",
        )

    user = await User.get_or_none(id=int(user_id))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="账户已禁用",
        )

    return user


# 类型别名，方便使用
CurrentUser = Annotated[User, Depends(get_current_user)]


# ==================== 团队权限依赖 ====================

async def get_team_or_404(team_id: int = Path(..., description="团队ID")) -> Team:
    """获取团队或返回404"""
    team = await Team.get_or_none(id=team_id)
    if not team:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="团队不存在",
        )
    return team


async def get_team_membership(
    team: Annotated[Team, Depends(get_team_or_404)],
    current_user: CurrentUser,
) -> TeamMember:
    """检查用户是否是团队成员"""
    membership = await TeamMember.get_or_none(team=team, user=current_user)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问此团队",
        )
    return membership


async def require_team_admin(
    team: Annotated[Team, Depends(get_team_or_404)],
    current_user: CurrentUser,
) -> Team:
    """要求团队管理员权限（系统管理员或团队管理员）"""
    # 系统管理员拥有所有权限
    if current_user.role in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN):
        return team

    # 检查是否是团队所有者
    if await permission_service.is_resource_owner(
        current_user.id, "team", team.id
    ):
        return team

    # 检查是否是团队管理员
    if await permission_service.is_team_admin(current_user.id, team.id):
        return team

    # 兼容：检查成员角色
    membership = await TeamMember.get_or_none(team=team, user=current_user)
    if membership and membership.role == TeamRole.ADMIN:
        return team

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="需要管理员权限",
    )


async def require_team_creator(
    team: Annotated[Team, Depends(get_team_or_404)],
    current_user: CurrentUser,
) -> Team:
    """要求团队创建者权限（系统管理员或资源所有者）"""
    # 系统管理员拥有所有权限
    if current_user.role in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN):
        return team

    # 检查是否是资源所有者
    if await permission_service.is_resource_owner(
        current_user.id, "team", team.id
    ):
        return team

    # 兼容：检查 creator_id
    if team.creator_id == current_user.id:
        return team

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="只有团队创建者可以执行此操作",
    )


# 团队相关类型别名
TeamDep = Annotated[Team, Depends(get_team_or_404)]
TeamMemberDep = Annotated[TeamMember, Depends(get_team_membership)]
TeamAdminDep = Annotated[Team, Depends(require_team_admin)]
TeamCreatorDep = Annotated[Team, Depends(require_team_creator)]


# ==================== 看板权限依赖 ====================

async def get_board_or_404(board_id: int = Path(..., description="看板ID")) -> Board:
    """获取看板或返回404"""
    board = await Board.get_or_none(id=board_id)
    if not board:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="看板不存在",
        )
    return board


async def get_board_membership(
    board: Annotated[Board, Depends(get_board_or_404)],
    current_user: CurrentUser,
) -> TeamMember:
    """检查用户是否是看板所属团队的成员"""
    membership = await TeamMember.get_or_none(team_id=board.team_id, user=current_user)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问此看板",
        )
    return membership


async def require_board_admin(
    board: Annotated[Board, Depends(get_board_or_404)],
    current_user: CurrentUser,
) -> Board:
    """要求看板管理员权限（系统管理员、看板所有者或团队管理员）"""
    # 系统管理员拥有所有权限
    if current_user.role in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN):
        return board

    # 检查是否是看板所有者
    if await permission_service.is_resource_owner(
        current_user.id, "board", board.id
    ):
        return board

    # 检查是否是看板管理员
    if await permission_service.is_board_admin(current_user.id, board.id):
        return board

    # 检查是否是团队管理员
    if await permission_service.is_team_admin(current_user.id, board.team_id):
        return board

    # 兼容：检查成员角色
    membership = await TeamMember.get_or_none(team_id=board.team_id, user=current_user)
    if membership and membership.role == TeamRole.ADMIN:
        return board

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="需要管理员权限",
    )


async def get_board_list_or_404(
    board: Annotated[Board, Depends(get_board_or_404)],
    list_id: int = Path(..., description="列表ID"),
) -> BoardList:
    """获取看板列表或返回404"""
    board_list = await BoardList.get_or_none(id=list_id, board=board)
    if not board_list:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="列表不存在",
        )
    return board_list


# 看板相关类型别名
BoardDep = Annotated[Board, Depends(get_board_or_404)]
BoardMemberDep = Annotated[TeamMember, Depends(get_board_membership)]
BoardAdminDep = Annotated[Board, Depends(require_board_admin)]
BoardListDep = Annotated[BoardList, Depends(get_board_list_or_404)]


# ==================== 通用团队成员检查 ====================

async def require_team_member(team_id: int, user_id: int) -> TeamMember:
    """检查用户是否是指定团队的成员，返回成员关系或抛出403"""
    membership = await TeamMember.get_or_none(team_id=team_id, user_id=user_id)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问此资源",
        )
    return membership


# ==================== 系统管理员权限依赖 ====================

async def require_system_admin(current_user: CurrentUser) -> User:
    """要求系统管理员权限（SYSTEM_ADMIN 或 ADMIN）"""
    if current_user.role not in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足",
        )
    return current_user


async def require_only_system_admin(current_user: CurrentUser) -> User:
    """要求仅系统管理员权限（只有 SYSTEM_ADMIN）"""
    if current_user.role != UserRole.SYSTEM_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="权限不足，需要系统管理员权限",
        )
    return current_user


# 系统管理员类型别名
SystemAdminDep = Annotated[User, Depends(require_system_admin)]
OnlySystemAdminDep = Annotated[User, Depends(require_only_system_admin)]


# ==================== 新权限系统依赖 ====================

def require_permission(
    resource: str,
    action: str,
    resource_id_param: str = "id",
) -> Callable:
    """创建权限检查依赖工厂

    Args:
        resource: 资源类型 (team, board, task, etc.)
        action: 操作类型 (create, read, update, delete, manage)
        resource_id_param: 资源ID的路径参数名

    Usage:
        @router.delete("/{id}")
        async def delete_team(
            current_user: CurrentUser,
            _: Annotated[bool, Depends(require_permission("team", "delete"))]
        ):
            pass
    """
    async def check_permission(
        current_user: CurrentUser,
        resource_id: int = Path(..., alias=resource_id_param),
    ) -> bool:
        has_permission = await permission_service.check_permission(
            user_id=current_user.id,
            resource_type=resource,
            resource_id=resource_id,
            action=action,
        )
        if not has_permission:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"无权限对该{resource}执行{action}操作",
            )
        return True

    return check_permission


async def require_team_permission(
    current_user: CurrentUser,
    team: TeamDep,
    action: str = "read",
) -> bool:
    """检查团队权限的通用依赖"""
    # 系统管理员拥有所有权限
    if current_user.role in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN):
        return True

    # 检查是否是团队所有者
    if await permission_service.is_resource_owner(
        current_user.id, "team", team.id
    ):
        return True

    # 检查是否是团队管理员
    if action in ("manage", "delete", "update"):
        if await permission_service.is_team_admin(current_user.id, team.id):
            return True
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要团队管理员权限",
        )

    # 检查是否是团队成员
    membership = await TeamMember.get_or_none(team=team, user=current_user)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问此团队",
        )
    return True


async def require_board_permission(
    current_user: CurrentUser,
    board: BoardDep,
    action: str = "read",
) -> bool:
    """检查看板权限的通用依赖"""
    # 系统管理员拥有所有权限
    if current_user.role in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN):
        return True

    # 检查是否是看板所有者
    if await permission_service.is_resource_owner(
        current_user.id, "board", board.id
    ):
        return True

    # 检查是否是看板管理员
    if await permission_service.is_board_admin(current_user.id, board.id):
        return True

    # 管理操作需要额外权限检查
    if action in ("manage", "delete", "update"):
        # 检查是否是团队管理员
        if await permission_service.is_team_admin(current_user.id, board.team_id):
            return True
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="需要看板管理员权限",
        )

    # 检查是否是团队成员（基本读取权限）
    membership = await TeamMember.get_or_none(
        team_id=board.team_id, user=current_user
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问此看板",
        )
    return True


# 权限检查类型别名
TeamPermissionDep = Annotated[bool, Depends(require_team_permission)]
BoardPermissionDep = Annotated[bool, Depends(require_board_permission)]
