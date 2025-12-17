"""看板管理API路由"""

from fastapi import APIRouter

from app.core.deps import (
    BoardAdminDep,
    BoardDep,
    BoardListDep,
    BoardMemberDep,
    CurrentUser,
)
from app.models.board import Board, BoardList
from app.models.user import User
from app.schemas.board import (
    BoardCreate,
    BoardListCreate,
    BoardListReorder,
    BoardListResponse,
    BoardListUpdate,
    BoardResponse,
    BoardUpdate,
    BoardWithCreatorResponse,
)
from app.schemas.response import success
from app.schemas.user import UserResponse
from app.services import ServiceException, board_list_service, board_service
from app.services.base import BaseService

router = APIRouter(prefix="/api/boards", tags=["看板管理"])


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


def build_board_response(board: Board) -> dict:
    """构建看板响应数据"""
    return BoardResponse(
        id=board.id,
        name=board.name,
        description=board.description,
        team_id=board.team_id,
        creator_id=board.creator_id,
        created_at=board.created_at,
        updated_at=board.updated_at,
    ).model_dump()


def build_board_with_creator_response(board: Board) -> dict:
    """构建带创建者的看板响应数据"""
    return BoardWithCreatorResponse(
        id=board.id,
        name=board.name,
        description=board.description,
        team_id=board.team_id,
        creator_id=board.creator_id,
        created_at=board.created_at,
        updated_at=board.updated_at,
        creator=UserResponse(
            id=board.creator.id,
            username=board.creator.username,
            display_name=board.creator.display_name,
            role=board.creator.role,
            is_active=board.creator.is_active,
            created_at=board.creator.created_at,
            updated_at=board.creator.updated_at,
        ),
    ).model_dump()


def build_list_response(board_list: BoardList) -> dict:
    """构建列表响应数据"""
    return BoardListResponse(
        id=board_list.id,
        name=board_list.name,
        board_id=board_list.board_id,
        position=board_list.position,
        created_at=board_list.created_at,
        updated_at=board_list.updated_at,
    ).model_dump()


# ==================== 看板 CRUD ====================


@router.post("", response_model=dict)
async def create_board(data: BoardCreate, current_user: CurrentUser):
    """创建看板"""
    try:
        board = await board_service.create_board(
            name=data.name,
            description=data.description,
            team_id=data.team_id,
            creator=current_user,
        )
        return success(data=build_board_with_creator_response(board), message="创建成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.get("", response_model=dict)
async def get_boards(current_user: CurrentUser, team_id: int | None = None):
    """获取当前用户可访问的看板列表"""
    try:
        boards = await board_service.get_user_boards(
            user_id=current_user.id,
            team_id=team_id,
        )
        result = [build_board_with_creator_response(board) for board in boards]
        return success(data=result)
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.get("/{board_id}", response_model=dict)
async def get_board(
    board: BoardDep,
    _membership: BoardMemberDep,
):
    """获取看板详情"""
    await board.fetch_related("creator")
    return success(data=build_board_with_creator_response(board))


@router.put("/{board_id}", response_model=dict)
async def update_board(
    data: BoardUpdate,
    board: BoardAdminDep,
    current_user: CurrentUser,
):
    """更新看板信息（仅管理员）"""
    try:
        updated_board = await board_service.update_board(
            board_id=board.id,
            name=data.name,
            description=data.description,
            operator=current_user,
        )
        return success(data=build_board_response(updated_board), message="更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.delete("/{board_id}", response_model=dict)
async def delete_board(board: BoardAdminDep, current_user: CurrentUser):
    """删除看板（仅管理员）"""
    try:
        await board_service.delete_board(board.id, operator=current_user)
        return success(message="删除成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


# ==================== 列表管理 ====================


@router.post("/{board_id}/lists", response_model=dict)
async def create_board_list(
    data: BoardListCreate,
    board: BoardAdminDep,
):
    """创建列表（仅管理员）"""
    board_list = await board_list_service.create_board_list(
        board_id=board.id,
        name=data.name,
    )
    return success(data=build_list_response(board_list), message="创建成功")


@router.get("/{board_id}/lists", response_model=dict)
async def get_board_lists(
    board: BoardDep,
    _membership: BoardMemberDep,
):
    """获取看板的所有列表"""
    lists = await board_list_service.get_board_lists(board.id)
    result = [build_list_response(board_list) for board_list in lists]
    return success(data=result)


# 注意：reorder路由必须放在{list_id}路由之前，否则"reorder"会被解析为list_id
@router.put("/{board_id}/lists/reorder", response_model=dict)
async def reorder_board_lists(
    data: BoardListReorder,
    board: BoardAdminDep,
):
    """批量更新列表排序（仅管理员）"""
    try:
        items = [{"id": item.id, "position": item.position} for item in data.items]
        lists = await board_list_service.reorder_lists(board.id, items)
        result = [build_list_response(board_list) for board_list in lists]
        return success(data=result, message="排序更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.put("/{board_id}/lists/{list_id}", response_model=dict)
async def update_board_list(
    data: BoardListUpdate,
    board_list: BoardListDep,
    _board: BoardAdminDep,  # 用于权限检查
):
    """更新列表（仅管理员）"""
    updated_list = await board_list_service.update_board_list(
        board_list=board_list,
        name=data.name,
    )
    return success(data=build_list_response(updated_list), message="更新成功")


@router.delete("/{board_id}/lists/{list_id}", response_model=dict)
async def delete_board_list(
    board_list: BoardListDep,
    _board: BoardAdminDep,  # 用于权限检查
    current_user: CurrentUser,
):
    """删除列表（仅管理员）"""
    await board_list_service.delete_board_list(board_list, operator=current_user)
    return success(message="删除成功")
