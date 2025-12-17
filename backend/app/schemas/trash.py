"""垃圾回收站相关的 Pydantic 模型"""

from datetime import datetime

from pydantic import BaseModel

from app.models.trash import TrashItem, TrashType


class TrashItemResponse(BaseModel):
    """回收站项目响应"""
    id: int
    item_type: TrashType
    item_id: int
    item_data: dict
    team_id: int
    board_id: int | None
    deleted_by_id: int
    deleted_by_name: str
    deleted_at: datetime

    @classmethod
    def from_orm_with_user(cls, item: TrashItem) -> "TrashItemResponse":
        """从ORM模型创建响应对象

        注意：调用此方法前必须预加载 deleted_by 关系

        Args:
            item: 回收站项目（需要预加载 deleted_by）

        Returns:
            响应对象
        """
        deleted_by = item.deleted_by
        return cls(
            id=item.id,
            item_type=item.item_type,
            item_id=item.item_id,
            item_data=item.item_data,
            team_id=item.team_id,
            board_id=item.board_id,
            deleted_by_id=deleted_by.id,
            deleted_by_name=deleted_by.display_name or deleted_by.username,
            deleted_at=item.deleted_at,
        )
