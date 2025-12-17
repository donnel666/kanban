"""看板数据模型"""

from tortoise import fields
from tortoise.models import Model


class Board(Model):
    """看板模型"""

    id = fields.IntField(pk=True)
    name = fields.CharField(max_length=100, description="看板名称")
    description = fields.TextField(null=True, description="看板描述")
    team = fields.ForeignKeyField(
        "models.Team",
        related_name="boards",
        on_delete=fields.CASCADE,
        description="所属团队"
    )
    creator = fields.ForeignKeyField(
        "models.User",
        related_name="created_boards",
        on_delete=fields.CASCADE,
        description="创建者"
    )
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "boards"
        table_description = "看板表"

    def __str__(self) -> str:
        return f"Board({self.name})"


class BoardList(Model):
    """看板列表模型（泳道）"""

    id = fields.IntField(pk=True)
    name = fields.CharField(max_length=100, description="列表名称")
    board = fields.ForeignKeyField(
        "models.Board",
        related_name="lists",
        on_delete=fields.CASCADE,
        description="所属看板"
    )
    position = fields.IntField(default=0, description="排序位置")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "board_lists"
        table_description = "看板列表表"
        ordering = ["position"]

    def __str__(self) -> str:
        return f"BoardList({self.name})"
