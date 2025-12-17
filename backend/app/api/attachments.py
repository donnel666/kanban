"""评论附件API路由"""

from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from tortoise.transactions import in_transaction

from app.core.deps import CurrentUser, require_team_member
from app.core.rate_limit import check_upload_rate_limit
from app.core.security import generate_signed_url_token, verify_signed_url_token
from app.models.task import TaskComment, Attachment
from app.schemas.response import success
from app.schemas.comment import AttachmentResponse

from .file_utils import (
    ALLOWED_ATTACHMENT_TYPES,
    MAX_ATTACHMENTS_PER_COMMENT,
    encode_content_disposition,
    get_or_create_blob,
    read_upload_file,
    sanitize_filename,
    comment_attachment_locks,
)
from app.services.blob import release_blob


def build_attachment_response(attachment: Attachment, user_id: int | None = None) -> dict:
    """构建附件响应数据"""
    url = None
    expires_at = None
    # 如果提供了 user_id，生成签名 URL
    if user_id is not None:
        token, expires_at = generate_signed_url_token("attachment", attachment.id, user_id)
        url = f"/api/attachments/{attachment.id}?token={token}"
    return AttachmentResponse(
        id=attachment.id,
        comment_id=attachment.comment_id,
        filename=attachment.filename,
        content_type=attachment.content_type,
        size=attachment.size,
        created_at=attachment.created_at,
        url=url,
        expires_at=expires_at,
    ).model_dump()


# ==================== 评论附件上传API ====================

comment_attachments_router = APIRouter(prefix="/api/comments/{comment_id}/attachments", tags=["评论附件"])


@comment_attachments_router.post("", response_model=dict)
async def upload_comment_attachment(
    comment_id: int,
    current_user: CurrentUser,
    file: UploadFile = File(...),
):
    """上传评论附件"""
    # 检查上传速率限制
    await check_upload_rate_limit(current_user.id)

    # 验证评论存在
    comment = await TaskComment.get_or_none(id=comment_id).prefetch_related("task__board")
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="评论不存在",
        )

    # 验证用户是团队成员
    await require_team_member(comment.task.board.team_id, current_user.id)

    # 读取并验证文件（在事务外完成IO操作）
    content = await read_upload_file(file, ALLOWED_ATTACHMENT_TYPES)
    safe_filename = sanitize_filename(file.filename or "file")

    # 使用带超时的锁检查数量限制并创建记录（防止竞态条件和DoS）
    async with comment_attachment_locks.acquire_with_timeout(comment_id):
        async with in_transaction() as connection:
            attachment_count = await Attachment.filter(comment_id=comment_id).using_db(connection).count()
            if attachment_count >= MAX_ATTACHMENTS_PER_COMMENT:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"每个评论最多上传{MAX_ATTACHMENTS_PER_COMMENT}个附件",
                )
            # 获取或创建FileBlob（SHA256去重）
            blob = await get_or_create_blob(content, file.content_type, connection)
            attachment = await Attachment.create(
                comment=comment,
                filename=safe_filename,
                content_type=file.content_type,
                blob=blob,
                size=len(content),
                using_db=connection,
            )

    return success(data=build_attachment_response(attachment, current_user.id), message="上传成功")


@comment_attachments_router.post("/batch", response_model=dict)
async def batch_upload_comment_attachments(
    comment_id: int,
    current_user: CurrentUser,
    files: list[UploadFile] = File(...),
):
    """批量上传评论附件"""
    # 检查上传速率限制
    await check_upload_rate_limit(current_user.id)

    if not files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="请选择要上传的文件",
        )
    if len(files) > 10:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="单次最多上传10个文件",
        )

    # 验证评论存在
    comment = await TaskComment.get_or_none(id=comment_id).prefetch_related("task__board")
    if not comment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="评论不存在",
        )

    # 验证用户是团队成员
    await require_team_member(comment.task.board.team_id, current_user.id)

    # 预读取所有文件内容（在事务外完成IO操作）
    file_data = []
    for file in files:
        content = await read_upload_file(file, ALLOWED_ATTACHMENT_TYPES)
        safe_filename = sanitize_filename(file.filename or "file")
        file_data.append({
            "content": content,
            "filename": safe_filename,
            "content_type": file.content_type,
        })

    result = []
    # 使用带超时的锁检查数量限制并创建记录（防止竞态条件和DoS）
    async with comment_attachment_locks.acquire_with_timeout(comment_id):
        async with in_transaction() as connection:
            # 检查数量限制
            attachment_count = await Attachment.filter(comment_id=comment_id).using_db(connection).count()
            if attachment_count + len(files) > MAX_ATTACHMENTS_PER_COMMENT:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"每个评论最多上传{MAX_ATTACHMENTS_PER_COMMENT}个附件，当前已有{attachment_count}个",
                )

            # 批量创建附件
            for data in file_data:
                blob = await get_or_create_blob(data["content"], data["content_type"], connection)
                attachment = await Attachment.create(
                    comment=comment,
                    filename=data["filename"],
                    content_type=data["content_type"],
                    blob=blob,
                    size=len(data["content"]),
                    using_db=connection,
                )
                result.append(build_attachment_response(attachment, current_user.id))

    return success(data=result, message=f"成功上传{len(result)}个附件")


