"""垃圾回收站模型"""

from enum import Enum
from tortoise import fields, Model


class TrashType(str, Enum):
    """回收站项目类型"""
    BOARD = "board"
    LIST = "list"
    TASK = "task"


class TrashItem(Model):
    """回收站项目模型"""

    id = fields.IntField(pk=True)
    item_type = fields.CharEnumField(TrashType, description="项目类型")
    item_id = fields.IntField(description="原始项目ID")
    item_data = fields.JSONField(description="项目数据快照")
    team_id = fields.IntField(description="所属团队ID")
    board_id = fields.IntField(null=True, description="所属看板ID")
    deleted_by = fields.ForeignKeyField(
        "models.User",
        related_name="deleted_items",
        on_delete=fields.CASCADE,
        description="删除者"
    )
    deleted_at = fields.DatetimeField(auto_now_add=True, description="删除时间")

    class Meta:
        table = "trash_items"
        table_description = "回收站表"
        ordering = ["-deleted_at"]

    def __str__(self) -> str:
        return f"TrashItem({self.item_type}:{self.item_id})"
