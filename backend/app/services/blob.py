"""Blob 服务层

提供 FileBlob 引用管理功能，供 service 层和 api 层使用。
"""

from tortoise.expressions import F

from app.models.task import Attachment, FileBlob, TaskComment, TaskImage


async def release_blob(blob_id: int, connection=None):
    """
    释放FileBlob引用（引用计数减1，归零时删除）

    Args:
        blob_id: 要释放的blob ID
        connection: 数据库连接（可选，用于事务）
    """
    query = FileBlob.filter(id=blob_id)
    if connection:
        query = query.using_db(connection)
    await query.update(ref_count=F("ref_count") - 1)

    # 立即删除引用计数 <= 0 的 blob（在同一事务中执行，避免竞态）
    # 注意：调用方应确保在事务中调用此函数
    delete_query = FileBlob.filter(id=blob_id, ref_count__lte=0)
    if connection:
        delete_query = delete_query.using_db(connection)
    await delete_query.delete()


async def release_blobs(blob_ids: list[int], connection=None):
    """
    批量释放FileBlob引用

    Args:
        blob_ids: 要释放的blob ID列表
        connection: 数据库连接（可选）
    """
    for blob_id in blob_ids:
        await release_blob(blob_id, connection)


async def cleanup_blobs_for_tasks(task_ids: list[int]) -> list[int]:
    """
    获取任务相关的所有blob ID（用于删除任务前收集需要释放的blob）

    Args:
        task_ids: 任务ID列表

    Returns:
        需要释放的blob ID列表
    """
    if not task_ids:
        return []

    blob_ids = []

    # 收集任务图片的blob_id
    task_image_blob_ids = await TaskImage.filter(task_id__in=task_ids).values_list(
        "blob_id", flat=True
    )
    blob_ids.extend(task_image_blob_ids)

    # 收集任务评论附件的blob_id
    comment_ids = await TaskComment.filter(task_id__in=task_ids).values_list(
        "id", flat=True
    )
    if comment_ids:
        attachment_blob_ids = await Attachment.filter(
            comment_id__in=list(comment_ids)
        ).values_list("blob_id", flat=True)
        blob_ids.extend(attachment_blob_ids)

    return list(blob_ids)


async def release_task_blobs(task_ids: list[int], connection=None):
    """收集并释放任务相关的所有blob引用"""
    if not task_ids:
        return
    images = await TaskImage.filter(task_id__in=task_ids).all()
    comment_ids = await TaskComment.filter(task_id__in=task_ids).values_list("id", flat=True)
    attachments = await Attachment.filter(comment_id__in=list(comment_ids)).all() if comment_ids else []
    for img in images:
        await release_blob(img.blob_id, connection)
    for att in attachments:
        await release_blob(att.blob_id, connection)
