"""任务数据访问层"""

from datetime import datetime
from typing import Any

from tortoise.expressions import Q
from tortoise.transactions import in_transaction

from app.models.task import Task, TaskComment, TaskItem, TaskLog, TaskLogType
from app.repositories.base import BaseRepository, PaginationResult


class TaskRepository(BaseRepository[Task]):
    """任务仓储"""

    model_class = Task

    async def get_list_tasks(
        self,
        list_id: int,
        include_relations: bool = True,
    ) -> list[Task]:
        """获取列表中的任务"""
        query = self._get_queryset().filter(list_id=list_id)
        if include_relations:
            query = query.prefetch_related("assignee", "creator")
        return await query.order_by("position")

    async def get_board_tasks(
        self,
        board_id: int,
        include_relations: bool = True,
    ) -> list[Task]:
        """获取看板中的所有任务"""
        query = self._get_queryset().filter(board_id=board_id)
        if include_relations:
            query = query.prefetch_related("assignee", "creator", "list")
        return await query.order_by("list_id", "position")

    async def get_task_with_details(self, task_id: int) -> Task | None:
        """获取任务详情（包含关联数据）"""
        return await Task.get_or_none(id=task_id).prefetch_related(
            "assignee", "creator", "list", "board", "items", "participants"
        )

    async def get_user_assigned_tasks(
        self,
        user_id: int,
        board_id: int | None = None,
    ) -> list[Task]:
        """获取分配给用户的任务"""
        filters: dict[str, Any] = {"assignee_id": user_id}
        if board_id:
            filters["board_id"] = board_id
        return await self.find_many(
            filters=filters,
            order_by=["priority", "-created_at"],
        )

    async def get_max_position(self, list_id: int) -> int:
        """获取列表中任务的最大位置"""
        task = await self._get_queryset().filter(
            list_id=list_id
        ).order_by("-position").first()
        return task.position if task else 0

    async def update_positions(
        self,
        list_id: int,
        start_position: int,
        increment: int = 1,
    ) -> None:
        """批量更新任务位置"""
        async with in_transaction() as connection:
            await Task.filter(
                list_id=list_id,
                position__gte=start_position,
            ).using_db(connection).update(position=Task.position + increment)

    async def move_task(
        self,
        task: Task,
        target_list_id: int,
        target_position: int,
    ) -> Task:
        """移动任务到指定位置"""
        async with in_transaction() as connection:
            old_list_id = task.list_id
            old_position = task.position

            # 如果是同列表移动
            if old_list_id == target_list_id:
                if target_position > old_position:
                    # 向下移动：中间任务位置-1
                    await Task.filter(
                        list_id=target_list_id,
                        position__gt=old_position,
                        position__lte=target_position,
                    ).using_db(connection).update(position=Task.position - 1)
                else:
                    # 向上移动：中间任务位置+1
                    await Task.filter(
                        list_id=target_list_id,
                        position__gte=target_position,
                        position__lt=old_position,
                    ).using_db(connection).update(position=Task.position + 1)
            else:
                # 跨列表移动
                # 原列表：后续任务位置-1
                await Task.filter(
                    list_id=old_list_id,
                    position__gt=old_position,
                ).using_db(connection).update(position=Task.position - 1)
                # 目标列表：目标位置及之后的任务位置+1
                await Task.filter(
                    list_id=target_list_id,
                    position__gte=target_position,
                ).using_db(connection).update(position=Task.position + 1)
                task.list_id = target_list_id

            task.position = target_position
            await task.save(using_db=connection)

        return task


class TaskItemRepository(BaseRepository[TaskItem]):
    """任务清单项仓储"""

    model_class = TaskItem

    async def get_task_items(self, task_id: int) -> list[TaskItem]:
        """获取任务的清单项"""
        return await self.find_many(
            filters={"task_id": task_id},
            order_by="position",
        )

    async def get_max_position(self, task_id: int) -> int:
        """获取清单项的最大位置"""
        item = await self._get_queryset().filter(
            task_id=task_id
        ).order_by("-position").first()
        return item.position if item else 0


class TaskCommentRepository(BaseRepository[TaskComment]):
    """任务评论仓储"""

    model_class = TaskComment

    async def get_task_comments(
        self,
        task_id: int,
        include_user: bool = True,
    ) -> list[TaskComment]:
        """获取任务评论"""
        query = self._get_queryset().filter(task_id=task_id)
        if include_user:
            query = query.prefetch_related("user")
        return await query.order_by("created_at")


class TaskLogRepository(BaseRepository[TaskLog]):
    """任务日志仓储"""

    model_class = TaskLog

    async def get_task_logs(
        self,
        task_id: int,
        include_user: bool = True,
    ) -> list[TaskLog]:
        """获取任务日志"""
        query = self._get_queryset().filter(task_id=task_id)
        if include_user:
            query = query.prefetch_related("user")
        return await query.order_by("-created_at")

    async def create_log(
        self,
        task_id: int,
        user_id: int | None,
        log_type: TaskLogType,
        content: str,
        old_value: str | None = None,
        new_value: str | None = None,
        duration_days: int | None = None,
        using_db=None,
    ) -> TaskLog:
        """创建任务日志"""
        if using_db is not None:
            return await TaskLog.create(
                task_id=task_id,
                user_id=user_id,
                log_type=log_type,
                content=content,
                old_value=old_value,
                new_value=new_value,
                duration_days=duration_days,
                using_db=using_db,
            )
        return await self.create(
            task_id=task_id,
            user_id=user_id,
            log_type=log_type,
            content=content,
            old_value=old_value,
            new_value=new_value,
            duration_days=duration_days,
        )


# 单例实例
task_repository = TaskRepository()
task_item_repository = TaskItemRepository()
task_comment_repository = TaskCommentRepository()
task_log_repository = TaskLogRepository()
