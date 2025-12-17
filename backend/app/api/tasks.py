"""任务管理API路由"""

import logging
from datetime import datetime, timezone
from html.parser import HTMLParser
from io import StringIO

from fastapi import APIRouter, HTTPException, Query, status

logger = logging.getLogger(__name__)
from tortoise.functions import Max
from tortoise.transactions import in_transaction

from app.core.deps import BoardDep, BoardMemberDep, CurrentUser
from app.core.security import generate_signed_url_token
from app.models.board import BoardList
from app.models.task import Task, TaskItem, TaskLog, TaskLogType
from app.models.team import TeamMember
from app.models.user import User
from app.schemas.response import success
from app.schemas.task import (
    TaskCreate,
    TaskItemCreate,
    TaskItemReorder,
    TaskItemResponse,
    TaskItemUpdate,
    TaskLogResponse,
    TaskReorder,
    TaskResponse,
    TaskUpdate,
    TaskWithRelationsResponse,
)
from app.schemas.user import UserResponse
from app.repositories.task import task_log_repository
from app.services import ServiceException, task_item_service, task_service
from app.services.base import BaseService
from app.services.permission import permission_service


# 向后兼容的包装函数
async def create_task_log(
    task_id: int,
    log_type: TaskLogType,
    content: str,
    user_id: int | None = None,
    duration_days: int | None = None,
    old_value: str | None = None,
    new_value: str | None = None,
    using_db=None,
) -> TaskLog:
    """创建任务日志（使用仓储层）"""
    return await task_log_repository.create_log(
        task_id=task_id,
        user_id=user_id,
        log_type=log_type,
        content=content,
        old_value=old_value,
        new_value=new_value,
        duration_days=duration_days,
        using_db=using_db,
    )


async def update_task_completion_status(task_id: int, user_id: int | None = None) -> bool:
    """更新任务完成状态（使用服务层）"""
    return await task_service.update_completion_status(task_id, user_id)

router = APIRouter(prefix="/api/boards/{board_id}/tasks", tags=["任务管理"])


