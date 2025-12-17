"""任务服务层"""

from datetime import datetime, timezone
from typing import Any

from tortoise.expressions import F
from tortoise.functions import Max
from tortoise.transactions import in_transaction

from app.models import LogModule, LogAction
from app.models.board import Board, BoardList
from app.models.task import Task, TaskComment, TaskItem, TaskLog, TaskLogType, TaskPriority, TaskImage, Attachment
from app.models.team import TeamMember
from app.models.user import User
from app.repositories.task import (
    TaskCommentRepository,
    TaskItemRepository,
    TaskLogRepository,
    TaskRepository,
    task_comment_repository,
    task_item_repository,
    task_log_repository,
    task_repository,
)
from app.services.base import BaseService, ConflictError, NotFoundError
from app.services.system_log import SystemLogService
from app.utils.html_sanitizer import sanitize_html


def format_date(dt: datetime) -> str:
    """格式化日期为年月日"""
    return f"{dt.year}年{dt.month}月{dt.day}日"


class TaskService(BaseService[TaskRepository]):
    """任务服务"""

    def __init__(self):
        super().__init__()
        self.repository = task_repository

    async def get_task(self, task_id: int, board_id: int | None = None) -> Task:
        """获取任务"""
        task = await self.repository.get_by_id(task_id)
        if not task:
            self._raise_not_found("任务")
        if board_id and task.board_id != board_id:
            self._raise_not_found("任务")
        return task

    async def get_task_with_details(self, task_id: int) -> Task:
        """获取任务详情（包含关联数据）"""
        task = await self.repository.get_task_with_details(task_id)
        if not task:
            self._raise_not_found("任务")
        return task

    async def get_board_tasks(self, board_id: int) -> list[Task]:
        """获取看板的所有任务"""
        return await self.repository.get_board_tasks(board_id)

    async def get_list_tasks(self, list_id: int) -> list[Task]:
        """获取列表的所有任务"""
        return await self.repository.get_list_tasks(list_id)

    async def create_task(
        self,
        board_id: int,
        list_id: int,
        title: str,
        creator: User,
        team_id: int,
        description: str | None = None,
        priority: TaskPriority = TaskPriority.NONE,
        due_date: datetime | None = None,
        assignee_id: int | None = None,
        participant_ids: list[int] | None = None,
    ) -> Task:
        """创建任务
        
        Args:
            board_id: 看板ID
            list_id: 列表ID
            title: 任务标题
            creator: 创建者
            team_id: 团队ID（用于验证成员权限）
            description: 任务描述
            priority: 优先级
            due_date: 截止日期
            assignee_id: 负责人ID
            participant_ids: 参与人ID列表
        """
        from app.services.permission import permission_service

        # 验证列表属于该看板
        board_list = await BoardList.get_or_none(id=list_id, board_id=board_id)
        if not board_list:
            self._raise_bad_request("列表不存在或不属于此看板")

        # 验证负责人是否是团队成员
        if assignee_id:
            membership = await TeamMember.get_or_none(team_id=team_id, user_id=assignee_id)
            if not membership:
                self._raise_bad_request("负责人不是团队成员")

        async with in_transaction() as connection:
            # 新任务排最前：将已有任务position都加1，新任务position为0
            await Task.filter(list_id=list_id).using_db(connection).update(position=F("position") + 1)
            next_position = 0

            # 净化 description 防止 XSS
            sanitized_description = sanitize_html(description) if description else None

            # 创建任务
            task = await Task.create(
                title=title,
                description=sanitized_description,
                list_id=list_id,
                board_id=board_id,
                position=next_position,
                priority=priority,
                due_date=due_date,
                original_due_date=due_date,  # 首次设置时记录原始截止日期
                assignee_id=assignee_id,
                creator_id=creator.id,
                using_db=connection,
            )

            # 关联参与人（排除负责人）
            if participant_ids:
                # 过滤掉负责人
                filtered_participant_ids = [pid for pid in participant_ids if pid != assignee_id]
                # 验证参与人都是团队成员
                if filtered_participant_ids:
                    valid_user_ids = await TeamMember.filter(
                        team_id=team_id, user_id__in=filtered_participant_ids
                    ).using_db(connection).values_list("user_id", flat=True)
                    if valid_user_ids:
                        participants = await User.filter(id__in=valid_user_ids).using_db(connection)
                        await task.participants.add(*participants)

            # 记录创建日志
            await task_log_repository.create_log(
                task_id=task.id,
                user_id=creator.id,
                log_type=TaskLogType.TASK_CREATED,
                content="创建了本任务",
                using_db=connection,
            )

        # 设置创建者权限
        await permission_service.handle_task_created(creator.id, task.id)

        # 记录系统审计日志
        await SystemLogService.log(
            module=LogModule.TASK,
            action=LogAction.CREATE,
            description=f"创建任务 {task.title}",
            operator=creator,
            target_type="task",
            target_id=task.id,
            new_value={
                "title": task.title,
                "board_id": board_id,
                "list_id": list_id,
                "priority": priority.value if priority else None,
            },
        )

        return task

    async def update_task(
        self,
        task_id: int,
        board_id: int,
        user_id: int,
        team_id: int,
        participant_ids: list[int] | None = None,
        **update_data: Any,
    ) -> Task:
        """更新任务
        
        Args:
            task_id: 任务ID
            board_id: 看板ID
            user_id: 操作用户ID
            team_id: 团队ID（用于验证成员权限）
            participant_ids: 参与人ID列表（如果提供则更新）
            **update_data: 其他更新字段
        """
        task = await self.get_task(task_id, board_id)

        async with in_transaction() as connection:
            # 处理标题变更
            if "title" in update_data:
                new_title = update_data["title"]
                if new_title != task.title:
                    await task_log_repository.create_log(
                        task_id=task_id,
                        user_id=user_id,
                        log_type=TaskLogType.TITLE_CHANGED,
                        content=f"标题变更为「{new_title}」",
                        old_value=task.title,
                        new_value=new_title,
                        using_db=connection,
                    )

            # 处理描述变更（先净化再比较）
            if "description" in update_data:
                raw_description = update_data.get("description")
                new_description = sanitize_html(raw_description) if raw_description else ""
                old_description = task.description or ""
                update_data["description"] = new_description if new_description else None
                if new_description != old_description:
                    if new_description and not old_description:
                        content = "添加了任务描述"
                    elif not new_description and old_description:
                        content = "移除了任务描述"
                    else:
                        content = "修改了任务描述"
                    await task_log_repository.create_log(
                        task_id=task_id,
                        user_id=user_id,
                        log_type=TaskLogType.DESCRIPTION_CHANGED,
                        content=content,
                        using_db=connection,
                    )

            # 处理优先级变更
            if "priority" in update_data:
                new_priority = update_data["priority"]
                if new_priority != task.priority:
                    priority_names = {
                        TaskPriority.NONE: "无",
                        TaskPriority.LOW: "低",
                        TaskPriority.MEDIUM: "中",
                        TaskPriority.HIGH: "高",
                    }
                    old_name = priority_names.get(task.priority, str(task.priority))
                    new_name = priority_names.get(new_priority, str(new_priority))
                    await task_log_repository.create_log(
                        task_id=task_id,
                        user_id=user_id,
                        log_type=TaskLogType.PRIORITY_CHANGED,
                        content=f"优先级从「{old_name}」变更为「{new_name}」",
                        old_value=old_name,
                        new_value=new_name,
                        using_db=connection,
                    )

            # 处理列表变更
            if "list_id" in update_data:
                new_list_id = update_data["list_id"]
                if new_list_id != task.list_id:
                    board_list = await BoardList.filter(
                        id=new_list_id, board_id=board_id
                    ).using_db(connection).first()
                    if not board_list:
                        self._raise_bad_request("目标列表不存在或不属于此看板")
                    # 移动到新列表末尾
                    max_position = await Task.filter(list_id=new_list_id).using_db(connection).annotate(
                        max_pos=Max("position")
                    ).values_list("max_pos", flat=True)
                    update_data["position"] = (max_position[0] or 0) + 1 if max_position else 1

            # 处理负责人变更
            if "assignee_id" in update_data:
                new_assignee_id = update_data.get("assignee_id")
                # 处理清除负责人的情况（assignee_id=0 表示清除）
                if new_assignee_id == 0:
                    update_data["assignee_id"] = None
                    new_assignee_id = None
                if new_assignee_id != task.assignee_id:
                    new_assignee = None
                    if new_assignee_id:
                        # 验证负责人是团队成员
                        membership = await TeamMember.filter(
                            team_id=team_id, user_id=new_assignee_id
                        ).using_db(connection).first()
                        if not membership:
                            self._raise_bad_request("负责人不是团队成员")
                        new_assignee = await User.filter(id=new_assignee_id).using_db(connection).first()
                    # 记录负责人变更日志
                    if new_assignee:
                        await task_log_repository.create_log(
                            task_id=task_id,
                            user_id=user_id,
                            log_type=TaskLogType.ASSIGNEE_CHANGED,
                            content=f"{new_assignee.display_name}成为任务负责人",
                            new_value=new_assignee.display_name,
                            using_db=connection,
                        )
                    else:
                        await task_log_repository.create_log(
                            task_id=task_id,
                            user_id=user_id,
                            log_type=TaskLogType.ASSIGNEE_CHANGED,
                            content="移除了任务负责人",
                            using_db=connection,
                        )

            # 处理截止日期变更
            if "due_date" in update_data:
                new_due_date = update_data.get("due_date")
                old_due_date = task.due_date

                # 确保日期比较时时区一致
                def normalize_datetime(dt):
                    """将 datetime 转换为 UTC 时区感知格式"""
                    if dt is None:
                        return None
                    if dt.tzinfo is None:
                        return dt.replace(tzinfo=timezone.utc)
                    return dt.astimezone(timezone.utc)

                normalized_new = normalize_datetime(new_due_date)
                normalized_old = normalize_datetime(old_due_date)

                if normalized_new != normalized_old:
                    # 如果是首次设置截止日期，同时设置原始截止日期
                    if task.original_due_date is None and new_due_date:
                        task.original_due_date = new_due_date
                    # 判断是否是延期操作（新日期比旧日期晚）
                    if normalized_old and normalized_new and normalized_new > normalized_old:
                        postpone_days = (normalized_new - normalized_old).days
                        await task_log_repository.create_log(
                            task_id=task_id,
                            user_id=user_id,
                            log_type=TaskLogType.DUE_DATE_POSTPONED,
                            content=f"延后了{postpone_days}天",
                            old_value=format_date(old_due_date),
                            new_value=format_date(new_due_date),
                            duration_days=postpone_days,
                            using_db=connection,
                        )
                    else:
                        await task_log_repository.create_log(
                            task_id=task_id,
                            user_id=user_id,
                            log_type=TaskLogType.DUE_DATE_CHANGED,
                            content=f"截止日期变更为「{format_date(new_due_date) if new_due_date else '无'}」",
                            old_value=format_date(old_due_date) if old_due_date else None,
                            new_value=format_date(new_due_date) if new_due_date else None,
                            using_db=connection,
                        )

            # 更新基本字段
            for key, value in update_data.items():
                setattr(task, key, value)
            await task.save(using_db=connection)

            # 更新参与人（排除负责人）
            if participant_ids is not None:
                # 获取当前参与人
                await task.fetch_related("participants")
                old_participant_ids = set(p.id for p in task.participants)
                
                # 过滤掉负责人
                filtered_ids = [pid for pid in participant_ids if pid != task.assignee_id]
                new_participant_ids = set(filtered_ids) if filtered_ids else set()
                
                # 计算新增和移除的参与人
                added_ids = new_participant_ids - old_participant_ids
                removed_ids = old_participant_ids - new_participant_ids
                
                # 更新参与人
                await task.participants.clear()
                if new_participant_ids:
                    valid_user_ids = await TeamMember.filter(
                        team_id=team_id, user_id__in=new_participant_ids
                    ).using_db(connection).values_list("user_id", flat=True)
                    if valid_user_ids:
                        participants = await User.filter(id__in=valid_user_ids).using_db(connection)
                        await task.participants.add(*participants)
                
                # 记录新增参与人日志
                if added_ids:
                    added_users = await User.filter(id__in=added_ids).using_db(connection)
                    for added_user in added_users:
                        await task_log_repository.create_log(
                            task_id=task_id,
                            user_id=user_id,
                            log_type=TaskLogType.PARTICIPANT_ADDED,
                            content=f"{added_user.display_name}已加入到本任务",
                            new_value=added_user.display_name,
                            using_db=connection,
                        )
                
                # 记录移除参与人日志
                if removed_ids:
                    removed_users = await User.filter(id__in=removed_ids).using_db(connection)
                    for removed_user in removed_users:
                        await task_log_repository.create_log(
                            task_id=task_id,
                            user_id=user_id,
                            log_type=TaskLogType.PARTICIPANT_REMOVED,
                            content=f"{removed_user.display_name}已从本任务移除",
                            old_value=removed_user.display_name,
                            using_db=connection,
                        )

        # 记录系统审计日志
        operator = await User.get_or_none(id=user_id)
        await SystemLogService.log(
            module=LogModule.TASK,
            action=LogAction.UPDATE,
            description=f"更新任务 {task.title}",
            operator=operator,
            target_type="task",
            target_id=task_id,
        )

        return task

    async def delete_task(self, task_id: int, board_id: int, operator: User) -> None:
        """删除任务（移入回收站，保留完整数据，不释放 blob 引用）"""
        from tortoise.transactions import in_transaction
        from app.services.permission import permission_service
        from app.services.trash import trash_service, serialize_task_for_trash
        from app.models.trash import TrashType

        task = await self.get_task(task_id, board_id)
        task_title = task.title
        board = await task.board

        task_data = await serialize_task_for_trash(task, include_image_ids=True)
        task_data["list_id"] = task.list_id
        task_data["board_id"] = board_id

        subtask_ids = await TaskItem.filter(task_id=task_id).values_list("id", flat=True)

        async with in_transaction() as connection:
            await trash_service.add_to_trash(
                item_type=TrashType.TASK, item_id=task_id, item_data=task_data,
                team_id=board.team_id, board_id=board_id, deleted_by=operator,
            )
            await task.delete(using_db=connection)
            # 注意：不释放 blob 引用，等永久删除时再释放

        # 清理任务及其子任务的 ResourceOwner 记录
        await permission_service.cleanup_task_permissions(task_id)
        for subtask_id in subtask_ids:
            await permission_service.cleanup_subtask_permissions(subtask_id)

        # 记录系统审计日志
        await SystemLogService.log(
            module=LogModule.TASK,
            action=LogAction.DELETE,
            description=f"删除任务 {task_title}",
            operator=operator,
            target_type="task",
            target_id=task_id,
        )

    async def move_task(
        self,
        task_id: int,
        board_id: int,
        target_list_id: int,
        target_position: int,
        user_id: int,
    ) -> Task:
        """移动任务"""
        task = await self.get_task(task_id, board_id)

        # 验证目标列表
        target_list = await BoardList.get_or_none(id=target_list_id, board_id=board_id)
        if not target_list:
            self._raise_bad_request("目标列表不存在或不属于此看板")

        # 如果跨列表移动，记录日志
        old_list_name = None
        if task.list_id != target_list_id:
            old_list = await BoardList.get(id=task.list_id)
            old_list_name = old_list.name
            await task_log_repository.create_log(
                task_id=task_id,
                user_id=user_id,
                log_type=TaskLogType.LIST_CHANGED,
                content=f"从「{old_list.name}」移动到「{target_list.name}」",
                old_value=old_list.name,
                new_value=target_list.name,
            )

            # 记录系统审计日志（仅跨列表移动时记录）
            operator = await User.get_or_none(id=user_id)
            await SystemLogService.log(
                module=LogModule.TASK,
                action=LogAction.UPDATE,
                description=f"移动任务 {task.title} 从「{old_list_name}」到「{target_list.name}」",
                operator=operator,
                target_type="task",
                target_id=task_id,
                old_value={"list": old_list_name},
                new_value={"list": target_list.name},
            )

        # 移动任务
        return await self.repository.move_task(task, target_list_id, target_position)

    async def get_board_tasks_with_relations(self, board_id: int) -> list[Task]:
        """获取看板的所有任务（包含关联数据）"""
        return await Task.filter(board_id=board_id).prefetch_related(
            "assignee", "creator", "items", "participants", "logs", "logs__user"
        ).order_by("list_id", "position")

    async def batch_reorder_tasks(
        self,
        board_id: int,
        tasks_data: list[dict],
    ) -> list[Task]:
        """批量更新任务排序
        
        Args:
            board_id: 看板ID
            tasks_data: 任务排序数据列表，每项包含 id, list_id, position
            
        Returns:
            更新后的任务列表（包含关联数据）
        """
        # 获取看板的所有任务ID和列表ID
        task_ids = await Task.filter(board_id=board_id).values_list("id", flat=True)
        task_id_set = set(task_ids)
        list_ids = await BoardList.filter(board_id=board_id).values_list("id", flat=True)
        list_id_set = set(list_ids)

        # 验证所有提交的任务和列表都属于该看板
        for item in tasks_data:
            if item["id"] not in task_id_set:
                self._raise_bad_request(f"任务ID {item['id']} 不属于此看板")
            if item["list_id"] not in list_id_set:
                self._raise_bad_request(f"列表ID {item['list_id']} 不属于此看板")

        # 批量更新
        async with in_transaction() as connection:
            for item in tasks_data:
                await Task.filter(id=item["id"]).using_db(connection).update(
                    list_id=item["list_id"],
                    position=item["position"],
                )

        # 返回更新后的任务列表
        return await self.get_board_tasks_with_relations(board_id)

    async def update_completion_status(
        self,
        task_id: int,
        user_id: int | None = None,
    ) -> bool:
        """更新任务完成状态"""
        task = await Task.get(id=task_id)
        items = await TaskItem.filter(task_id=task_id)
        just_completed = False
        was_completed = task.completed_at is not None

        if not items:
            task.completed = False
            task.completed_at = None
        elif all(item.completed for item in items):
            if not task.completed:
                task.completed = True
                task.completed_at = datetime.now(timezone.utc)
                just_completed = True
                duration = (task.completed_at - task.created_at).days
                await task_log_repository.create_log(
                    task_id=task_id,
                    user_id=user_id,
                    log_type=TaskLogType.TASK_COMPLETED,
                    content=f"耗时{duration}天完成了本任务",
                    duration_days=duration,
                )
                # 记录系统审计日志
                operator = await User.get_or_none(id=user_id) if user_id else None
                await SystemLogService.log(
                    module=LogModule.TASK,
                    action=LogAction.UPDATE,
                    description=f"完成任务 {task.title}",
                    operator=operator,
                    target_type="task",
                    target_id=task_id,
                    new_value={"completed": True},
                )
        else:
            task.completed = False
            task.completed_at = None
            # 如果之前是完成状态，现在变为未完成，记录重开日志
            if was_completed:
                await task_log_repository.create_log(
                    task_id=task_id,
                    user_id=user_id,
                    log_type=TaskLogType.TASK_REOPENED,
                    content="重新打开了任务",
                )
                # 记录系统审计日志
                operator = await User.get_or_none(id=user_id) if user_id else None
                await SystemLogService.log(
                    module=LogModule.TASK,
                    action=LogAction.UPDATE,
                    description=f"重新打开任务 {task.title}",
                    operator=operator,
                    target_type="task",
                    target_id=task_id,
                    old_value={"completed": True},
                    new_value={"completed": False},
                )

        await task.save()
        return just_completed

    async def manage_participants(
        self,
        task: Task,
        add_ids: list[int] | None = None,
        remove_ids: list[int] | None = None,
    ) -> Task:
        """管理任务参与人"""
        await task.fetch_related("participants")

        if add_ids:
            users = await User.filter(id__in=add_ids)
            for user in users:
                await task.participants.add(user)

        if remove_ids:
            users = await User.filter(id__in=remove_ids)
            for user in users:
                await task.participants.remove(user)

        return task


