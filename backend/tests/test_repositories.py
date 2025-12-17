"""Repository层单元测试"""

import pytest
from tortoise.expressions import Q

from app.models.board import Board, BoardList
from app.models.task import Task, TaskItem, TaskComment, TaskLog, TaskLogType, TaskPriority
from app.models.team import Team, TeamMember, TeamRole
from app.models.user import User, UserRole
from app.repositories.base import BaseRepository
from app.repositories.board import BoardRepository, board_repository
from app.repositories.task import (
    TaskRepository,
    TaskItemRepository,
    TaskCommentRepository,
    TaskLogRepository,
    task_repository,
    task_item_repository,
    task_comment_repository,
    task_log_repository,
)
from app.repositories.team import (
    TeamRepository,
    TeamMemberRepository,
    team_repository,
    team_member_repository,
)
from app.repositories.user import UserRepository, user_repository
from app.core.security import get_password_hash


class TestUserRepository:
    """用户仓储测试"""

    @pytest.mark.asyncio
    async def test_create_user(self, db):
        """测试创建用户"""
        user = await user_repository.create(
            username="repo_test_user",
            hashed_password=get_password_hash("password123"),
            display_name="仓储测试用户",
            role=UserRole.MEMBER,
        )
        assert user.id is not None
        assert user.username == "repo_test_user"
        assert user.display_name == "仓储测试用户"

    @pytest.mark.asyncio
    async def test_find_by_username(self, db):
        """测试按用户名查找"""
        await user_repository.create(
            username="find_test_user",
            hashed_password=get_password_hash("password"),
            display_name="查找测试",
        )
        user = await user_repository.find_by_username("find_test_user")
        assert user is not None
        assert user.username == "find_test_user"

    @pytest.mark.asyncio
    async def test_find_by_username_not_found(self, db):
        """测试查找不存在的用户名"""
        user = await user_repository.find_by_username("not_exist")
        assert user is None

    @pytest.mark.asyncio
    async def test_search_users(self, db):
        """测试搜索用户"""
        await user_repository.create(
            username="search_user1",
            hashed_password=get_password_hash("password"),
            display_name="搜索用户一",
        )
        await user_repository.create(
            username="search_user2",
            hashed_password=get_password_hash("password"),
            display_name="搜索用户二",
        )
        
        results = await user_repository.search_users("search_user", limit=10)
        assert len(results) == 2

    @pytest.mark.asyncio
    async def test_search_users_exclude_user(self, db):
        """测试搜索用户排除指定用户"""
        user1 = await user_repository.create(
            username="exclude_test1",
            hashed_password=get_password_hash("password"),
            display_name="排除测试一",
        )
        await user_repository.create(
            username="exclude_test2",
            hashed_password=get_password_hash("password"),
            display_name="排除测试二",
        )
        
        results = await user_repository.search_users(
            "exclude_test",
            exclude_user_id=user1.id,
            limit=10,
        )
        assert len(results) == 1
        assert results[0].username == "exclude_test2"

    @pytest.mark.asyncio
    async def test_paginate_users(self, db):
        """测试分页查询"""
        for i in range(5):
            await user_repository.create(
                username=f"page_user_{i}",
                hashed_password=get_password_hash("password"),
                display_name=f"分页用户{i}",
            )
        
        result = await user_repository.paginate(page=1, page_size=2)
        assert result.total >= 5
        assert len(result.items) == 2
        assert result.page == 1
        assert result.page_size == 2


class TestTeamRepository:
    """团队仓储测试"""

    @pytest.mark.asyncio
    async def test_create_team(self, db):
        """测试创建团队"""
        creator = await user_repository.create(
            username="team_creator",
            hashed_password=get_password_hash("password"),
            display_name="团队创建者",
        )
        team = await team_repository.create(
            name="测试团队",
            description="团队描述",
            creator_id=creator.id,
        )
        assert team.id is not None
        assert team.name == "测试团队"

    @pytest.mark.asyncio
    async def test_find_by_name(self, db):
        """测试按名称查找团队"""
        creator = await user_repository.create(
            username="team_finder",
            hashed_password=get_password_hash("password"),
            display_name="团队查找者",
        )
        await team_repository.create(
            name="唯一团队名",
            creator_id=creator.id,
        )
        
        team = await team_repository.find_by_name("唯一团队名")
        assert team is not None
        assert team.name == "唯一团队名"

    @pytest.mark.asyncio
    async def test_get_user_teams(self, db):
        """测试获取用户团队"""
        creator = await user_repository.create(
            username="multi_team_user",
            hashed_password=get_password_hash("password"),
            display_name="多团队用户",
        )
        
        team1 = await team_repository.create(name="团队A", creator_id=creator.id)
        team2 = await team_repository.create(name="团队B", creator_id=creator.id)
        
        await team_member_repository.add_member(team1.id, creator.id, TeamRole.ADMIN)
        await team_member_repository.add_member(team2.id, creator.id, TeamRole.ADMIN)
        
        teams = await team_repository.get_user_teams(creator.id)
        assert len(teams) == 2