def build_user_response(user: User) -> UserResponse:
    """构建用户响应数据"""
    return UserResponse(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


def build_task_item_response(item: TaskItem) -> TaskItemResponse:
    """构建子任务响应数据"""
    return TaskItemResponse(
        id=item.id,
        title=item.title,
        completed=item.completed,
        completed_at=item.completed_at,
        position=item.position,
        task_id=item.task_id,
        creator_id=item.creator_id,
        created_at=item.created_at,
    )


def build_task_log_response(log: TaskLog, user: User | None = None) -> TaskLogResponse:
    """构建任务日志响应数据"""
    user_resp = None
    if user:
        user_resp = build_user_response(user)
    return TaskLogResponse(
        id=log.id,
        task_id=log.task_id,
        log_type=log.log_type,
        content=log.content,
        old_value=log.old_value,
        new_value=log.new_value,
        duration_days=log.duration_days,
        user_id=log.user_id,
        user=user_resp,
        created_at=log.created_at,
    )


class ImageURLSigningParser(HTMLParser):
    """HTML解析器，用于签名图片URL"""

    def __init__(self, user_id: int):
        super().__init__()
        self.user_id = user_id
        self.output = StringIO()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.output.write(f"<{tag}")
        for name, value in attrs:
            if tag == "img" and name == "src" and value:
                # 只处理 img 标签的 src 属性中的任务图片URL
                if value.startswith("/api/task-images/"):
                    try:
                        # 提取图片ID（去掉查询参数）
                        path = value.split("?")[0]
                        image_id = int(path.split("/")[-1])
                        token, _ = generate_signed_url_token("image", image_id, self.user_id)
                        value = f"/api/task-images/{image_id}?token={token}"
                    except (ValueError, IndexError) as e:
                        logger.warning("签名图片URL失败 %s: %s", value, e)
            if value is None:
                self.output.write(f' {name}')
            else:
                # 转义属性值中的特殊字符
                escaped_value = value.replace("&", "&amp;").replace('"', "&quot;")
                self.output.write(f' {name}="{escaped_value}"')
        self.output.write(">")

    def handle_endtag(self, tag: str) -> None:
        self.output.write(f"</{tag}>")

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.output.write(f"<{tag}")
        for name, value in attrs:
            if tag == "img" and name == "src" and value:
                if value.startswith("/api/task-images/"):
                    try:
                        path = value.split("?")[0]
                        image_id = int(path.split("/")[-1])
                        token, _ = generate_signed_url_token("image", image_id, self.user_id)
                        value = f"/api/task-images/{image_id}?token={token}"
                    except (ValueError, IndexError) as e:
                        logger.warning("签名图片URL失败 %s: %s", value, e)
            if value is None:
                self.output.write(f' {name}')
            else:
                escaped_value = value.replace("&", "&amp;").replace('"', "&quot;")
                self.output.write(f' {name}="{escaped_value}"')
        self.output.write(" />")

    def handle_data(self, data: str) -> None:
        # HTMLParser 会将实体引用解码（如 &lt; -> <），需要重新转义防止 XSS
        escaped = data.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        self.output.write(escaped)

    def handle_entityref(self, name: str) -> None:
        self.output.write(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.output.write(f"&#{name};")

    def handle_comment(self, data: str) -> None:
        self.output.write(f"<!--{data}-->")

    def handle_decl(self, decl: str) -> None:
        self.output.write(f"<!{decl}>")

    def handle_pi(self, data: str) -> None:
        self.output.write(f"<?{data}>")

    def get_result(self) -> str:
        return self.output.getvalue()


def sign_description_images(description: str | None, user_id: int) -> str | None:
    """为描述中的任务图片URL添加签名token（使用HTML解析器，更安全）"""
    if not description:
        return description

    try:
        parser = ImageURLSigningParser(user_id)
        parser.feed(description)
        return parser.get_result()
    except Exception as e:
        logger.warning("解析描述HTML失败: %s", e)
        return description


def build_task_response(task: Task) -> dict:
    """构建任务响应数据"""
    return TaskResponse(
        id=task.id,
        title=task.title,
        description=task.description,
        list_id=task.list_id,
        board_id=task.board_id,
        position=task.position,
        priority=task.priority,
        due_date=task.due_date,
        assignee_id=task.assignee_id,
        creator_id=task.creator_id,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
    ).model_dump()


def _build_task_relations_dict(task: Task, user_id: int | None = None) -> dict:
    """构建任务关联信息响应（内部公共方法）"""
    assignee_resp = None
    if task.assignee:
        assignee_resp = build_user_response(task.assignee)

    # 子任务按completed和position排序（未完成的在前）
    items_sorted = sorted(task.items, key=lambda x: (x.completed, x.position))
    items_resp = [build_task_item_response(item) for item in items_sorted]
    participants_resp = [build_user_response(user) for user in task.participants]
    logs_resp = [build_task_log_response(log, log.user if hasattr(log, 'user') else None) for log in task.logs]

    # 为描述中的图片URL添加签名（如果提供了user_id）
    description = task.description
    if user_id is not None:
        description = sign_description_images(description, user_id)

    return TaskWithRelationsResponse(
        id=task.id,
        title=task.title,
        description=description,
        list_id=task.list_id,
        board_id=task.board_id,
        position=task.position,
        priority=task.priority,
        due_date=task.due_date,
        original_due_date=task.original_due_date,
        assignee_id=task.assignee_id,
        creator_id=task.creator_id,
        completed=task.completed,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
        assignee=assignee_resp,
        creator=build_user_response(task.creator),
        items=items_resp,
        participants=participants_resp,
        logs=logs_resp,
    ).model_dump()


async def build_task_with_relations_response(task: Task, user_id: int | None = None) -> dict:
    """构建带关联信息的任务响应数据"""
    await task.fetch_related("assignee", "creator", "items", "participants", "logs", "logs__user")
    return _build_task_relations_dict(task, user_id)


@router.post("", response_model=dict)
async def create_task(
    data: TaskCreate,
    board: BoardDep,
    _membership: BoardMemberDep,
    current_user: CurrentUser,
):
    """创建任务"""
    try:
        task = await task_service.create_task(
            board_id=board.id,
            list_id=data.list_id,
            title=data.title,
            creator=current_user,
            team_id=board.team_id,
            description=data.description,
            priority=data.priority,
            due_date=data.due_date,
            assignee_id=data.assignee_id,
            participant_ids=data.participant_ids,
        )
        result = await build_task_with_relations_response(task, current_user.id)
        return success(data=result, message="创建成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.get("", response_model=dict)
async def get_tasks(
    board: BoardDep,
    _membership: BoardMemberDep,
    current_user: CurrentUser,
):
    """获取看板的所有任务"""
    tasks = await task_service.get_board_tasks_with_relations(board.id)
    result = [build_task_with_relations_from_prefetched(task, current_user.id) for task in tasks]
    return success(data=result)


def build_task_with_relations_from_prefetched(task: Task, user_id: int | None = None) -> dict:
    """从预加载的任务构建响应（用于批量查询）"""
    return _build_task_relations_dict(task, user_id)


@router.put("/reorder", response_model=dict)
async def reorder_tasks(
    data: TaskReorder,
    board: BoardDep,
    _membership: BoardMemberDep,
    current_user: CurrentUser,
):
    """批量更新任务排序（支持跨列表移动）"""
    try:
        tasks_data = [{"id": item.id, "list_id": item.list_id, "position": item.position} for item in data.items]
        tasks = await task_service.batch_reorder_tasks(board.id, tasks_data)
        result = [build_task_with_relations_from_prefetched(task, current_user.id) for task in tasks]
        return success(data=result, message="排序更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.get("/{task_id}", response_model=dict)
async def get_task(
    task_id: int,
    board: BoardDep,
    _membership: BoardMemberDep,
    current_user: CurrentUser,
):
    """获取任务详情"""
    try:
        task = await task_service.get_task(task_id, board.id)
        result = await build_task_with_relations_response(task, current_user.id)
        return success(data=result)
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.put("/{task_id}", response_model=dict)
async def update_task(
    task_id: int,
    data: TaskUpdate,
    board: BoardDep,
    _membership: BoardMemberDep,
    current_user: CurrentUser,
):
    """更新任务"""
    try:
        # 构建更新数据
        update_data = {}
        if data.title is not None:
            update_data["title"] = data.title
        if data.description is not None:
            update_data["description"] = data.description
        if data.priority is not None:
            update_data["priority"] = data.priority
        if data.due_date is not None:
            update_data["due_date"] = data.due_date
        if data.list_id is not None:
            update_data["list_id"] = data.list_id
        if data.assignee_id is not None:
            update_data["assignee_id"] = data.assignee_id

        task = await task_service.update_task(
            task_id=task_id,
            board_id=board.id,
            user_id=current_user.id,
            team_id=board.team_id,
            participant_ids=data.participant_ids,
            **update_data,
        )
        result = await build_task_with_relations_response(task, current_user.id)
        return success(data=result, message="更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@router.delete("/{task_id}", response_model=dict)
async def delete_task(
    task_id: int,
    board: BoardDep,
    _membership: BoardMemberDep,
    current_user: CurrentUser,
):
    """删除任务"""
    try:
        await task_service.delete_task(task_id, board.id, operator=current_user)
        return success(message="删除成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


# ==================== 子任务API ====================

items_router = APIRouter(prefix="/api/tasks/{task_id}/items", tags=["子任务管理"])


@items_router.post("", response_model=dict)
async def create_task_item(
    task_id: int,
    data: TaskItemCreate,
    current_user: CurrentUser,
):
    """创建子任务"""
    task = await Task.get_or_none(id=task_id).prefetch_related("board")
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="任务不存在",
        )

    # 验证用户是团队成员
    membership = await TeamMember.get_or_none(team_id=task.board.team_id, user_id=current_user.id)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限操作此任务",
        )

    async with in_transaction() as connection:
        # 获取当前最大position
        max_position = await TaskItem.filter(task=task).using_db(connection).annotate(
            max_pos=Max("position")
        ).values_list("max_pos", flat=True)
        next_position = (max_position[0] or 0) + 1 if max_position else 1

        item = await TaskItem.create(
            title=data.title,
            task=task,
            position=next_position,
            creator_id=current_user.id,
            using_db=connection,
        )

        # 记录子任务创建者的权限（在事务内确保原子性）
        await permission_service.handle_subtask_created(current_user.id, item.id, using_db=connection)

        # 记录添加子任务日志
        await create_task_log(
            task_id=task_id,
            log_type=TaskLogType.ITEM_ADDED,
            content=f"添加了子任务「{item.title}」",
            user_id=current_user.id,
            using_db=connection,
        )

    result = build_task_item_response(item)
    return success(data=result.model_dump(), message="创建成功")


@items_router.put("/batch", response_model=dict)
async def batch_update_task_items(
    task_id: int,
    completed: bool = Query(..., description="是否完成"),
    current_user: CurrentUser = None,
):
    """批量更新子任务完成状态"""
    task = await Task.get_or_none(id=task_id).prefetch_related("board")
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="任务不存在",
        )

    # 验证用户是团队成员
    membership = await TeamMember.get_or_none(team_id=task.board.team_id, user_id=current_user.id)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限操作此任务",
        )

    # 获取所有子任务用于记录日志
    items = await TaskItem.filter(task_id=task_id)
    now = datetime.now(timezone.utc)
    
    # 批量更新所有子任务
    if completed:
        await TaskItem.filter(task_id=task_id, completed=False).update(
            completed=True,
            completed_at=now,
        )
        # 记录每个子任务完成日志
        for item in items:
            if not item.completed:
                duration = (now - item.created_at).days
                await create_task_log(
                    task_id=task_id,
                    log_type=TaskLogType.ITEM_COMPLETED,
                    content=f"耗时{duration}天完成了子任务「{item.title}」",
                    user_id=current_user.id,
                    duration_days=duration,
                )
    else:
        await TaskItem.filter(task_id=task_id, completed=True).update(
            completed=False,
            completed_at=None,
        )
        # 记录取消完成日志
        for item in items:
            if item.completed:
                await create_task_log(
                    task_id=task_id,
                    log_type=TaskLogType.ITEM_UNCOMPLETED,
                    content=f"取消完成了子任务「{item.title}」",
                    user_id=current_user.id,
                )

    # 更新任务完成状态
    await update_task_completion_status(task_id, current_user.id)

    # 返回更新后的子任务列表
    items = await TaskItem.filter(task_id=task_id).order_by("completed", "position")
    result = [build_task_item_response(item).model_dump() for item in items]
    return success(data=result, message="更新成功")


@items_router.put("/reorder", response_model=dict)
async def reorder_task_items(
    task_id: int,
    data: TaskItemReorder,
    current_user: CurrentUser,
):
    """批量更新子任务排序"""
    task = await Task.get_or_none(id=task_id).prefetch_related("board")
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="任务不存在",
        )

    # 验证用户是团队成员
    membership = await TeamMember.get_or_none(team_id=task.board.team_id, user_id=current_user.id)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限操作此任务",
        )

    try:
        items_data = [{"id": item.id, "position": item.position} for item in data.items]
        items = await task_item_service.reorder_items(task_id, items_data, user_id=current_user.id)
        result = [build_task_item_response(item).model_dump() for item in items]
        return success(data=result, message="排序更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@items_router.put("/{item_id}", response_model=dict)
async def update_task_item(
    task_id: int,
    item_id: int,
    data: TaskItemUpdate,
    current_user: CurrentUser,
):
    """更新子任务"""
    # 验证权限
    item = await TaskItem.get_or_none(id=item_id, task_id=task_id).prefetch_related("task__board")
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="子任务不存在",
        )
    membership = await TeamMember.get_or_none(team_id=item.task.board.team_id, user_id=current_user.id)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限操作此任务",
        )

    try:
        item = await task_item_service.update_item(
            item_id=item_id,
            task_id=task_id,
            user_id=current_user.id,
            title=data.title,
            completed=data.completed,
        )
        # 更新任务完成状态
        if data.completed is not None:
            await update_task_completion_status(task_id, current_user.id)
        result = build_task_item_response(item)
        return success(data=result.model_dump(), message="更新成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)


@items_router.delete("/{item_id}", response_model=dict)
async def delete_task_item(
    task_id: int,
    item_id: int,
    current_user: CurrentUser,
):
    """删除子任务"""
    # 验证权限
    item = await TaskItem.get_or_none(id=item_id, task_id=task_id).prefetch_related("task__board")
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="子任务不存在",
        )
    membership = await TeamMember.get_or_none(team_id=item.task.board.team_id, user_id=current_user.id)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限操作此任务",
        )

    try:
        await task_item_service.delete_item(item_id, task_id, user_id=current_user.id)
        return success(message="删除成功")
    except ServiceException as e:
        raise BaseService.handle_service_exception(e)
