"""看板服务层"""

from app.models import LogModule, LogAction
from app.models.board import Board, BoardList
from app.models.team import Team, TeamMember
from app.models.user import User
from app.repositories.board import (
    BoardListRepository,
    BoardRepository,
    board_list_repository,
    board_repository,
)
from app.services.base import BaseService, ForbiddenError, NotFoundError, ServiceException
from app.services.system_log import SystemLogService


class BoardService(BaseService[BoardRepository]):
    """看板服务"""

    def __init__(self):
        super().__init__()
        self.repository = board_repository

    async def get_board(self, board_id: int) -> Board:
        """获取看板"""
        board = await self.repository.get_by_id(board_id)
        if not board:
            self._raise_not_found("看板")
        return board

    async def get_board_with_creator(self, board_id: int) -> Board:
        """获取看板（包含创建者信息）"""
        board = await self.get_board(board_id)
        await board.fetch_related("creator")
        return board

    async def get_user_boards(
        self,
        user_id: int,
        team_id: int | None = None,
    ) -> list[Board]:
        """获取用户可访问的看板列表"""
        # 获取用户所属的团队ID列表
        user_team_ids = await TeamMember.filter(
            user_id=user_id
        ).values_list("team_id", flat=True)

        if team_id:
            # 检查用户是否有权限访问该团队
            if team_id not in user_team_ids:
                self._raise_forbidden("无权限访问此团队的看板")
            boards = await Board.filter(team_id=team_id).prefetch_related("creator")
        else:
            # 获取用户所有团队的看板
            boards = await Board.filter(
                team_id__in=user_team_ids
            ).prefetch_related("creator")

        return list(boards)

    async def create_board(
        self,
        name: str,
        description: str | None,
        team_id: int,
        creator: User,
    ) -> Board:
        """创建看板"""
        from app.services.permission import permission_service

        # 检查团队是否存在
        team = await Team.get_or_none(id=team_id)
        if not team:
            self._raise_not_found("团队")

        # 检查用户是否是团队成员
        membership = await TeamMember.get_or_none(team_id=team_id, user_id=creator.id)
        if not membership:
            self._raise_forbidden("无权限在此团队创建看板")

        # 创建看板
        board = await self.repository.create(
            name=name,
            description=description,
            team_id=team_id,
            creator_id=creator.id,
        )

        # 设置创建者权限
        await permission_service.handle_board_created(creator.id, board.id)

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.BOARD,
            action=LogAction.CREATE,
            description=f"创建看板 {board.name}",
            operator=creator,
            target_type="board",
            target_id=board.id,
            new_value={
                "name": board.name,
                "description": board.description,
                "team_id": team_id,
            },
        )

        board.creator = creator
        return board

    async def update_board(
        self,
        board_id: int,
        name: str | None = None,
        description: str | None = None,
        operator: User | None = None,
    ) -> Board:
        """更新看板信息"""
        board = await self.get_board(board_id)

        # 记录变更前的值
        old_value = {
            "name": board.name,
            "description": board.description,
        }

        update_data = {}
        if name is not None:
            update_data["name"] = name
        if description is not None:
            update_data["description"] = description

        if update_data:
            board = await self.repository.update(board, **update_data)

            # 记录审计日志
            new_value = {
                "name": board.name,
                "description": board.description,
            }
            await SystemLogService.log(
                module=LogModule.BOARD,
                action=LogAction.UPDATE,
                description=f"修改看板 {board.name} 的信息",
                operator=operator,
                target_type="board",
                target_id=board.id,
                old_value=old_value,
                new_value=new_value,
            )

        return board

    async def delete_board(self, board_id: int, operator: User) -> None:
        """删除看板（移入回收站，保留完整数据，不释放 blob 引用）"""
        from tortoise.transactions import in_transaction
        from app.services.permission import permission_service
        from app.services.trash import trash_service, serialize_task_for_trash
        from app.models.task import Task
        from app.models.trash import TrashType

        board = await self.get_board(board_id)
        board_name = board.name
        team_id = board.team_id

        # 批量查询所有列表和任务
        lists = await BoardList.filter(board_id=board_id).all()
        list_ids = [lst.id for lst in lists]
        tasks = await Task.filter(list_id__in=list_ids).all() if list_ids else []
        tasks_by_list = {}
        for task in tasks:
            tasks_by_list.setdefault(task.list_id, []).append(task)

        # 序列化数据
        lists_data = []
        for lst in lists:
            tasks_data = [await serialize_task_for_trash(task, include_image_ids=True) for task in tasks_by_list.get(lst.id, [])]
            lists_data.append({"name": lst.name, "position": lst.position, "tasks": tasks_data})

        board_data = {"name": board.name, "description": board.description, "team_id": team_id, "creator_id": board.creator_id, "lists": lists_data}

        async with in_transaction() as connection:
            await trash_service.add_to_trash(
                item_type=TrashType.BOARD, item_id=board_id, item_data=board_data,
                team_id=team_id, deleted_by=operator,
            )
            await board.delete(using_db=connection)
            # 注意：不释放 blob 引用，等永久删除时再释放
            await permission_service.cleanup_board_permissions(board_id)

        # 记录审计日志
        await SystemLogService.log(
            module=LogModule.BOARD,
            action=LogAction.DELETE,
            description=f"删除看板 {board_name}",
            operator=operator,
            target_type="board",
            target_id=board_id,
        )

    async def check_member_permission(
        self,
        board: Board,
        user_id: int,
    ) -> TeamMember:
        """检查用户是否是看板所属团队的成员"""
        membership = await TeamMember.get_or_none(
            team_id=board.team_id,
            user_id=user_id,
        )
        if not membership:
            self._raise_forbidden("无权限访问此看板")
        return membership


