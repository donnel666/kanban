"""评论管理API路由"""

from fastapi import APIRouter, HTTPException, status
from tortoise.transactions import in_transaction

from app.core.deps import CurrentUser
from app.models.board import Board
from app.models.task import Task, TaskComment, Attachment
from app.models.team import TeamMember
from app.models.user import User, UserRole
from app.schemas.comment import CommentCreate, CommentUpdate, CommentWithUserResponse
from app.schemas.response import success
from app.schemas.user import UserResponse
from app.api.attachments import build_attachment_response
from app.services.blob import release_blob

router = APIRouter(prefix="/api/tasks/{task_id}/comments", tags=["评论管理"])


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


def build_comment_response(comment: TaskComment, current_user_id: int | None = None) -> dict:
    """构建评论响应数据"""
    # 获取附件列表（如果已预加载）
    attachments = []
    if hasattr(comment, 'attachments'):
        attachments = [build_attachment_response(att, current_user_id) for att in comment.attachments]

    return CommentWithUserResponse(
        id=comment.id,
        content=comment.content,
        task_id=comment.task_id,
        user_id=comment.user_id,
        created_at=comment.created_at,
        updated_at=comment.updated_at,
        user=build_user_response(comment.user),
        attachments=attachments,
    ).model_dump()


async def get_task_with_permission(task_id: int, current_user: User) -> Task:
    """获取任务并验证权限"""
    task = await Task.get_or_none(id=task_id).prefetch_related("board")
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="任务不存在",
        )

    # 验证用户是否是该任务所属团队的成员
    board = await Board.get(id=task.board_id)
    membership = await TeamMember.get_or_none(team_id=board.team_id, user=current_user)
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="无权限访问此任务",
        )

    return task


@router.post("", response_model=dict)
async def create_comment(
    task_id: int,
    data: CommentCreate,
    current_user: CurrentUser,
):
    """添加评论"""
    task = await get_task_with_permission(task_id, current_user)

    async with in_transaction() as connection:
        comment = await TaskComment.create(
            content=data.content,
            task=task,
            user=current_user,
            using_db=connection,
        )

    await comment.fetch_related("user", "attachments")
    return success(data=build_comment_response(comment, current_user.id), message="评论成功")


@router.get("", response_model=dict)
async def get_comments(
    task_id: int,
    current_user: CurrentUser,
):
    """获取评论列表"""
    await get_task_with_permission(task_id, current_user)

    comments = await TaskComment.filter(task_id=task_id).prefetch_related("user", "attachments").order_by("created_at")
    result = [build_comment_response(comment, current_user.id) for comment in comments]
    return success(data=result)


@router.put("/{comment_id}", response_model=dict)
async def update_comment(
    task_id: int,
    comment_id: int,
    data: CommentUpdate,
    current_user: CurrentUser,
):
    """更新评论（评论作者或管理员可编辑）"""
    await get_task_with_permission(task_id, current_user)

    comment = await TaskComment.get_or_none(id=comment_id, task_id=task_id)
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="评论不存在",
        )

    # 评论作者或管理员可以编辑
    is_admin = current_user.role in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN)
    if comment.user_id != current_user.id and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有评论作者或管理员可以编辑评论",
        )

    async with in_transaction() as connection:
        comment.content = data.content
        await comment.save(using_db=connection)

    await comment.fetch_related("user", "attachments")
    return success(data=build_comment_response(comment, current_user.id), message="更新成功")


@router.delete("/{comment_id}", response_model=dict)
async def delete_comment(
    task_id: int,
    comment_id: int,
    current_user: CurrentUser,
):
    """删除评论（评论作者或管理员可删除）"""
    await get_task_with_permission(task_id, current_user)

    comment = await TaskComment.get_or_none(id=comment_id, task_id=task_id).prefetch_related("attachments")
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="评论不存在",
        )

    # 评论作者或管理员可以删除
    is_admin = current_user.role in (UserRole.SYSTEM_ADMIN, UserRole.ADMIN)
    if comment.user_id != current_user.id and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="只有评论作者或管理员可以删除评论",
        )

    # 在事务中删除评论和释放blob引用
    async with in_transaction() as connection:
        # 先收集需要释放的 blob_id
        blob_ids = [attachment.blob_id for attachment in comment.attachments]
        # 删除评论（会级联删除附件，解除 RESTRICT 约束）
        await comment.delete(using_db=connection)
        # 再释放 blob 引用
        for blob_id in blob_ids:
            await release_blob(blob_id, connection)

    return success(message="删除成功")
