"""任务图片API路由"""

from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from tortoise.transactions import in_transaction

from app.core.deps import CurrentUser, require_team_member
from app.core.rate_limit import check_upload_rate_limit
from app.core.security import generate_signed_url_token, verify_signed_url_token
from app.models.task import Task, TaskImage
from app.schemas.response import success
from app.schemas.task import TaskImageResponse

from .file_utils import (
    ALLOWED_IMAGE_TYPES,
    MAX_IMAGES_PER_TASK,
    encode_content_disposition,
    get_or_create_blob,
    read_upload_file,
    sanitize_filename,
    task_image_locks,
)
from app.services.blob import release_blob


def build_image_response(image: TaskImage, user_id: int | None = None) -> dict:
    """构建图片响应数据"""
    data = TaskImageResponse(
        id=image.id,
        task_id=image.task_id,
        filename=image.filename,
        content_type=image.content_type,
        size=image.size,
        created_at=image.created_at,
    ).model_dump()
    # 如果提供了 user_id，生成签名 URL
    if user_id is not None:
        token, expires_at = generate_signed_url_token("image", image.id, user_id)
        data["url"] = f"/api/task-images/{image.id}?token={token}"
        data["expires_at"] = expires_at
    return data


# ==================== 任务图片上传API ====================

task_images_router = APIRouter(prefix="/api/tasks/{task_id}/images", tags=["任务图片"])


@task_images_router.post("", response_model=dict)
async def upload_task_image(
    task_id: int,
    current_user: CurrentUser,
    file: UploadFile = File(...),
):
    """上传任务描述图片"""
    # 检查上传速率限制
    await check_upload_rate_limit(current_user.id)

    # 验证任务存在
    task = await Task.get_or_none(id=task_id).prefetch_related("board")
    if not task:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="任务不存在",
        )

    # 验证用户是团队成员
    await require_team_member(task.board.team_id, current_user.id)

    # 读取并验证文件（在事务外完成IO操作）
    content = await read_upload_file(file, ALLOWED_IMAGE_TYPES, "图片")
    safe_filename = sanitize_filename(file.filename or "image")

    # 使用带超时的锁检查数量限制并创建记录（防止竞态条件和DoS）
    async with task_image_locks.acquire_with_timeout(task_id):
        async with in_transaction() as connection:
            image_count = await TaskImage.filter(task_id=task_id).using_db(connection).count()
            if image_count >= MAX_IMAGES_PER_TASK:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"每个任务最多上传{MAX_IMAGES_PER_TASK}张图片",
                )
            # 获取或创建FileBlob（SHA256去重）
            blob = await get_or_create_blob(content, file.content_type, connection)
            image = await TaskImage.create(
                task=task,
                filename=safe_filename,
                content_type=file.content_type,
                blob=blob,
                size=len(content),
                using_db=connection,
            )

    return success(data=build_image_response(image, current_user.id), message="上传成功")


# ==================== 图片获取/删除/签名API ====================

images_router = APIRouter(prefix="/api/task-images", tags=["任务图片"])


@images_router.get("/{image_id}")
async def get_task_image(
    image_id: int,
    token: Optional[str] = Query(None, description="签名访问令牌"),
):
    """
    获取任务图片

    通过签名 token 验证访问权限，无需 Authorization 头。
    token 由上传图片时返回，或通过 /api/task-images/{id}/sign 端点获取。
    """
    # 验证签名 token
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少访问令牌",
        )

    user_id = verify_signed_url_token(token, "image", image_id)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="访问令牌无效或已过期",
        )

    image = await TaskImage.get_or_none(id=image_id).prefetch_related("task__board", "blob")
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="图片不存在",
        )

    # 验证用户是团队成员（签名中的 user_id）
    await require_team_member(image.task.board.team_id, user_id)

    return Response(
        content=image.blob.data,
        media_type=image.content_type,
        headers={
            "Content-Disposition": encode_content_disposition(image.filename, "inline"),
            "Cache-Control": "private, max-age=300",  # 私有缓存5分钟（短于签名有效期，权限变更后较快失效）
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )


@images_router.delete("/{image_id}", response_model=dict)
async def delete_task_image(
    image_id: int,
    current_user: CurrentUser,
):
    """删除任务图片"""
    image = await TaskImage.get_or_none(id=image_id).prefetch_related("task__board")
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="图片不存在",
        )

    # 验证用户是团队成员
    await require_team_member(image.task.board.team_id, current_user.id)

    # 在事务中删除图片并释放blob引用（防止并发问题）
    async with in_transaction() as connection:
        blob_id = image.blob_id
        await image.delete(using_db=connection)
        await release_blob(blob_id, connection)

    return success(message="删除成功")


@images_router.get("/{image_id}/sign", response_model=dict)
async def sign_task_image(
    image_id: int,
    current_user: CurrentUser,
):
    """获取图片的签名访问 URL"""
    image = await TaskImage.get_or_none(id=image_id).prefetch_related("task__board")
    if not image:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="图片不存在",
        )

    # 验证用户是团队成员
    await require_team_member(image.task.board.team_id, current_user.id)

    token, expires_at = generate_signed_url_token("image", image.id, current_user.id)
    return success(data={"url": f"/api/task-images/{image.id}?token={token}", "expires_at": expires_at})


@images_router.post("/batch-sign", response_model=dict)
async def batch_sign_task_images(
    ids: list[int],
    current_user: CurrentUser,
):
    """批量获取图片的签名访问 URL"""
    if not ids:
        return success(data={"success": [], "failed": []})
    if len(ids) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="单次最多获取100个图片URL",
        )

    # 批量查询图片
    images = await TaskImage.filter(id__in=ids).prefetch_related("task__board")
    found_ids = {image.id for image in images}

    # 验证权限并生成签名URL
    success_list = []
    failed_list = []

    # 标记不存在的图片
    for id_ in ids:
        if id_ not in found_ids:
            failed_list.append({"id": id_, "reason": "not_found"})

    for image in images:
        try:
            await require_team_member(image.task.board.team_id, current_user.id)
            token, expires_at = generate_signed_url_token("image", image.id, current_user.id)
            success_list.append({
                "id": image.id,
                "url": f"/api/task-images/{image.id}?token={token}",
                "expires_at": expires_at,
            })
        except HTTPException:
            failed_list.append({"id": image.id, "reason": "no_permission"})

    return success(data={"success": success_list, "failed": failed_list})
