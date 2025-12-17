# 系统操作日志模型

from enum import Enum
from tortoise import fields, Model


class LogModule(str, Enum):
    """日志模块"""
    SYSTEM = "system"  # 系统
    USER = "user"  # 用户
    TEAM = "team"  # 团队
    BOARD = "board"  # 看板
    TASK = "task"  # 任务
    TRASH = "trash"  # 回收站


class LogAction(str, Enum):
    """操作动作"""
    LOGIN = "login"  # 登录
    LOGOUT = "logout"  # 登出
    CREATE = "create"  # 创建
    UPDATE = "update"  # 修改
    DELETE = "delete"  # 删除
    ENABLE = "enable"  # 启用
    DISABLE = "disable"  # 禁用
    RESET_PASSWORD = "reset_password"  # 重置密码
    ADD_MEMBER = "add_member"  # 添加成员
    REMOVE_MEMBER = "remove_member"  # 移除成员
    CHANGE_ROLE = "change_role"  # 修改角色
    RESTORE = "restore"  # 恢复
    EMPTY = "empty"  # 清空


class LogStatus(str, Enum):
    """操作状态"""
    SUCCESS = "success"  # 成功
    FAILURE = "failure"  # 失败


class SystemLog(Model):
    """系统操作日志模型"""

    id = fields.IntField(pk=True)
    # 操作分类
    module = fields.CharEnumField(LogModule, description="操作模块")
    action = fields.CharEnumField(LogAction, description="操作动作")
    status = fields.CharEnumField(LogStatus, default=LogStatus.SUCCESS, description="操作状态")
    # 操作描述
    description = fields.CharField(max_length=500, description="操作描述")
    # 操作人ID（关联查询获取名称）
    operator_id = fields.IntField(null=True, description="操作人ID")
    # 目标资源（类型: task/team/user/board）
    target_type = fields.CharField(max_length=50, null=True, description="目标资源类型")
    target_id = fields.IntField(null=True, description="目标资源ID")
    # 变更信息
    old_value = fields.JSONField(null=True, description="变更前的值")
    new_value = fields.JSONField(null=True, description="变更后的值")
    # 额外信息
    extra = fields.JSONField(null=True, description="额外信息")
    # 时间
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "system_logs"
        table_description = "系统操作日志表"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"SystemLog({self.module}/{self.action}, operator={self.operator_id})"