# ==================== 附件下载/删除/签名API ====================

attachments_router = APIRouter(prefix="/api/attachments", tags=["评论附件"])


@attachments_router.get("/{attachment_id}")
async def get_attachment(
    attachment_id: int,
    token: Optional[str] = Query(None, description="签名访问令牌"),
):
    """
    下载附件

    通过签名 token 验证访问权限，无需 Authorization 头。
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少访问令牌",
        )

    user_id = verify_signed_url_token(token, "attachment", attachment_id)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="访问令牌无效或已过期",
        )

    attachment = await Attachment.get_or_none(id=attachment_id).prefetch_related("comment__task__board", "blob")
    if not attachment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="附件不存在",
        )

    # 验证用户是团队成员
    await require_team_member(attachment.comment.task.board.team_id, user_id)

    return Response(
        content=attachment.blob.data,
        media_type=attachment.content_type,
        headers={
            "Content-Disposition": encode_content_disposition(attachment.filename, "attachment"),
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )


@attachments_router.delete("/{attachment_id}", response_model=dict)
async def delete_attachment(
    attachment_id: int,
    current_user: CurrentUser,
):
    """删除附件"""
    attachment = await Attachment.get_or_none(id=attachment_id).prefetch_related("comment__task__board")
    if not attachment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="附件不存在",
        )

    # 验证用户是团队成员
    await require_team_member(attachment.comment.task.board.team_id, current_user.id)

    # 在事务中删除附件并释放blob引用（防止并发问题）
    async with in_transaction() as connection:
        blob_id = attachment.blob_id
        await attachment.delete(using_db=connection)
        await release_blob(blob_id, connection)

    return success(message="删除成功")


@attachments_router.get("/{attachment_id}/sign", response_model=dict)
async def sign_attachment(
    attachment_id: int,
    current_user: CurrentUser,
):
    """获取附件的签名访问 URL"""
    attachment = await Attachment.get_or_none(id=attachment_id).prefetch_related("comment__task__board")
    if not attachment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="附件不存在",
        )

    # 验证用户是团队成员
    await require_team_member(attachment.comment.task.board.team_id, current_user.id)

    token, expires_at = generate_signed_url_token("attachment", attachment.id, current_user.id)
    return success(data={"url": f"/api/attachments/{attachment.id}?token={token}", "expires_at": expires_at})


@attachments_router.post("/batch-sign", response_model=dict)
async def batch_sign_attachments(
    ids: list[int],
    current_user: CurrentUser,
):
    """批量获取附件的签名访问 URL"""
    if not ids:
        return success(data={"success": [], "failed": []})
    if len(ids) > 100:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="单次最多获取100个附件URL",
        )

    # 批量查询附件
    attachments = await Attachment.filter(id__in=ids).prefetch_related("comment__task__board")
    found_ids = {attachment.id for attachment in attachments}

    # 验证权限并生成签名URL
    success_list = []
    failed_list = []

    # 标记不存在的附件
    for id_ in ids:
        if id_ not in found_ids:
            failed_list.append({"id": id_, "reason": "not_found"})

    for attachment in attachments:
        try:
            await require_team_member(attachment.comment.task.board.team_id, current_user.id)
            token, expires_at = generate_signed_url_token("attachment", attachment.id, current_user.id)
            success_list.append({
                "id": attachment.id,
                "url": f"/api/attachments/{attachment.id}?token={token}",
                "expires_at": expires_at,
            })
        except HTTPException:
            failed_list.append({"id": attachment.id, "reason": "no_permission"})

    return success(data={"success": success_list, "failed": failed_list})
