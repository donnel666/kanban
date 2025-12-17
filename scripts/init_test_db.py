#!/usr/bin/env python3
"""
初始化测试数据库脚本

使用方法：
1. cd backend
2. python ../scripts/init_test_db.py

此脚本会：
1. 删除现有数据库并重新创建
2. 创建管理员用户 Admin123
3. 创建测试团队、看板、泳道
4. 创建测试任务数据
"""

import asyncio
import random
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys

# 添加 backend 目录到 Python 路径
backend_dir = Path(__file__).parent.parent / "backend"
sys.path.insert(0, str(backend_dir))

from tortoise import Tortoise
from app.core.config import TORTOISE_ORM
from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.models.team import Team, TeamMember, TeamRole
from app.models.board import Board, BoardList
from app.models.task import Task, TaskItem, TaskPriority, TaskLog, TaskLogType


def format_date(dt: datetime) -> str:
    """格式化日期"""
    return f"{dt.year}年{dt.month}月{dt.day}日"


async def init_db():
    """初始化数据库"""
    # 删除现有数据库文件
    db_path = backend_dir / "data" / "kanban.db"
    if db_path.exists():
        print(f"删除现有数据库: {db_path}")
        os.remove(db_path)
    
    # 确保 data 目录存在
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    # 初始化数据库
    await Tortoise.init(config=TORTOISE_ORM)
    await Tortoise.generate_schemas()
    print("数据库初始化完成")


async def create_admin():
    """创建管理员用户"""
    admin = await User.create(
        username="Admin123",
        hashed_password=get_password_hash("Admin123"),
        display_name="管理员",
        role=UserRole.ADMIN,
        is_active=True,
    )
    print(f"创建管理员: Admin123 / Admin123")
    return admin


async def create_test_users():
    """创建测试用户"""
    users = []
    test_users = [
        ("zhangsan", "张三"),
        ("lisi", "李四"),
        ("wangwu", "王五"),
        ("zhaoliu", "赵六"),
    ]
    
    for username, display_name in test_users:
        user = await User.create(
            username=username,
            hashed_password=get_password_hash("123456"),
            display_name=display_name,
            role=UserRole.MEMBER,
            is_active=True,
        )
        users.append(user)
        print(f"创建用户: {username} / 123456 ({display_name})")
    
    return users


async def create_team(admin: User, members: list[User]):
    """创建测试团队"""
    team = await Team.create(
        name="产品研发团队",
        description="负责产品的设计、开发和维护工作",
        creator_id=admin.id,
    )
    
    # 添加管理员为团队管理员
    await TeamMember.create(
        team_id=team.id,
        user_id=admin.id,
        role=TeamRole.ADMIN,
    )
    
    # 添加其他成员
    for user in members:
        await TeamMember.create(
            team_id=team.id,
            user_id=user.id,
            role=TeamRole.MEMBER,
        )
    
    print(f"创建团队: {team.name}")
    return team


async def create_board(team: Team, admin: User):
    """创建测试看板"""
    board = await Board.create(
        name="Q1 产品迭代",
        description="2024年第一季度产品迭代任务管理",
        team_id=team.id,
        creator_id=admin.id,
    )
    
    # 创建泳道
    lists_data = [
        ("待办", 0),
        ("进行中", 1),
        ("测试中", 2),
        ("已完成", 3),
    ]
    
    lists = []
    for name, position in lists_data:
        board_list = await BoardList.create(
            name=name,
            board_id=board.id,
            position=position,
        )
        lists.append(board_list)
    
    print(f"创建看板: {board.name}，泳道: {[l[0] for l in lists_data]}")
    return board, lists