class TestTeamMemberRepository:
    """团队成员仓储测试"""

    @pytest.mark.asyncio
    async def test_add_member(self, db):
        """测试添加成员"""
        creator = await user_repository.create(
            username="member_test_creator",
            hashed_password=get_password_hash("password"),
            display_name="成员测试创建者",
        )
        team = await team_repository.create(name="成员测试团队", creator_id=creator.id)
        
        member = await team_member_repository.add_member(
            team.id, creator.id, TeamRole.ADMIN
        )
        assert member.team_id == team.id
        assert member.user_id == creator.id
        assert member.role == TeamRole.ADMIN

    @pytest.mark.asyncio
    async def test_get_membership(self, db):
        """测试获取成员关系"""
        creator = await user_repository.create(
            username="membership_test",
            hashed_password=get_password_hash("password"),
            display_name="成员关系测试",
        )
        team = await team_repository.create(name="成员关系团队", creator_id=creator.id)
        await team_member_repository.add_member(team.id, creator.id, TeamRole.ADMIN)
        
        membership = await team_member_repository.get_membership(team.id, creator.id)
        assert membership is not None
        assert membership.role == TeamRole.ADMIN

    @pytest.mark.asyncio
    async def test_get_team_members(self, db):
        """测试获取团队成员列表"""
        creator = await user_repository.create(
            username="member_list_creator",
            hashed_password=get_password_hash("password"),
            display_name="成员列表创建者",
        )
        member = await user_repository.create(
            username="member_list_member",
            hashed_password=get_password_hash("password"),
            display_name="成员列表成员",
        )
        team = await team_repository.create(name="成员列表团队", creator_id=creator.id)
        
        await team_member_repository.add_member(team.id, creator.id, TeamRole.ADMIN)
        await team_member_repository.add_member(team.id, member.id, TeamRole.MEMBER)
        
        members = await team_member_repository.get_team_members(team.id)
        assert len(members) == 2

    @pytest.mark.asyncio
    async def test_count_members(self, db):
        """测试统计成员数"""
        creator = await user_repository.create(
            username="count_test",
            hashed_password=get_password_hash("password"),
            display_name="统计测试",
        )
        team = await team_repository.create(name="统计测试团队", creator_id=creator.id)
        await team_member_repository.add_member(team.id, creator.id, TeamRole.ADMIN)
        
        count = await team_member_repository.count_members(team.id)
        assert count == 1


class TestBoardRepository:
    """看板仓储测试"""

    @pytest.mark.asyncio
    async def test_create_board(self, db):
        """测试创建看板"""
        creator = await user_repository.create(
            username="board_creator",
            hashed_password=get_password_hash("password"),
            display_name="看板创建者",
        )
        team = await team_repository.create(name="看板团队", creator_id=creator.id)
        
        board = await board_repository.create(
            name="测试看板",
            description="看板描述",
            team_id=team.id,
            creator_id=creator.id,
        )
        assert board.id is not None
        assert board.name == "测试看板"

    @pytest.mark.asyncio
    async def test_get_team_boards(self, db):
        """测试获取团队看板"""
        creator = await user_repository.create(
            username="team_board_test",
            hashed_password=get_password_hash("password"),
            display_name="团队看板测试",
        )
        team = await team_repository.create(name="团队看板团队", creator_id=creator.id)
        
        await board_repository.create(
            name="看板1", team_id=team.id, creator_id=creator.id
        )
        await board_repository.create(
            name="看板2", team_id=team.id, creator_id=creator.id
        )
        
        boards = await board_repository.get_team_boards(team.id)
        assert len(boards) == 2


