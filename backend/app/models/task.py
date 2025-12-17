"""任务数据模型"""

from enum import Enum

from tortoise import fields
from tortoise.models import Model


class TaskPriority(str, Enum):
    """任务优先级枚举"""
    NONE = "none"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Task(Model):
    """任务模型"""

    id = fields.IntField(pk=True)
    title = fields.CharField(max_length=200, description="任务标题")
    description = fields.TextField(null=True, description="任务描述（富文本）")
    list = fields.ForeignKeyField(
        "models.BoardList",
        related_name="tasks",
        on_delete=fields.CASCADE,
        description="所属列表"
    )
    board = fields.ForeignKeyField(
        "models.Board",
        related_name="tasks",
        on_delete=fields.CASCADE,
        description="所属看板（冗余字段便于查询）"
    )
    position = fields.IntField(default=0, description="排序位置")
    priority = fields.CharEnumField(
        TaskPriority,
        default=TaskPriority.NONE,
        description="优先级"
    )
    due_date = fields.DatetimeField(null=True, description="截止日期")
    original_due_date = fields.DatetimeField(null=True, description="原始截止日期（用于计算是否延期）")
    assignee = fields.ForeignKeyField(
        "models.User",
        related_name="assigned_tasks",
        on_delete=fields.SET_NULL,
        null=True,
        description="负责人"
    )
    creator = fields.ForeignKeyField(
        "models.User",
        related_name="created_tasks",
        on_delete=fields.CASCADE,
        description="创建者"
    )
    completed = fields.BooleanField(default=False, description="是否完成")
    completed_at = fields.DatetimeField(null=True, description="完成时间")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    # 多对多关系：任务-参与人
    participants: fields.ManyToManyRelation["User"] = fields.ManyToManyField(
        "models.User",
        related_name="participated_tasks",
        through="task_participants",
        description="参与人"
    )

    class Meta:
        table = "tasks"
        table_description = "任务表"
        ordering = ["position"]

    def __str__(self) -> str:
        return f"Task({self.title})"


class TaskItem(Model):
    """子任务/检查项模型"""

    id = fields.IntField(pk=True)
    title = fields.CharField(max_length=200, description="子任务标题")
    completed = fields.BooleanField(default=False, description="是否完成")
    completed_at = fields.DatetimeField(null=True, description="完成时间")
    position = fields.IntField(default=0, description="排序位置")
    task = fields.ForeignKeyField(
        "models.Task",
        related_name="items",
        on_delete=fields.CASCADE,
        description="所属任务"
    )
    creator_id = fields.IntField(null=True, description="创建者ID")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "task_items"
        table_description = "子任务表"
        ordering = ["completed", "position"]

    def __str__(self) -> str:
        return f"TaskItem({self.title})"


class TaskComment(Model):
    """任务评论模型"""

    id = fields.IntField(pk=True)
    content = fields.TextField(description="评论内容")
    task = fields.ForeignKeyField(
        "models.Task",
        related_name="comments",
        on_delete=fields.CASCADE,
        description="所属任务"
    )
    user = fields.ForeignKeyField(
        "models.User",
        related_name="task_comments",
        on_delete=fields.CASCADE,
        description="评论者"
    )
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")
    updated_at = fields.DatetimeField(auto_now=True, description="更新时间")

    class Meta:
        table = "task_comments"
        table_description = "任务评论表"
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"TaskComment(task={self.task_id}, user={self.user_id})"


