"""任务相关的请求/响应模式"""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.task import TaskPriority, TaskLogType
from app.schemas.user import UserResponse


class TaskCreate(BaseModel):
    """创建任务请求"""
    title: str = Field(..., min_length=1, max_length=200, description="任务标题")
    description: str | None = Field(None, description="任务描述")
    list_id: int = Field(..., description="所属列表ID")
    priority: TaskPriority = Field(default=TaskPriority.NONE, description="优先级")
    due_date: datetime | None = Field(None, description="截止日期")
    assignee_id: int | None = Field(None, description="负责人ID")
    participant_ids: list[int] | None = Field(None, description="参与人ID列表")


class TaskUpdate(BaseModel):
    """更新任务请求"""
    title: str | None = Field(None, min_length=1, max_length=200, description="任务标题")
    description: str | None = Field(None, description="任务描述")
    list_id: int | None = Field(None, description="所属列表ID")
    priority: TaskPriority | None = Field(None, description="优先级")
    due_date: datetime | None = Field(None, description="截止日期")
    assignee_id: int | None = Field(None, description="负责人ID")
    participant_ids: list[int] | None = Field(None, description="参与人ID列表")


class TaskResponse(BaseModel):
    """任务响应"""
    id: int = Field(..., description="任务ID")
    title: str = Field(..., description="任务标题")
    description: str | None = Field(None, description="任务描述")
    list_id: int = Field(..., description="所属列表ID")
    board_id: int = Field(..., description="所属看板ID")
    position: int = Field(..., description="排序位置")
    priority: TaskPriority = Field(..., description="优先级")
    due_date: datetime | None = Field(None, description="截止日期")
    original_due_date: datetime | None = Field(None, description="原始截止日期")
    assignee_id: int | None = Field(None, description="负责人ID")
    creator_id: int = Field(..., description="创建者ID")
    completed: bool = Field(default=False, description="是否完成")
    completed_at: datetime | None = Field(None, description="完成时间")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")


class TaskItemResponse(BaseModel):
    """子任务响应"""
    id: int = Field(..., description="子任务ID")
    title: str = Field(..., description="子任务标题")
    completed: bool = Field(..., description="是否完成")
    completed_at: datetime | None = Field(None, description="完成时间")
    position: int = Field(..., description="排序位置")
    task_id: int = Field(..., description="所属任务ID")
    creator_id: int | None = Field(None, description="创建者ID")
    created_at: datetime = Field(..., description="创建时间")


class TaskItemCreate(BaseModel):
    """创建子任务请求"""
    title: str = Field(..., min_length=1, max_length=200, description="子任务标题")


class TaskItemUpdate(BaseModel):
    """更新子任务请求"""
    title: str | None = Field(None, min_length=1, max_length=200, description="子任务标题")
    completed: bool | None = Field(None, description="是否完成")


class TaskLogResponse(BaseModel):
    """任务日志响应"""
    id: int = Field(..., description="日志ID")
    task_id: int = Field(..., description="任务ID")
    log_type: TaskLogType = Field(..., description="日志类型")
    content: str = Field(..., description="日志内容")
    old_value: str | None = Field(None, description="旧值")
    new_value: str | None = Field(None, description="新值")
    duration_days: int | None = Field(None, description="耗时天数")
    user_id: int | None = Field(None, description="操作人ID")
    user: UserResponse | None = Field(None, description="操作人信息")
    created_at: datetime = Field(..., description="创建时间")


class TaskWithRelationsResponse(TaskResponse):
    """任务响应（含关联信息）"""
    assignee: UserResponse | None = Field(None, description="负责人信息")
    creator: UserResponse = Field(..., description="创建者信息")
    items: list[TaskItemResponse] = Field(default_factory=list, description="子任务列表")
    participants: list[UserResponse] = Field(default_factory=list, description="参与人列表")
    logs: list[TaskLogResponse] = Field(default_factory=list, description="操作日志列表")


class TaskReorderItem(BaseModel):
    """任务排序项"""
    id: int = Field(..., description="任务ID")
    list_id: int = Field(..., description="目标列表ID")
    position: int = Field(..., ge=0, description="新排序位置")


class TaskReorder(BaseModel):
    """批量更新任务排序请求"""
    items: list[TaskReorderItem] = Field(..., min_length=1, description="排序项列表")


class TaskItemReorderItem(BaseModel):
    """子任务排序项"""
    id: int = Field(..., description="子任务ID")
    position: int = Field(..., ge=0, description="新排序位置")


class TaskItemReorder(BaseModel):
    """批量更新子任务排序请求"""
    items: list[TaskItemReorderItem] = Field(..., min_length=1, description="排序项列表")


class TaskImageResponse(BaseModel):
    """任务图片响应"""
    id: int = Field(..., description="图片ID")
    task_id: int = Field(..., description="所属任务ID")
    filename: str = Field(..., description="原始文件名")
    content_type: str = Field(..., description="MIME类型")
    size: int = Field(..., description="文件大小（字节）")
    created_at: datetime = Field(..., description="创建时间")
