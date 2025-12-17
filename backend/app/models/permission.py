# 权限管理模型

from tortoise import fields
from tortoise.models import Model


class CasbinRule(Model):
    """Casbin 策略存储模型"""

    id = fields.IntField(pk=True)
    ptype = fields.CharField(max_length=10, description="策略类型: p, g, g2")
    v0 = fields.CharField(max_length=255, null=True, description="策略字段0")
    v1 = fields.CharField(max_length=255, null=True, description="策略字段1")
    v2 = fields.CharField(max_length=255, null=True, description="策略字段2")
    v3 = fields.CharField(max_length=255, null=True, description="策略字段3")
    v4 = fields.CharField(max_length=255, null=True, description="策略字段4")
    v5 = fields.CharField(max_length=255, null=True, description="策略字段5")

    class Meta:
        table = "casbin_rules"
        table_description = "Casbin 权限策略表"
        indexes = [
            ("ptype", "v0"),  # 常用查询：按用户ID查找角色
            ("ptype", "v0", "v1", "v2"),  # 精确匹配：按用户、角色、域查找
            ("ptype", "v1", "v2"),  # 反向查询：按角色和域查找用户
        ]

    def __str__(self) -> str:
        return f"CasbinRule({self.ptype}, {self.v0}, {self.v1}, {self.v2})"


class ResourceOwner(Model):
    """资源创建者/所有者记录模型"""

    id = fields.IntField(pk=True)
    user_id = fields.IntField(description="用户ID")
    resource_type = fields.CharField(
        max_length=50, description="资源类型: team, board, task, subtask"
    )
    resource_id = fields.IntField(description="资源ID")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "resource_owners"
        table_description = "资源所有者表"
        unique_together = [("user_id", "resource_type", "resource_id")]

    def __str__(self) -> str:
        return f"ResourceOwner({self.user_id}, {self.resource_type}, {self.resource_id})"