class TestTaskRepository:
    """任务仓储测试"""

    @pytest.mark.asyncio
    async def test_create_task(self, db):
        """测试创建任务"""
        creator = await user_repository.create(
            username="task_creator",
            hashed_password=get_password_hash("password"),
            display_name="任务创建者",
        )
        team = await team_repository.create(name="任务团队", creator_id=creator.id)
        board = await board_repository.create(
            name="任务看板", team_id=team.id, creator_id=creator.id
        )
        board_list = await BoardList.create(
            name="待办", board_id=board.id, position=1
        )
        
        task = await task_repository.create(
            title="测试任务",
            description="任务描述",
            board_id=board.id,
            list_id=board_list.id,
            creator_id=creator.id,
            position=1,
        )
        assert task.id is not None
        assert task.title == "测试任务"

    @pytest.mark.asyncio
    async def test_get_list_tasks(self, db):
        """测试获取列表任务"""
        creator = await user_repository.create(
            username="list_task_test",
            hashed_password=get_password_hash("password"),
            display_name="列表任务测试",
        )
        team = await team_repository.create(name="列表任务团队", creator_id=creator.id)
        board = await board_repository.create(
            name="列表任务看板", team_id=team.id, creator_id=creator.id
        )
        board_list = await BoardList.create(
            name="进行中", board_id=board.id, position=1
        )
        
        await task_repository.create(
            title="任务1", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=1
        )
        await task_repository.create(
            title="任务2", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=2
        )
        
        tasks = await task_repository.get_list_tasks(board_list.id)
        assert len(tasks) == 2

    @pytest.mark.asyncio
    async def test_get_max_position(self, db):
        """测试获取最大位置"""
        creator = await user_repository.create(
            username="max_pos_test",
            hashed_password=get_password_hash("password"),
            display_name="最大位置测试",
        )
        team = await team_repository.create(name="最大位置团队", creator_id=creator.id)
        board = await board_repository.create(
            name="最大位置看板", team_id=team.id, creator_id=creator.id
        )
        board_list = await BoardList.create(
            name="已完成", board_id=board.id, position=1
        )
        
        await task_repository.create(
            title="任务1", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=5
        )
        await task_repository.create(
            title="任务2", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=10
        )
        
        max_pos = await task_repository.get_max_position(board_list.id)
        assert max_pos == 10


class TestTaskItemRepository:
    """任务子项仓储测试"""

    @pytest.mark.asyncio
    async def test_create_task_item(self, db):
        """测试创建子任务"""
        creator = await user_repository.create(
            username="item_creator",
            hashed_password=get_password_hash("password"),
            display_name="子任务创建者",
        )
        team = await team_repository.create(name="子任务团队", creator_id=creator.id)
        board = await board_repository.create(
            name="子任务看板", team_id=team.id, creator_id=creator.id
        )
        board_list = await BoardList.create(
            name="待办", board_id=board.id, position=1
        )
        task = await task_repository.create(
            title="父任务", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=1
        )
        
        item = await task_item_repository.create(
            title="子任务1",
            task_id=task.id,
            position=1,
        )
        assert item.id is not None
        assert item.title == "子任务1"

    @pytest.mark.asyncio
    async def test_get_task_items(self, db):
        """测试获取任务子项列表"""
        creator = await user_repository.create(
            username="items_test",
            hashed_password=get_password_hash("password"),
            display_name="子项列表测试",
        )
        team = await team_repository.create(name="子项列表团队", creator_id=creator.id)
        board = await board_repository.create(
            name="子项列表看板", team_id=team.id, creator_id=creator.id
        )
        board_list = await BoardList.create(
            name="待办", board_id=board.id, position=1
        )
        task = await task_repository.create(
            title="任务", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=1
        )
        
        await task_item_repository.create(title="子项1", task_id=task.id, position=1)
        await task_item_repository.create(title="子项2", task_id=task.id, position=2)
        
        items = await task_item_repository.get_task_items(task.id)
        assert len(items) == 2