async def create_test_tasks(board: Board, lists: list[BoardList], all_users: list[User]):
    """创建测试任务"""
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

    priorities = list(TaskPriority)
    creator = all_users[0]  # 管理员为创建者
    
    task_count = 0
    
    for board_list in lists:
        # 每个泳道创建不同数量的任务
        if board_list.name == "待办":
            num_tasks = 8
        elif board_list.name == "进行中":
            num_tasks = 5
        elif board_list.name == "测试中":
            num_tasks = 3
        else:  # 已完成
            num_tasks = 6
        
        for i in range(num_tasks):
            # 随机选择优先级
            priority = random.choice(priorities)

            # 随机截止日期
            if board_list.name == "已完成":
                days_offset = random.randint(-10, -1)  # 已过期
            elif board_list.name == "待办":
                days_offset = random.randint(3, 14)  # 未来
            else:
                days_offset = random.randint(-2, 7)  # 可能过期
            
            now = datetime.now(timezone.utc)
            due_date = now + timedelta(days=days_offset)
            original_due_date = due_date  # 原始截止日期

            # 随机负责人
            assignee = random.choice(all_users)

            # 随机创建时间（1-14天前）
            created_days_ago = random.randint(1, 14)
            created_at = now - timedelta(days=created_days_ago)

            # 创建任务
            task = await Task.create(
                title=random.choice(task_titles),
                description=f"这是一个测试任务的描述，用于验证看板功能。\n\n任务编号：{board_list.name}-{i+1}",
                list_id=board_list.id,
                board_id=board.id,
                position=i,
                priority=priority,
                due_date=due_date,
                original_due_date=original_due_date,
                assignee_id=assignee.id,
                creator_id=creator.id,
            )
            # 手动设置创建时间
            task.created_at = created_at
            await task.save()

            # 随机添加参与人
            if len(all_users) > 1:
                num_participants = random.randint(0, min(2, len(all_users) - 1))
                if num_participants > 0:
                    available = [u for u in all_users if u.id != assignee.id]
                    participants = random.sample(available, min(num_participants, len(available)))
                    await task.participants.add(*participants)

            # 记录创建任务日志
            await TaskLog.create(
                task_id=task.id,
                log_type=TaskLogType.TASK_CREATED,
                content=f"{format_date(created_at)} 创建了本任务",
                user_id=creator.id,
                created_at=created_at,
            )

            # 随机添加子任务（2-5个）
            num_items = random.randint(2, 5)
            selected_items = random.sample(sub_task_titles, num_items)
            
            # 已完成泳道的任务，所有子任务都完成
            all_completed = board_list.name == "已完成"
            
            for j, item_title in enumerate(selected_items):
                if all_completed:
                    completed = True
                else:
                    completed = random.choice([True, False, False])  # 33%概率完成
                
                item_completed_at = None
                if completed:
                    item_completed_at = created_at + timedelta(days=random.randint(1, 5))
                
                await TaskItem.create(
                    title=item_title,
                    completed=completed,
                    completed_at=item_completed_at,
                    position=j,
                    task_id=task.id,
                )

            # 检查是否所有子任务都完成
            items = await TaskItem.filter(task_id=task.id)
            if items and all(item.completed for item in items):
                task.completed_at = now - timedelta(hours=random.randint(1, 48))
                await task.save()
                
                # 记录任务完成日志
                task_duration = (task.completed_at - task.created_at).days
                await TaskLog.create(
                    task_id=task.id,
                    log_type=TaskLogType.TASK_COMPLETED,
                    content=f"{format_date(task.completed_at)} 耗时{task_duration}天完成了本任务",
                    user_id=creator.id,
                    duration_days=task_duration,
                )
            
            # 模拟部分任务有延期记录
            if board_list.name in ["进行中", "测试中"] and random.random() < 0.3:
                postpone_days = random.choice([1, 3, 7])
                task.due_date = task.due_date + timedelta(days=postpone_days)
                await task.save()
                
                await TaskLog.create(
                    task_id=task.id,
                    log_type=TaskLogType.DUE_DATE_POSTPONED,
                    content=f"{format_date(now)} 延后了{postpone_days}天",
                    user_id=creator.id,
                    duration_days=postpone_days,
                )

            task_count += 1

    print(f"创建测试任务: {task_count} 个")


async def main():
    """主函数"""
    print("=" * 50)
    print("初始化测试数据库")
    print("=" * 50)
    
    await init_db()
    
    # 创建用户
    admin = await create_admin()
    users = await create_test_users()
    all_users = [admin] + users
    
    # 创建团队
    team = await create_team(admin, users)
    
    # 创建看板
    board, lists = await create_board(team, admin)
    
    # 创建测试任务
    await create_test_tasks(board, lists, all_users)
    
    await Tortoise.close_connections()
    
    print("=" * 50)
    print("测试数据初始化完成！")
    print("")
    print("管理员账号: Admin123")
    print("管理员密码: Admin123")
    print("")
    print("测试用户: zhangsan, lisi, wangwu, zhaoliu")
    print("测试密码: 123456")
    print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
