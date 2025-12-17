"""生成测试任务数据的脚本"""

import asyncio
import random
from datetime import datetime, timedelta

from tortoise import Tortoise

from app.core.config import TORTOISE_ORM
from app.models.board import Board, BoardList
from app.models.task import Task, TaskItem, TaskPriority, TaskLog, TaskLogType
from app.models.user import User


async def init_db():
    """初始化数据库连接"""
    await Tortoise.init(config=TORTOISE_ORM)


async def close_db():
    """关闭数据库连接"""
    await Tortoise.close_connections()


async def clear_tasks(board_id: int):
    """清空指定看板的所有任务和日志"""
    # 获取所有任务ID
    task_ids = await Task.filter(board_id=board_id).values_list("id", flat=True)
    # 删除日志
    await TaskLog.filter(task_id__in=task_ids).delete()
    # 删除任务
    await Task.filter(board_id=board_id).delete()
    print(f"已清空看板 {board_id} 的所有任务和日志")


async def create_test_tasks(board_id: int):
    """为指定看板的每个泳道创建10个测试任务"""
    board = await Board.get_or_none(id=board_id)
    if not board:
        print(f"看板 {board_id} 不存在")
        return

    lists = await BoardList.filter(board_id=board_id)
    if not lists:
        print(f"看板 {board_id} 没有泳道")
        return

    # 获取第一个用户作为创建者
    user = await User.first()
    if not user:
        print("没有用户，请先创建用户")
        return

    # 获取所有用户用于随机分配
    all_users = await User.all()

    priorities = list(TaskPriority)
    task_titles = [
        "修复登录页面样式问题",
        "实现用户头像上传功能",
        "优化数据库查询性能",
        "添加单元测试覆盖",
        "更新API文档",
        "重构用户认证模块",
        "实现消息通知功能",
        "设计新的仪表盘界面",
        "修复跨域请求问题",
        "添加数据导出功能",
        "优化前端打包体积",
        "实现权限管理系统",
        "添加操作日志记录",
        "修复移动端兼容问题",
        "实现文件预览功能",
        "优化图片加载速度",
        "添加全局搜索功能",
        "实现数据备份功能",
        "修复内存泄漏问题",
        "添加多语言支持",
    ]

    sub_task_titles = [
        "编写需求文档",
        "设计数据结构",
        "实现后端接口",
        "实现前端页面",
        "编写单元测试",
        "代码审查",
        "部署到测试环境",
        "用户验收测试",
    ]

    for board_list in lists:
        print(f"为泳道 '{board_list.name}' 创建任务...")
        for i in range(10):
            # 随机选择优先级
            priority = random.choice(priorities)

            # 随机截止日期（-3天到+14天）
            days_offset = random.randint(-3, 14)
            due_date = datetime.utcnow() + timedelta(days=days_offset)

            # 随机负责人
            assignee = random.choice(all_users) if all_users else None

            # 随机创建时间（1-14天前）
            created_days_ago = random.randint(1, 14)
            created_at = datetime.utcnow() - timedelta(days=created_days_ago)

            # 创建任务
            task = await Task.create(
                title=random.choice(task_titles),
                description=f"这是一个测试任务的描述，用于验证看板功能。\n\n任务编号：{board_list.name}-{i+1}",
                list_id=board_list.id,
                board_id=board_id,
                position=i,
                priority=priority,
                due_date=due_date,
                assignee_id=assignee.id if assignee else None,
                creator_id=user.id,
            )
            # 手动设置创建时间
            task.created_at = created_at
            await task.save()

            # 随机添加参与人（0-3个）
            if all_users and len(all_users) > 1:
                num_participants = random.randint(0, min(3, len(all_users)))
                if num_participants > 0:
                    participants = random.sample(all_users, num_participants)
                    await task.participants.add(*participants)

            # 记录创建任务日志
            await TaskLog.create(
                task_id=task.id,
                log_type=TaskLogType.TASK_CREATED,
                content=f"{created_at.year}年{created_at.month}月{created_at.day}日 创建了本任务",
                user_id=user.id,
            )

            # 随机添加子任务（2-5个）
            num_items = random.randint(2, 5)
            selected_items = random.sample(sub_task_titles, num_items)
            for j, item_title in enumerate(selected_items):
                # 随机完成状态
                completed = random.choice([True, False, False])  # 33%概率完成
                item_created = created_at + timedelta(hours=random.randint(1, 24))
                item_completed_at = None
                
                if completed:
                    item_completed_at = item_created + timedelta(days=random.randint(1, 5))
                
                item = await TaskItem.create(
                    title=item_title,
                    completed=completed,
                    completed_at=item_completed_at,
                    position=j,
                    task_id=task.id,
                )
                
                # 记录添加子任务日志
                await TaskLog.create(
                    task_id=task.id,
                    log_type=TaskLogType.ITEM_ADDED,
                    content=f"{item_created.year}年{item_created.month}月{item_created.day}日 添加了子任务「{item_title}」",
                    user_id=user.id,
                )
                
                # 记录完成子任务日志
                if completed and item_completed_at:
                    duration = (item_completed_at - item_created).days
                    await TaskLog.create(
                        task_id=task.id,
                        log_type=TaskLogType.ITEM_COMPLETED,
                        content=f"{item_completed_at.year}年{item_completed_at.month}月{item_completed_at.day}日 耗时{duration}天完成了子任务「{item_title}」",
                        user_id=user.id,
                        duration_days=duration,
                    )

            # 检查是否所有子任务都完成，如果是则设置completed_at
            items = await TaskItem.filter(task_id=task.id)
            if items and all(item.completed for item in items):
                task.completed_at = datetime.utcnow() - timedelta(hours=random.randint(1, 48))
                await task.save()
                
                # 记录任务完成日志
                task_duration = (task.completed_at - task.created_at).days
                await TaskLog.create(
                    task_id=task.id,
                    log_type=TaskLogType.TASK_COMPLETED,
                    content=f"{task.completed_at.year}年{task.completed_at.month}月{task.completed_at.day}日 耗时{task_duration}天完成了本任务",
                    user_id=user.id,
                    duration_days=task_duration,
                )

        print(f"  已创建 10 个任务")

    print("测试数据创建完成！")


async def main():
    """主函数"""
    await init_db()
    
    # 看板ID，根据实际情况修改
    board_id = 2
    
    # 清空旧任务
    await clear_tasks(board_id)
    
    # 创建测试任务
    await create_test_tasks(board_id)
    
    await close_db()


if __name__ == "__main__":
    asyncio.run(main())
