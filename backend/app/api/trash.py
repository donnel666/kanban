"""垃圾回收站 API 路由"""

from fastapi import APIRouter, HTTPException, status

from app.core.deps import CurrentUser, TeamAdminDep, SystemAdminDep
from app.models import LogModule, LogAction
from app.models.trash import TrashItem, TrashType
from app.models.user import User
from app.schemas.response import success
from app.schemas.trash import TrashItemResponse
from app.services.trash import trash_service
from app.services.system_log import SystemLogService
from app.services.base import NotFoundError, RestoreDependencyError

router = APIRouter(tags=["回收站"])
team_router = APIRouter(prefix="/api/teams/{team_id}/trash", tags=["回收站"])


async def log_trash_operation(
    item_type: TrashType,
    item_name: str,
    action: LogAction,
    operator: User,
    target_id: int,
    target_type: str = "trash",
    extra_desc: str | None = None,
) -> None:
    """记录回收站操作日志

    Args:
        item_type: 项目类型
        item_name: 项目名称
        action: 操作类型
        operator: 操作者
        target_id: 目标ID
        target_type: 目标类型
        extra_desc: 额外描述（可选）
    """
    type_labels = {"board": "看板", "list": "泳道", "task": "任务"}
    type_label = type_labels.get(item_type.value, item_type.value)

    action_labels = {
        LogAction.RESTORE: "恢复",
        LogAction.DELETE: "永久删除",
        LogAction.EMPTY: "",  # 清空操作有特殊描述
    }
    action_label = action_labels.get(action, "操作")

    if action == LogAction.EMPTY:
        description = extra_desc or f"清空回收站"
    else:
        description = f"{action_label}{type_label}: {item_name}"

    await SystemLogService.log(
        module=LogModule.TRASH,
        action=action,
        description=description,
        operator=operator,
        target_type=target_type,
        target_id=target_id,
    )


@router.get("/api/trash")
async def get_all_trash_items(_: SystemAdminDep, item_type: TrashType | None = None):
    """获取所有团队的回收站列表（仅管理员）"""
    items = await trash_service.get_all_trash_items(item_type)
    return success([TrashItemResponse.from_orm_with_user(item) for item in items])


@team_router.get("")
async def get_trash_items(team: TeamAdminDep, item_type: TrashType | None = None):
    """获取指定团队的回收站列表"""
    items = await trash_service.get_trash_items(team.id, item_type)
    return success([TrashItemResponse.from_orm_with_user(item) for item in items])


@team_router.post("/{item_id}/restore")
async def restore_item(team: TeamAdminDep, item_id: int, current_user: CurrentUser):
    """恢复回收站项目"""
    try:
        item = await trash_service.restore_item(item_id, team.id, operator=current_user)
        item_name = item.item_data.get("name") or item.item_data.get("title")

        await log_trash_operation(
            item_type=item.item_type,
            item_name=item_name,
            action=LogAction.RESTORE,
            operator=current_user,
            target_id=item_id,
        )

        return success(message="恢复成功")

    except RestoreDependencyError as e:
        # 依赖错误：返回 400 并附带提示
        detail = {"message": e.message}
        if e.hint:
            detail["hint"] = e.hint
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=detail)

    except NotFoundError as e:
        # 项目不存在：返回 404
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": e.message}
        )


@team_router.delete("/{item_id}")
async def delete_permanently(team: TeamAdminDep, item_id: int, current_user: CurrentUser):
    """永久删除回收站项目"""
    try:
        item_info = await trash_service.delete_permanently(item_id, team.id)
        item_name = item_info["item_data"].get("name") or item_info["item_data"].get("title")

        await log_trash_operation(
            item_type=item_info["item_type"],
            item_name=item_name,
            action=LogAction.DELETE,
            operator=current_user,
            target_id=item_id,
        )

        return success(message="已永久删除")

    except NotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"message": e.message}
        )


@team_router.delete("")
async def empty_trash(team: TeamAdminDep, current_user: CurrentUser):
    """清空回收站"""
    await trash_service.empty_trash(team.id)

    await log_trash_operation(
        item_type=TrashType.BOARD,  # 占位，不影响日志
        item_name="",
        action=LogAction.EMPTY,
        operator=current_user,
        target_id=team.id,
        target_type="team",
        extra_desc=f"清空团队 {team.name} 的回收站",
    )

    return success(message="回收站已清空")
