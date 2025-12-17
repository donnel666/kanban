# 系统日志服务

from datetime import datetime
from typing import Optional
from tortoise.queryset import QuerySet

from app.models import SystemLog, LogModule, LogAction, LogStatus, User


class SystemLogService:
    """系统日志服务"""

    @staticmethod
    async def log(
        module: LogModule,
        action: LogAction,
        description: str,
        operator: Optional[User] = None,
        status: LogStatus = LogStatus.SUCCESS,
        target_type: Optional[str] = None,
        target_id: Optional[int] = None,
        old_value: Optional[dict] = None,
        new_value: Optional[dict] = None,
        extra: Optional[dict] = None,
    ) -> SystemLog:
        """记录系统日志"""
        return await SystemLog.create(
            module=module,
            action=action,
            status=status,
            description=description,
            operator_id=operator.id if operator else None,
            target_type=target_type,
            target_id=target_id,
            old_value=old_value,
            new_value=new_value,
            extra=extra,
        )

    @staticmethod
    async def get_logs(
        module: Optional[LogModule] = None,
        action: Optional[LogAction] = None,
        operator_id: Optional[int] = None,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[SystemLog], int]:
        """获取系统日志列表

        Args:
            module: 操作模块
            action: 操作动作
            operator_id: 操作人ID
            start_time: 开始时间
            end_time: 结束时间
            limit: 每页数量
            offset: 偏移量
        """
        query: QuerySet[SystemLog] = SystemLog.all()
        if module:
            query = query.filter(module=module)
        if action:
            query = query.filter(action=action)
        if operator_id:
            query = query.filter(operator_id=operator_id)
        if start_time:
            query = query.filter(created_at__gte=start_time)
        if end_time:
            query = query.filter(created_at__lte=end_time)

        total = await query.count()
        logs = await query.offset(offset).limit(limit)
        return list(logs), total