class BoardListService(BaseService[BoardListRepository]):
    """看板列表服务"""

    def __init__(self):
        super().__init__()
        self.repository = board_list_repository

    async def get_board_list(self, list_id: int, board_id: int) -> BoardList:
        """获取列表"""
        board_list = await self.repository.find_one(id=list_id, board_id=board_id)
        if not board_list:
            raise NotFoundError("列表")
        return board_list

    async def get_board_lists(self, board_id: int) -> list[BoardList]:
        """获取看板的所有列表"""
        return await self.repository.get_board_lists(board_id)

    async def create_board_list(
        self,
        board_id: int,
        name: str,
    ) -> BoardList:
        """创建列表"""
        max_position = await self.repository.get_max_position(board_id)
        return await self.repository.create(
            name=name,
            board_id=board_id,
            position=max_position + 1,
        )

    async def update_board_list(
        self,
        board_list: BoardList,
        name: str | None = None,
    ) -> BoardList:
        """更新列表"""
        if name is not None:
            board_list.name = name
            await board_list.save()
        return board_list

    async def delete_board_list(self, board_list: BoardList, operator: User) -> None:
        """删除列表（移入回收站，保留完整数据，不释放 blob 引用）"""
        from tortoise.transactions import in_transaction
        from app.services.trash import trash_service, serialize_task_for_trash
        from app.models.task import Task
        from app.models.trash import TrashType

        board = await board_list.board
        tasks = await Task.filter(list_id=board_list.id).all()
        tasks_data = [await serialize_task_for_trash(task, include_image_ids=True) for task in tasks]

        list_data = {
            "name": board_list.name, "board_id": board_list.board_id,
            "position": board_list.position, "tasks": tasks_data,
        }

        async with in_transaction() as connection:
            await trash_service.add_to_trash(
                item_type=TrashType.LIST, item_id=board_list.id, item_data=list_data,
                team_id=board.team_id, board_id=board_list.board_id, deleted_by=operator,
            )
            await board_list.delete(using_db=connection)
            # 注意：不释放 blob 引用，等永久删除时再释放

    async def reorder_lists(
        self,
        board_id: int,
        items: list[dict],
    ) -> list[BoardList]:
        """批量更新列表排序"""
        # 获取看板的所有列表ID
        list_id_set = await self.repository.get_board_list_ids(board_id)

        # 验证所有提交的ID都属于该看板
        for item in items:
            if item["id"] not in list_id_set:
                raise ServiceException(f"列表ID {item['id']} 不属于此看板")

        # 批量更新position
        await self.repository.bulk_update_positions(items)

        # 返回更新后的列表
        return await self.get_board_lists(board_id)


# 单例实例
board_service = BoardService()
board_list_service = BoardListService()