class TaskLogType(str, Enum):
    """任务日志类型枚举"""
    TASK_CREATED = "task_created"  # 创建任务
    TASK_COMPLETED = "task_completed"  # 完成任务
    TASK_REOPENED = "task_reopened"  # 重开任务
    TITLE_CHANGED = "title_changed"  # 修改标题
    DESCRIPTION_CHANGED = "description_changed"  # 修改描述
    ITEM_ADDED = "item_added"  # 添加子任务
    ITEM_UPDATED = "item_updated"  # 编辑子任务
    ITEM_COMPLETED = "item_completed"  # 完成子任务
    ITEM_UNCOMPLETED = "item_uncompleted"  # 取消完成子任务
    ITEM_DELETED = "item_deleted"  # 删除子任务
    ITEM_REORDERED = "item_reordered"  # 子任务排序变更
    ASSIGNEE_CHANGED = "assignee_changed"  # 更改负责人
    DUE_DATE_CHANGED = "due_date_changed"  # 更改截止日期
    DUE_DATE_POSTPONED = "due_date_postponed"  # 延期截止日期
    PRIORITY_CHANGED = "priority_changed"  # 更改优先级
    LIST_CHANGED = "list_changed"  # 移动列表
    PARTICIPANT_ADDED = "participant_added"  # 添加参与人
    PARTICIPANT_REMOVED = "participant_removed"  # 移除参与人  # 移除参与人


class TaskLog(Model):
    """任务操作日志模型"""

    id = fields.IntField(pk=True)
    task = fields.ForeignKeyField(
        "models.Task",
        related_name="logs",
        on_delete=fields.CASCADE,
        description="所属任务"
    )
    log_type = fields.CharEnumField(
        TaskLogType,
        description="日志类型"
    )
    content = fields.CharField(max_length=500, description="日志内容")
    old_value = fields.CharField(max_length=200, null=True, description="变更前的值")
    new_value = fields.CharField(max_length=200, null=True, description="变更后的值")
    duration_days = fields.IntField(null=True, description="耗时天数（完成类日志）")
    user = fields.ForeignKeyField(
        "models.User",
        related_name="task_logs",
        on_delete=fields.SET_NULL,
        null=True,
        description="操作人"
    )
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "task_logs"
        table_description = "任务操作日志表"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"TaskLog({self.log_type}, task={self.task_id})"


class FileBlob(Model):
    """文件内容存储（按SHA256去重）"""

    id = fields.IntField(pk=True)
    sha256 = fields.CharField(max_length=64, unique=True, index=True, description="SHA256哈希")
    content_type = fields.CharField(max_length=100, description="MIME类型（便于识别维护）")
    data = fields.BinaryField(description="文件内容")
    size = fields.IntField(description="文件大小（字节）")
    ref_count = fields.IntField(default=1, description="引用计数")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "file_blobs"
        table_description = "文件内容存储表（去重）"

    def __str__(self) -> str:
        return f"FileBlob({self.sha256[:8]}...)"


class TaskImage(Model):
    """任务描述图片模型（存储在富文本编辑器中的图片）"""

    id = fields.IntField(pk=True)
    task = fields.ForeignKeyField(
        "models.Task",
        related_name="images",
        on_delete=fields.CASCADE,
        description="所属任务"
    )
    filename = fields.CharField(max_length=255, description="原始文件名")
    content_type = fields.CharField(max_length=100, description="MIME类型")
    blob = fields.ForeignKeyField(
        "models.FileBlob",
        related_name="task_images",
        on_delete=fields.RESTRICT,
        description="文件内容"
    )
    size = fields.IntField(description="文件大小（字节）")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "task_images"
        table_description = "任务描述图片表"
        indexes = [("task_id",)]

    def __str__(self) -> str:
        return f"TaskImage({self.filename})"


class Attachment(Model):
    """评论附件模型"""

    id = fields.IntField(pk=True)
    comment = fields.ForeignKeyField(
        "models.TaskComment",
        related_name="attachments",
        on_delete=fields.CASCADE,
        description="所属评论"
    )
    filename = fields.CharField(max_length=255, description="原始文件名")
    content_type = fields.CharField(max_length=100, description="MIME类型")
    blob = fields.ForeignKeyField(
        "models.FileBlob",
        related_name="attachments",
        on_delete=fields.RESTRICT,
        description="文件内容"
    )
    size = fields.IntField(description="文件大小（字节）")
    created_at = fields.DatetimeField(auto_now_add=True, description="创建时间")

    class Meta:
        table = "attachments"
        table_description = "评论附件表"
        indexes = [("comment_id",)]

    def __str__(self) -> str:
        return f"Attachment({self.filename})"


# 导入用于类型提示
from app.models.user import User  # noqa: E402, F401
