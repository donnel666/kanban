"""垃圾回收站服务

提供软删除、恢复和永久删除功能。

设计说明：
- 删除操作不立即释放 blob 引用，blob 保留在回收站中
- 只有永久删除或清空回收站时才释放 blob 引用
- 这样可以支持恢复操作，避免数据丢失
"""

import logging
import re
from collections.abc import Callable

from tortoise.transactions import in_transaction

from app.models.board import Board, BoardList
from app.models.task import Task, TaskItem, TaskComment, TaskImage, Attachment
from app.models.trash import TrashItem, TrashType
from app.models.user import User
from app.services.base import NotFoundError, RestoreDependencyError

logger = logging.getLogger(__name__)


async def serialize_task_for_trash(task: Task, include_image_ids: bool = False) -> dict:
    """序列化任务数据用于回收站存储（批量查询优化）

    Args:
        task: 要序列化的任务
        include_image_ids: 是否在图片数据中包含原始ID（用于恢复时映射）

    Returns:
        序列化后的任务数据字典
    """
    task_id = task.id

    # 批量查询所有关联数据
    items = await TaskItem.filter(task_id=task_id).all()
    comments = await TaskComment.filter(task_id=task_id).all()
    images = await TaskImage.filter(task_id=task_id).all()

    # 批量查询所有评论的附件
    comment_ids = [c.id for c in comments]
    attachments = await Attachment.filter(comment_id__in=comment_ids).all() if comment_ids else []
    attachments_by_comment = {}
    for att in attachments:
        attachments_by_comment.setdefault(att.comment_id, []).append(att)

    items_data = [
        {"title": item.title, "completed": item.completed, "position": item.position, "creator_id": item.creator_id}
        for item in items
    ]
    comments_data = [
        {
            "content": c.content,
            "user_id": c.user_id,
            "attachments": [
                {"filename": a.filename, "content_type": a.content_type, "blob_id": a.blob_id, "size": a.size}
                for a in attachments_by_comment.get(c.id, [])
            ],
        }
        for c in comments
    ]

    # 根据参数决定是否包含图片ID
    if include_image_ids:
        images_data = [
            {"id": img.id, "filename": img.filename, "content_type": img.content_type, "blob_id": img.blob_id, "size": img.size}
            for img in images
        ]
    else:
        images_data = [
            {"filename": img.filename, "content_type": img.content_type, "blob_id": img.blob_id, "size": img.size}
            for img in images
        ]

    return {
        "title": task.title,
        "description": task.description,
        "position": task.position,
        "priority": task.priority.value if task.priority else "none",
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "creator_id": task.creator_id,
        "items": items_data,
        "comments": comments_data,
        "images": images_data,
    }