class TaskItemService(BaseService[TaskItemRepository]):
    """任务清单项服务"""

    def __init__(self):
        super().__init__()
        self.repository = task_item_repository

    async def get_task_items(self, task_id: int) -> list[TaskItem]:
        """获取任务的清单项"""
        return await self.repository.get_task_items(task_id)

    async def create_item(
        self,
        task_id: int,
        title: str,
        creator_id: int | None = None,
    ) -> TaskItem:
        """创建清单项"""
        from app.services.permission import permission_service

        max_position = await self.repository.get_max_position(task_id)
        item = await self.repository.create(
            task_id=task_id,
            title=title,
            position=max_position + 1,
            creator_id=creator_id,
        )

        # 记录添加子任务日志
        if creator_id:
            await task_log_repository.create_log(
                task_id=task_id,
                user_id=creator_id,
                log_type=TaskLogType.ITEM_ADDED,
                content=f"添加了子任务「{title}」",
                new_value=title,
            )
            # 记录系统审计日志
            task = await Task.get(id=task_id)
            operator = await User.get_or_none(id=creator_id)
            await SystemLogService.log(
                module=LogModule.TASK,
                action=LogAction.CREATE,
                description=f"添加子任务「{title}」（任务：{task.title}）",
                operator=operator,
                target_type="task",
                target_id=task_id,
            )

        # 设置创建者权限
        if creator_id:
            await permission_service.handle_subtask_created(creator_id, item.id)

        return item

    async def update_item(
        self,
        item_id: int,
        task_id: int,
        user_id: int | None = None,
        title: str | None = None,
        completed: bool | None = None,
    ) -> TaskItem:
        """更新清单项"""
        item = await TaskItem.get_or_none(id=item_id, task_id=task_id)
        if not item:
            self._raise_not_found("清单项")

        old_title = item.title
        was_completed = item.completed

        if title is not None:
            item.title = title
        if completed is not None:
            item.completed = completed
            if completed:
                item.completed_at = datetime.now(timezone.utc)
            else:
                item.completed_at = None

        await item.save()

        # 记录日志
        if user_id:
            # 标题变更日志
            if title is not None and title != old_title:
                await task_log_repository.create_log(
                    task_id=task_id,
                    user_id=user_id,
                    log_type=TaskLogType.ITEM_UPDATED,
                    content=f"修改了子任务「{old_title}」的标题为「{title}」",
                    old_value=old_title,
                    new_value=title,
                )
            # 完成状态变更日志
            if completed is not None and completed != was_completed:
                task = await Task.get(id=task_id)
                operator = await User.get_or_none(id=user_id)
                if completed:
                    duration = None
                    if item.completed_at and item.created_at:
                        duration = (item.completed_at - item.created_at).days
                    await task_log_repository.create_log(
                        task_id=task_id,
                        user_id=user_id,
                        log_type=TaskLogType.ITEM_COMPLETED,
                        content=f"完成了子任务「{item.title}」" + (f"，耗时{duration}天" if duration else ""),
                        duration_days=duration,
                    )
                    # 记录系统审计日志
                    await SystemLogService.log(
                        module=LogModule.TASK,
                        action=LogAction.UPDATE,
                        description=f"完成子任务「{item.title}」（任务：{task.title}）",
                        operator=operator,
                        target_type="task",
                        target_id=task_id,
                    )
                else:
                    await task_log_repository.create_log(
                        task_id=task_id,
                        user_id=user_id,
                        log_type=TaskLogType.ITEM_UNCOMPLETED,
                        content=f"取消完成子任务「{item.title}」",
                    )
                    # 记录系统审计日志
                    await SystemLogService.log(
                        module=LogModule.TASK,
                        action=LogAction.UPDATE,
                        description=f"取消完成子任务「{item.title}」（任务：{task.title}）",
                        operator=operator,
                        target_type="task",
                        target_id=task_id,
                    )

        return item

    async def delete_item(self, item_id: int, task_id: int, user_id: int | None = None) -> None:
        """删除清单项"""
        from app.services.permission import permission_service

        item = await TaskItem.get_or_none(id=item_id, task_id=task_id)
        if not item:
            self._raise_not_found("清单项")

        item_title = item.title
        await item.delete()

        # 记录删除子任务日志
        if user_id:
            await task_log_repository.create_log(
                task_id=task_id,
                user_id=user_id,
                log_type=TaskLogType.ITEM_DELETED,
                content=f"删除了子任务「{item_title}」",
                old_value=item_title,
            )
            # 记录系统审计日志
            task = await Task.get(id=task_id)
            operator = await User.get_or_none(id=user_id)
            await SystemLogService.log(
                module=LogModule.TASK,
                action=LogAction.DELETE,
                description=f"删除子任务「{item_title}」（任务：{task.title}）",
                operator=operator,
                target_type="task",
                target_id=task_id,
            )

        # 清理子任务的 ResourceOwner 记录
        await permission_service.cleanup_subtask_permissions(item_id)

    async def reorder_items(
        self,
        task_id: int,
        items_data: list[dict],
        user_id: int | None = None,
    ) -> list[TaskItem]:
        """批量更新子任务排序

        Args:
            task_id: 任务ID
            items_data: 子任务排序数据列表，每项包含 id, position
            user_id: 操作用户ID

        Returns:
            更新后的子任务列表
        """
        # 获取任务的所有子任务ID
        item_ids = await TaskItem.filter(task_id=task_id).values_list("id", flat=True)
        item_id_set = set(item_ids)

        # 验证所有提交的子任务都属于该任务
        for item in items_data:
            if item["id"] not in item_id_set:
                self._raise_bad_request(f"子任务ID {item['id']} 不属于此任务")

        # 批量更新 position
        async with in_transaction() as connection:
            for item in items_data:
                await TaskItem.filter(id=item["id"]).using_db(connection).update(
                    position=item["position"]
                )

        # 记录排序变更日志
        if user_id:
            await task_log_repository.create_log(
                task_id=task_id,
                user_id=user_id,
                log_type=TaskLogType.ITEM_REORDERED,
                content="调整了子任务顺序",
            )

        # 返回更新后的子任务列表
        return await TaskItem.filter(task_id=task_id).order_by("completed", "position")


class TaskCommentService(BaseService[TaskCommentRepository]):
    """任务评论服务"""

    def __init__(self):
        super().__init__()
        self.repository = task_comment_repository

    async def get_task_comments(self, task_id: int) -> list[TaskComment]:
        """获取任务评论"""
        return await self.repository.get_task_comments(task_id)

    async def create_comment(
        self,
        task_id: int,
        user_id: int,
        content: str,
    ) -> TaskComment:
        """创建评论"""
        return await self.repository.create(
            task_id=task_id,
            user_id=user_id,
            content=content,
        )


class TaskLogService(BaseService[TaskLogRepository]):
    """任务日志服务"""

    def __init__(self):
        super().__init__()
        self.repository = task_log_repository

    async def get_task_logs(self, task_id: int) -> list[TaskLog]:
        """获取任务日志"""
        return await self.repository.get_task_logs(task_id)


# 单例实例
task_service = TaskService()
task_item_service = TaskItemService()
task_comment_service = TaskCommentService()
task_log_service = TaskLogService()
