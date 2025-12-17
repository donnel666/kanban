"""系统API路由"""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status

from app.core.config import settings
from app.core.deps import SystemAdminDep
from app.core.security import create_access_token, get_password_hash
from app.models import LogModule, LogAction, User, UserRole, Task, Team, Board
from app.schemas.system import SystemStatusResponse, SystemActivateRequest
from app.schemas.auth import TokenData
from app.services import SystemLogService

router = APIRouter(prefix="/api/system", tags=["系统"])


@router.get("/status", response_model=dict)
async def get_system_status():
    """获取系统激活状态"""
    user_count = await User.all().count()
    activated = user_count > 0

    return {
        "code": 0,
        "message": "ok",
        "data": SystemStatusResponse(activated=activated).model_dump(),
    }


@router.post("/activate", response_model=dict)
async def activate_system(request: SystemActivateRequest):
    """激活系统，创建首位管理员"""
    # 检查系统是否已激活
    user_count = await User.all().count()
    if user_count > 0:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="系统已激活",
        )

    # 创建管理员用户
    admin = await User.create(
        username=request.username,
        hashed_password=get_password_hash(request.password),
        display_name=request.display_name,
        role=UserRole.ADMIN,
        is_active=True,
    )

    # 生成Token
    expire_delta = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    expires_at = datetime.now(timezone.utc) + expire_delta
    access_token = create_access_token(
        data={"sub": str(admin.id)}, expires_delta=expire_delta
    )
    token_data = TokenData(access_token=access_token, expires_at=expires_at)

    return {
        "code": 0,
        "message": "系统激活成功",
        "data": token_data.model_dump(),
    }


@router.get("/logs", response_model=dict)
async def get_system_logs(
    _: SystemAdminDep,
    module: Optional[LogModule] = Query(None, description="操作模块"),
    action: Optional[LogAction] = Query(None, description="操作动作"),
    operator_id: Optional[int] = Query(None, description="操作人ID"),
    start_time: Optional[datetime] = Query(None, description="开始时间"),
    end_time: Optional[datetime] = Query(None, description="结束时间"),
    limit: int = Query(50, ge=1, le=100, description="每页数量"),
    offset: int = Query(0, ge=0, description="偏移量"),
):
    """获取系统日志列表（仅管理员）"""
    logs, total = await SystemLogService.get_logs(
        module=module,
        action=action,
        operator_id=operator_id,
        start_time=start_time,
        end_time=end_time,
        limit=limit,
        offset=offset,
    )

    # 收集需要查询的ID
    operator_ids = {log.operator_id for log in logs if log.operator_id}
    target_ids_by_type: dict[str, set[int]] = {"task": set(), "team": set(), "user": set(), "board": set()}
    for log in logs:
        if log.target_type and log.target_id and log.target_type in target_ids_by_type:
            target_ids_by_type[log.target_type].add(log.target_id)

    # 批量查询操作人名称
    operator_names: dict[int, str] = {}
    if operator_ids:
        operators = await User.filter(id__in=operator_ids).values("id", "display_name")
        operator_names = {op["id"]: op["display_name"] for op in operators}

    # 批量查询目标名称
    target_names: dict[str, dict[int, str]] = {"task": {}, "team": {}, "user": {}, "board": {}}
    if target_ids_by_type["task"]:
        tasks = await Task.filter(id__in=target_ids_by_type["task"]).values("id", "title")
        target_names["task"] = {t["id"]: t["title"] for t in tasks}
    if target_ids_by_type["team"]:
        teams = await Team.filter(id__in=target_ids_by_type["team"]).values("id", "name")
        target_names["team"] = {t["id"]: t["name"] for t in teams}
    if target_ids_by_type["user"]:
        users = await User.filter(id__in=target_ids_by_type["user"]).values("id", "display_name")
        target_names["user"] = {u["id"]: u["display_name"] for u in users}
    if target_ids_by_type["board"]:
        boards = await Board.filter(id__in=target_ids_by_type["board"]).values("id", "name")
        target_names["board"] = {b["id"]: b["name"] for b in boards}

    items = []
    for log in logs:
        operator_name = operator_names.get(log.operator_id) if log.operator_id else None
        target_name = None
        if log.target_type and log.target_id and log.target_type in target_names:
            target_name = target_names[log.target_type].get(log.target_id)

        items.append({
            "id": log.id,
            "module": log.module,
            "action": log.action,
            "status": log.status,
            "description": log.description,
            "operator_id": log.operator_id,
            "operator_name": operator_name,
            "target_type": log.target_type,
            "target_id": log.target_id,
            "target_name": target_name,
            "created_at": log.created_at.isoformat(),
        })

    return {
        "code": 0,
        "message": "ok",
        "data": {"items": items, "total": total},
    }