class TrashService:
    """回收站服务

    提供垃圾回收站的核心功能：
    - 查询回收站项目
    - 添加项目到回收站
    - 恢复项目（包括所有关联数据）
    - 永久删除项目（释放 blob 引用）
    - 清空回收站
    """

    async def get_trash_items(
        self, team_id: int, item_type: TrashType | None = None
    ) -> list[TrashItem]:
        """获取指定团队的回收站列表

        Args:
            team_id: 团队ID
            item_type: 可选的项目类型过滤

        Returns:
            回收站项目列表（按删除时间倒序）
        """
        query = TrashItem.filter(team_id=team_id)
        if item_type:
            query = query.filter(item_type=item_type)
        return await query.prefetch_related("deleted_by").order_by("-deleted_at")

    async def get_all_trash_items(
        self, item_type: TrashType | None = None
    ) -> list[TrashItem]:
        """获取所有回收站列表（仅系统管理员调用，权限由 API 层控制）

        Args:
            item_type: 可选的项目类型过滤

        Returns:
            回收站项目列表（按删除时间倒序）
        """
        query = TrashItem.all()
        if item_type:
            query = query.filter(item_type=item_type)
        return await query.prefetch_related("deleted_by").order_by("-deleted_at")

    async def add_to_trash(
        self,
        item_type: TrashType,
        item_id: int,
        item_data: dict,
        team_id: int,
        deleted_by: User,
        board_id: int | None = None,
    ) -> TrashItem:
        """添加项目到回收站

        Args:
            item_type: 项目类型
            item_id: 原始项目ID
            item_data: 项目数据快照
            team_id: 所属团队ID
            deleted_by: 删除者
            board_id: 所属看板ID（可选）

        Returns:
            创建的回收站项目
        """
        return await TrashItem.create(
            item_type=item_type,
            item_id=item_id,
            item_data=item_data,
            team_id=team_id,
            board_id=board_id,
            deleted_by=deleted_by,
        )

    async def restore_item(
        self, item_id: int, team_id: int, operator: User
    ) -> TrashItem:
        """恢复回收站项目（包括所有关联数据）

        此方法会：
        1. 验证项目存在性和依赖项
        2. 在事务中恢复数据
        3. 在事务外恢复权限（权限服务可能需要独立事务）

        Args:
            item_id: 回收站项目ID
            team_id: 团队ID
            operator: 执行恢复操作的用户

        Returns:
            被恢复的回收站项目信息

        Raises:
            NotFoundError: 项目不存在
            RestoreDependencyError: 依赖项不存在（如看板或列表已被删除）
        """
        # 1. 验证项目存在
        item = await self._get_and_validate_item(item_id, team_id)

        # 2. 在事务中验证依赖并恢复数据
        restored_ids = await self._restore_item_in_transaction(item, operator)

        # 3. 在事务外恢复权限
        await self._restore_permissions(item, restored_ids, operator)

        return item

    async def _get_and_validate_item(self, item_id: int, team_id: int) -> TrashItem:
        """获取并验证回收站项目"""
        item = await TrashItem.filter(id=item_id, team_id=team_id).first()
        if not item:
            raise NotFoundError("回收站项目")
        return item

    async def _restore_item_in_transaction(
        self, item: TrashItem, operator: User
    ) -> dict[str, int | list[int]]:
        """在事务中恢复项目数据

        Returns:
            包含 restored_board_id 和 restored_task_ids 的字典
        """
        data = item.item_data
        restored_board_id = None
        restored_task_ids = []

        async with in_transaction():
            # 在事务内检查依赖，避免竞态条件
            await self._validate_dependencies(item.item_type, data)

            # 根据类型恢复数据
            if item.item_type == TrashType.BOARD:
                restored_board_id, restored_task_ids = await self._restore_board(data, operator)
            elif item.item_type == TrashType.LIST:
                restored_task_ids = await self._restore_list(data)
            elif item.item_type == TrashType.TASK:
                task_id = await self._restore_single_task(data, data["list_id"], data["board_id"])
                restored_task_ids = [task_id]

            # 删除回收站记录
            await item.delete()

        return {
            "restored_board_id": restored_board_id,
            "restored_task_ids": restored_task_ids,
        }

    async def _validate_dependencies(self, item_type: TrashType, data: dict) -> None:
        """验证恢复依赖项是否存在

        注意：此方法必须在数据库事务内调用，以确保检查的原子性

        Raises:
            RestoreDependencyError: 依赖项不存在
        """
        if item_type == TrashType.LIST:
            board = await Board.filter(id=data["board_id"]).first()
            if not board:
                raise RestoreDependencyError(
                    "所属看板已不存在",
                    hint="请先恢复所属看板，或直接永久删除此项目"
                )
        elif item_type == TrashType.TASK:
            board_list = await BoardList.filter(id=data["list_id"]).first()
            if not board_list:
                raise RestoreDependencyError(
                    "所属列表已不存在",
                    hint="请先恢复所属列表，或直接永久删除此项目"
                )

    async def _restore_board(self, data: dict, operator: User) -> tuple[int, list[int]]:
        """恢复看板及其所有列表和任务

        Returns:
            (看板ID, 任务ID列表)
        """
        board = await Board.create(
            name=data["name"],
            description=data.get("description"),
            team_id=data["team_id"],
            creator_id=data.get("creator_id") or operator.id,
        )

        restored_task_ids = []
        for idx, lst_data in enumerate(data.get("lists", [])):
            board_list = await BoardList.create(
                name=lst_data["name"], board=board, position=idx
            )
            task_ids = await self._restore_tasks(lst_data.get("tasks", []), board_list.id, board.id)
            restored_task_ids.extend(task_ids)

        return board.id, restored_task_ids

    async def _restore_list(self, data: dict) -> list[int]:
        """恢复列表及其所有任务

        Returns:
            任务ID列表
        """
        # 计算新位置：放到最后
        max_pos = await BoardList.filter(board_id=data["board_id"]).count()
        board_list = await BoardList.create(
            name=data["name"], board_id=data["board_id"], position=max_pos
        )
        return await self._restore_tasks(data.get("tasks", []), board_list.id, data["board_id"])

    async def _restore_tasks(self, tasks_data: list, list_id: int, board_id: int) -> list[int]:
        """批量恢复任务

        Returns:
            恢复的任务ID列表
        """
        task_ids = []
        for idx, task_data in enumerate(tasks_data):
            task_id = await self._restore_single_task(task_data, list_id, board_id, idx)
            task_ids.append(task_id)
        return task_ids

    async def _restore_single_task(self, data: dict, list_id: int, board_id: int, position: int | None = None) -> int:
        """恢复单个任务及其所有关联数据（子任务、评论、图片）

        Args:
            data: 任务数据
            list_id: 目标列表ID
            board_id: 目标看板ID
            position: 位置（如果为 None 则放到最后）

        Returns:
            恢复的任务ID
        """
        # 计算位置：如果未指定则放到最后
        if position is None:
            position = await Task.filter(list_id=list_id).count()

        # 创建任务
        task = await Task.create(
            title=data["title"],
            description=data.get("description"),
            list_id=list_id,
            board_id=board_id,
            position=position,
            priority=data.get("priority", "none"),
            due_date=data.get("due_date"),
            creator_id=data.get("creator_id"),
        )

        # 恢复图片并更新描述中的图片引用
        await self._restore_task_images(task, data.get("images", []))

        # 恢复子任务
        await self._restore_task_items(task, data.get("items", []))

        # 恢复评论和附件
        await self._restore_task_comments(task, data.get("comments", []))

        return task.id

    async def _restore_task_images(self, task: Task, images_data: list[dict]) -> None:
        """恢复任务图片并更新描述中的图片ID引用

        如果图片ID映射丢失，会保留占位符而非删除引用，便于问题追踪。
        """
        logger.info(f"恢复任务 {task.id} 的图片，共 {len(images_data)} 张")

        # 创建图片并建立旧ID到新ID的映射
        image_id_map: dict[int, int] = {}
        for img_data in images_data:
            new_image = await TaskImage.create(
                task=task,
                filename=img_data["filename"],
                content_type=img_data["content_type"],
                blob_id=img_data["blob_id"],
                size=img_data["size"],
            )
            if img_data.get("id"):
                image_id_map[img_data["id"]] = new_image.id
                logger.info(f"图片ID映射: {img_data['id']} -> {new_image.id}")
            else:
                logger.warning(f"图片数据中缺少ID: {img_data}")

        logger.info(f"图片ID映射表: {image_id_map}")
        logger.info(f"任务描述: {task.description[:100] if task.description else 'None'}...")

        # 更新描述中的图片ID引用
        if task.description and image_id_map:
            updated_description = self._update_image_references(
                task.description, image_id_map, task.id
            )
            if updated_description != task.description:
                logger.info(f"描述已更新，从 {len(task.description)} 字符到 {len(updated_description)} 字符")
                task.description = updated_description
                await task.save()
            else:
                logger.warning(f"描述未发生变化，可能没有匹配到图片引用")
        elif not task.description:
            logger.warning(f"任务 {task.id} 没有描述")
        elif not image_id_map:
            logger.warning(f"任务 {task.id} 的图片ID映射表为空")

    def _update_image_references(
        self, description: str, image_id_map: dict[int, int], task_id: int
    ) -> str:
        """更新描述中的图片引用（支持HTML和Markdown格式）

        Args:
            description: 原始描述文本
            image_id_map: 旧图片ID到新图片ID的映射
            task_id: 任务ID（用于日志）

        Returns:
            更新后的描述文本
        """
        # 替换HTML格式：<img src="/api/task-images/123"> 或 <img ... src="/api/task-images/123" ...>
        def replace_html_image(match: re.Match) -> str:
            prefix = match.group(1)  # src=" 或 src='
            old_id = int(match.group(2))  # 图片ID
            suffix = match.group(3)  # " 或 '
            new_id = image_id_map.get(old_id)
            if new_id is None:
                logger.error(f"恢复任务 {task_id} 时HTML图片ID映射丢失: {old_id}")
                return f'{prefix}#{suffix} data-error="图片丢失-ID:{old_id}"'
            logger.debug(f"HTML图片ID替换: {old_id} -> {new_id}")
            return f'{prefix}/api/task-images/{new_id}{suffix}'

        # 替换Markdown格式：![alt](/api/task-images/123)
        def replace_markdown_image(match: re.Match) -> str:
            alt_text = match.group(1)
            old_id = int(match.group(2))
            new_id = image_id_map.get(old_id)
            if new_id is None:
                logger.error(f"恢复任务 {task_id} 时Markdown图片ID映射丢失: {old_id}")
                return f"![图片丢失-ID:{old_id}](#)"
            logger.debug(f"Markdown图片ID替换: {old_id} -> {new_id}")
            return f"![{alt_text}](/api/task-images/{new_id})"

        # 先替换HTML格式（富文本编辑器使用）
        result = re.sub(
            r'(src=["\'])/api/task-images/(\d+)(["\'])',
            replace_html_image,
            description
        )

        # 再替换Markdown格式（向后兼容）
        result = re.sub(
            r"!\[([^\]]*)\]\(/api/task-images/(\d+)\)",
            replace_markdown_image,
            result
        )

        return result

    async def _restore_task_items(self, task: Task, items_data: list[dict]) -> None:
        """恢复任务的子任务列表"""
        for item_data in items_data:
            await TaskItem.create(
                title=item_data["title"],
                completed=item_data.get("completed", False),
                position=item_data.get("position", 0),
                task=task,
                creator_id=item_data.get("creator_id"),
            )

    async def _restore_task_comments(self, task: Task, comments_data: list[dict]) -> None:
        """恢复任务的评论和附件"""
        for comment_data in comments_data:
            comment = await TaskComment.create(
                content=comment_data["content"],
                task=task,
                user_id=comment_data["user_id"],
            )
            for att_data in comment_data.get("attachments", []):
                await Attachment.create(
                    comment=comment,
                    filename=att_data["filename"],
                    content_type=att_data["content_type"],
                    blob_id=att_data["blob_id"],
                    size=att_data["size"],
                )

    async def _restore_permissions(
        self, item: TrashItem, restored_ids: dict, operator: User
    ) -> None:
        """恢复权限（在事务外执行，因为权限服务可能需要独立的事务）"""
        from app.services.permission import permission_service

        creator_id = item.item_data.get("creator_id") or operator.id

        if restored_ids.get("restored_board_id"):
            await permission_service.handle_board_created(
                creator_id, restored_ids["restored_board_id"]
            )

        for task_id in restored_ids.get("restored_task_ids", []):
            await permission_service.handle_task_created(creator_id, task_id)

    async def delete_permanently(self, item_id: int, team_id: int) -> dict:
        """永久删除回收站项目，释放 blob 引用

        Args:
            item_id: 回收站项目ID
            team_id: 团队ID

        Returns:
            被删除的项目信息

        Raises:
            NotFoundError: 项目不存在
        """
        item = await TrashItem.filter(id=item_id, team_id=team_id).first()
        if not item:
            raise NotFoundError("回收站项目")

        item_info = {
            "id": item.id,
            "item_type": item.item_type,
            "item_id": item.item_id,
            "item_data": item.item_data,
            "team_id": item.team_id,
            "board_id": item.board_id,
        }

        # 释放 blob 引用
        await self._release_blobs_from_item_data(item.item_data, item.item_type)
        await item.delete()
        return item_info

    async def empty_trash(self, team_id: int) -> None:
        """清空回收站，释放所有 blob 引用

        Args:
            team_id: 团队ID
        """
        items = await TrashItem.filter(team_id=team_id).all()
        for item in items:
            await self._release_blobs_from_item_data(item.item_data, item.item_type)
        await TrashItem.filter(team_id=team_id).delete()

    async def _release_blobs_from_item_data(self, data: dict, item_type: TrashType) -> None:
        """从回收站数据中释放 blob 引用

        遍历项目数据，收集所有 blob_id 并释放引用。
        """
        from app.services.blob import release_blob

        # 收集所有需要释放的 blob_id
        blob_ids = self._collect_blob_ids(data, item_type)

        # 批量释放
        for blob_id in blob_ids:
            await release_blob(blob_id)

    def _collect_blob_ids(self, data: dict, item_type: TrashType) -> list[int]:
        """收集项目数据中的所有 blob_id"""
        blob_ids = []

        def collect_from_task(task_data: dict):
            # 收集图片 blob
            for img in task_data.get("images", []):
                if img.get("blob_id"):
                    blob_ids.append(img["blob_id"])
            # 收集评论附件 blob
            for comment in task_data.get("comments", []):
                for att in comment.get("attachments", []):
                    if att.get("blob_id"):
                        blob_ids.append(att["blob_id"])

        if item_type == TrashType.TASK:
            collect_from_task(data)
        elif item_type == TrashType.LIST:
            for task_data in data.get("tasks", []):
                collect_from_task(task_data)
        elif item_type == TrashType.BOARD:
            for lst in data.get("lists", []):
                for task_data in lst.get("tasks", []):
                    collect_from_task(task_data)

        return blob_ids


trash_service = TrashService()