class TestTaskLogRepository:
    """任务日志仓储测试"""

    @pytest.mark.asyncio
    async def test_create_log(self, db):
        """测试创建日志"""
        creator = await user_repository.create(
            username="log_creator",
            hashed_password=get_password_hash("password"),
            display_name="日志创建者",
        )
        team = await team_repository.create(name="日志团队", creator_id=creator.id)
        board = await board_repository.create(
            name="日志看板", team_id=team.id, creator_id=creator.id
        )
        board_list = await BoardList.create(
            name="待办", board_id=board.id, position=1
        )
        task = await task_repository.create(
            title="日志任务", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=1
        )
        
        log = await task_log_repository.create_log(
            task_id=task.id,
            user_id=creator.id,
            log_type=TaskLogType.TASK_CREATED,
            content="创建了任务",
        )
        assert log.id is not None
        assert log.log_type == TaskLogType.TASK_CREATED

    @pytest.mark.asyncio
    async def test_create_log_with_duration(self, db):
        """测试创建带耗时的日志"""
        creator = await user_repository.create(
            username="duration_log_creator",
            hashed_password=get_password_hash("password"),
            display_name="耗时日志创建者",
        )
        team = await team_repository.create(name="耗时日志团队", creator_id=creator.id)
        board = await board_repository.create(
            name="耗时日志看板", team_id=team.id, creator_id=creator.id
        )
        board_list = await BoardList.create(
            name="待办", board_id=board.id, position=1
        )
        task = await task_repository.create(
            title="耗时任务", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=1
        )
        
        log = await task_log_repository.create_log(
            task_id=task.id,
            user_id=creator.id,
            log_type=TaskLogType.TASK_COMPLETED,
            content="完成了任务",
            duration_days=5,
        )
        assert log.duration_days == 5

    @pytest.mark.asyncio
    async def test_get_task_logs(self, db):
        """测试获取任务日志"""
        creator = await user_repository.create(
            username="logs_test",
            hashed_password=get_password_hash("password"),
            display_name="日志列表测试",
        )
        team = await team_repository.create(name="日志列表团队", creator_id=creator.id)
        board = await board_repository.create(
            name="日志列表看板", team_id=team.id, creator_id=creator.id
        )
        board_list = await BoardList.create(
            name="待办", board_id=board.id, position=1
        )
        task = await task_repository.create(
            title="多日志任务", board_id=board.id, list_id=board_list.id,
            creator_id=creator.id, position=1
        )
        
        await task_log_repository.create_log(
            task_id=task.id, user_id=creator.id,
            log_type=TaskLogType.TASK_CREATED, content="创建"
        )
        await task_log_repository.create_log(
            task_id=task.id, user_id=creator.id,
            log_type=TaskLogType.ITEM_ADDED, content="添加子任务"
        )
        
        logs = await task_log_repository.get_task_logs(task.id)
        assert len(logs) == 2


class TestBaseRepository:
    """基础仓储测试"""

    @pytest.mark.asyncio
    async def test_get_by_id(self, db):
        """测试按ID获取"""
        user = await user_repository.create(
            username="get_by_id_test",
            hashed_password=get_password_hash("password"),
            display_name="ID获取测试",
        )
        
        found = await user_repository.get_by_id(user.id)
        assert found is not None
        assert found.id == user.id

    @pytest.mark.asyncio
    async def test_get_by_id_not_found(self, db):
        """测试按ID获取不存在的记录"""
        found = await user_repository.get_by_id(99999)
        assert found is None

    @pytest.mark.asyncio
    async def test_update(self, db):
        """测试更新"""
        user = await user_repository.create(
            username="update_test",
            hashed_password=get_password_hash("password"),
            display_name="更新前",
        )
        
        updated = await user_repository.update(user, display_name="更新后")
        assert updated.display_name == "更新后"

    @pytest.mark.asyncio
    async def test_delete_by_id(self, db):
        """测试按ID删除"""
        user = await user_repository.create(
            username="delete_test",
            hashed_password=get_password_hash("password"),
            display_name="删除测试",
        )
        user_id = user.id
        
        result = await user_repository.delete_by_id(user_id)
        assert result is True
        
        found = await user_repository.get_by_id(user_id)
        assert found is None

    @pytest.mark.asyncio
    async def test_exists(self, db):
        """测试存在性检查"""
        user = await user_repository.create(
            username="exists_test",
            hashed_password=get_password_hash("password"),
            display_name="存在测试",
        )
        
        exists = await user_repository.exists(id=user.id)
        assert exists is True
        
        exists = await user_repository.exists(id=99999)
        assert exists is False

    @pytest.mark.asyncio
    async def test_count(self, db):
        """测试计数"""
        initial_count = await user_repository.count()
        
        await user_repository.create(
            username="count_test1",
            hashed_password=get_password_hash("password"),
            display_name="计数测试1",
        )
        await user_repository.create(
            username="count_test2",
            hashed_password=get_password_hash("password"),
            display_name="计数测试2",
        )
        
        new_count = await user_repository.count()
        assert new_count == initial_count + 2

    @pytest.mark.asyncio
    async def test_paginate_with_filters(self, db):
        """测试带过滤的分页查询"""
        for i in range(3):
            await user_repository.create(
                username=f"filter_page_{i}",
                hashed_password=get_password_hash("password"),
                display_name=f"过滤分页{i}",
                role=UserRole.MEMBER,
            )
        
        result = await user_repository.paginate(
            page=1,
            page_size=10,
            q_filters=Q(username__startswith="filter_page_"),
        )
        assert result.total == 3
