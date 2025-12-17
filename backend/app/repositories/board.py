"""看板数据访问层"""

from tortoise.expressions import Q
from tortoise.functions import Max
from tortoise.transactions import in_transaction

from app.models.board import Board, BoardList
from app.repositories.base import BaseRepository


class BoardRepository(BaseRepository[Board]):
    """看板仓储"""

    model_class = Board

    async def get_team_boards(
        self,
        team_id: int,
        include_relations: bool = True,
    ) -> list[Board]:
        """获取团队的看板列表"""
        query = self._get_queryset().filter(team_id=team_id)
        if include_relations:
            query = query.prefetch_related("creator", "team")
        return await query.order_by("-created_at")

    async def get_user_boards(
        self,
        user_id: int,
        team_ids: list[int],
    ) -> list[Board]:
        """获取用户可访问的看板列表（通过团队成员关系）"""
        return await self._get_queryset().filter(
            team_id__in=team_ids
        ).prefetch_related("team", "creator").order_by("-created_at")

    async def get_board_with_relations(self, board_id: int) -> Board | None:
        """获取看板及其关联数据"""
        return await Board.get_or_none(id=board_id).prefetch_related(
            "team", "creator", "lists"
        )

    async def find_by_name_in_team(
        self,
        name: str,
        team_id: int,
    ) -> Board | None:
        """在团队中根据名称查找看板"""
        return await self.find_one(name=name, team_id=team_id)

    async def count_team_boards(self, team_id: int) -> int:
        """统计团队看板数量"""
        return await self.count(team_id=team_id)


class BoardListRepository(BaseRepository[BoardList]):
    """看板列表仓储"""

    model_class = BoardList

    async def get_board_lists(self, board_id: int) -> list[BoardList]:
        """获取看板的所有列表（按位置排序）"""
        return await self._get_queryset().filter(board_id=board_id).order_by("position")

    async def get_max_position(self, board_id: int) -> int:
        """获取看板列表的最大位置"""
        result = await BoardList.filter(board_id=board_id).annotate(
            max_pos=Max("position")
        ).values_list("max_pos", flat=True)
        return (result[0] or 0) if result else 0

    async def get_board_list_ids(self, board_id: int) -> set[int]:
        """获取看板的所有列表ID集合"""
        ids = await BoardList.filter(board_id=board_id).values_list("id", flat=True)
        return set(ids)

    async def bulk_update_positions(
        self,
        items: list[dict],
    ) -> None:
        """批量更新列表位置"""
        async with in_transaction() as connection:
            for item in items:
                await BoardList.filter(id=item["id"]).using_db(connection).update(position=item["position"])


# 单例实例
board_repository = BoardRepository()
board_list_repository = BoardListRepository()
