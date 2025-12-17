"""Service层单元测试"""

import pytest

from app.models.board import Board, BoardList
from app.models.task import Task, TaskItem, TaskLogType, TaskPriority
from app.models.team import Team, TeamMember, TeamRole
from app.models.user import User, UserRole
from app.core.security import get_password_hash
from app.services.base import ConflictError, ForbiddenError, NotFoundError, ServiceException
from app.services.user import user_service
from app.services.team import team_service, team_member_service
from app.services.board import board_service, board_list_service
from app.services.task import task_service, task_item_service
from app.repositories.team import team_member_repository


class TestUserService:
    """用户服务测试"""

    @pytest.mark.asyncio
    async def test_create_user_success(self, db):
        """测试成功创建用户"""
        user = await user_service.create_user(
            username="svc_new_user",
            password="password123",
            display_name="服务测试用户",
            role=UserRole.MEMBER,
        )
        assert user.id is not None
        assert user.username == "svc_new_user"

    @pytest.mark.asyncio
    async def test_create_user_duplicate(self, db):
        """测试创建重复用户名"""
        await user_service.create_user(
            username="svc_dup_user",
            password="password123",
            display_name="重复用户",
        )
        
        with pytest.raises(ConflictError) as exc_info:
            await user_service.create_user(
                username="svc_dup_user",
                password="password456",
                display_name="重复用户2",
            )
        assert "用户名已存在" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_user_success(self, db):
        """测试获取用户"""
        user = await user_service.create_user(
            username="svc_get_user",
            password="password123",
            display_name="获取测试",
        )
        
        found = await user_service.get_user(user.id)
        assert found.id == user.id

    @pytest.mark.asyncio
    async def test_get_user_not_found(self, db):
        """测试获取不存在的用户"""
        with pytest.raises(NotFoundError):
            await user_service.get_user(99999)

    @pytest.mark.asyncio
    async def test_update_user(self, db):
        """测试更新用户"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建系统管理员作为操作者
        sys_admin = await User.create(
            username="svc_sys_admin",
            hashed_password=get_password_hash("password123"),
            display_name="系统管理员",
            role=UserRole.SYSTEM_ADMIN,
            is_active=True,
        )

        user = await user_service.create_user(
            username="svc_update_user",
            password="password123",
            display_name="更新前",
        )

        # 设置角色为 admin 需要系统管理员作为 operator
        updated = await user_service.update_user(
            user_id=user.id,
            display_name="更新后",
            role=UserRole.ADMIN,
            operator=sys_admin,
        )
        assert updated.display_name == "更新后"
        assert updated.role == UserRole.ADMIN

    @pytest.mark.asyncio
    async def test_update_user_status(self, db):
        """测试更新用户状态"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 直接创建管理员用户（绕过 service 的权限检查）
        admin = await User.create(
            username="svc_admin",
            hashed_password=get_password_hash("password123"),
            display_name="管理员",
            role=UserRole.ADMIN,
            is_active=True,
        )
        user = await user_service.create_user(
            username="svc_target",
            password="password123",
            display_name="目标用户",
        )

        updated = await user_service.update_user_status(
            user_id=user.id,
            is_active=False,
            operator=admin,
        )
        assert updated.is_active is False

    @pytest.mark.asyncio
    async def test_update_user_status_self_forbidden(self, db):
        """测试禁止禁用自己"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 直接创建管理员用户（绕过 service 的权限检查）
        admin = await User.create(
            username="svc_self_admin",
            hashed_password=get_password_hash("password123"),
            display_name="自禁测试",
            role=UserRole.ADMIN,
            is_active=True,
        )

        with pytest.raises(ConflictError) as exc_info:
            await user_service.update_user_status(
                user_id=admin.id,
                is_active=False,
                operator=admin,
            )
        assert "无法禁用自己" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_search_users(self, db):
        """测试搜索用户"""
        user = await user_service.create_user(
            username="svc_search1",
            password="password123",
            display_name="搜索服务测试",
        )
        
        results = await user_service.search_users(
            keyword="svc_search",
            current_user_id=999,
            limit=10,
        )
        assert len(results) >= 1

    @pytest.mark.asyncio
    async def test_get_users_paginated(self, db):
        """测试分页获取用户"""
        for i in range(3):
            await user_service.create_user(
                username=f"svc_page_user_{i}",
                password="password123",
                display_name=f"分页测试{i}",
            )
        
        result = await user_service.get_users_paginated(page=1, page_size=2)
        assert result.total >= 3
        assert len(result.items) == 2


class TestTeamService:
    """团队服务测试"""

    @pytest.mark.asyncio
    async def test_create_team_success(self, db):
        """测试成功创建团队"""
        creator = await User.create(
            username="team_svc_creator",
            hashed_password=get_password_hash("password"),
            display_name="团队服务创建者",
        )
        
        team = await team_service.create_team(
            name="服务测试团队",
            description="描述",
            creator=creator,
        )
        assert team.id is not None
        assert team.name == "服务测试团队"

    @pytest.mark.asyncio
    async def test_create_team_duplicate_name(self, db):
        """测试创建重名团队"""
        creator = await User.create(
            username="team_dup_creator",
            hashed_password=get_password_hash("password"),
            display_name="重名团队创建者",
        )
        
        await team_service.create_team(name="唯一团队", description=None, creator=creator)
        
        with pytest.raises(ConflictError) as exc_info:
            await team_service.create_team(name="唯一团队", description=None, creator=creator)
        assert "团队名称已存在" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_get_user_teams(self, db):
        """测试获取用户团队列表"""
        creator = await User.create(
            username="multi_team_creator",
            hashed_password=get_password_hash("password"),
            display_name="多团队创建者",
        )
        
        await team_service.create_team(name="团队X", description=None, creator=creator)
        await team_service.create_team(name="团队Y", description=None, creator=creator)
        
        teams = await team_service.get_user_teams(creator.id)
        assert len(teams) == 2

    @pytest.mark.asyncio
    async def test_check_member_permission(self, db):
        """测试检查成员权限"""
        creator = await User.create(
            username="perm_test_creator",
            hashed_password=get_password_hash("password"),
            display_name="权限测试创建者",
        )
        team = await team_service.create_team(
            name="权限测试团队", description=None, creator=creator
        )
        
        membership = await team_service.check_member_permission(team.id, creator.id)
        assert membership is not None

    @pytest.mark.asyncio
    async def test_check_member_permission_forbidden(self, db):
        """测试非成员权限检查"""
        creator = await User.create(
            username="perm_forbidden_creator",
            hashed_password=get_password_hash("password"),
            display_name="权限禁止创建者",
        )
        outsider = await User.create(
            username="perm_outsider",
            hashed_password=get_password_hash("password"),
            display_name="局外人",
        )
        team = await team_service.create_team(
            name="私有团队", description=None, creator=creator
        )
        
        with pytest.raises(ForbiddenError):
            await team_service.check_member_permission(team.id, outsider.id)


class TestTeamMemberService:
    """团队成员服务测试"""

    @pytest.mark.asyncio
    async def test_add_member_success(self, db):
        """测试成功添加成员"""
        creator = await User.create(
            username="add_member_creator",
            hashed_password=get_password_hash("password"),
            display_name="添加成员创建者",
        )
        new_member = await User.create(
            username="new_team_member",
            hashed_password=get_password_hash("password"),
            display_name="新成员",
        )
        team = await team_service.create_team(
            name="添加成员团队", description=None, creator=creator
        )
        
        member = await team_member_service.add_member(team, new_member.id)
        assert member.user_id == new_member.id
        assert member.role == TeamRole.MEMBER

    @pytest.mark.asyncio
    async def test_add_member_already_exists(self, db):
        """测试添加已存在的成员"""
        creator = await User.create(
            username="dup_member_creator",
            hashed_password=get_password_hash("password"),
            display_name="重复成员创建者",
        )
        team = await team_service.create_team(
            name="重复成员团队", description=None, creator=creator
        )
        
        with pytest.raises(ConflictError) as exc_info:
            await team_member_service.add_member(team, creator.id)
        assert "用户已是团队成员" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_member_user_not_found(self, db):
        """测试添加不存在的用户"""
        creator = await User.create(
            username="notfound_member_creator",
            hashed_password=get_password_hash("password"),
            display_name="不存在成员创建者",
        )
        team = await team_service.create_team(
            name="不存在成员团队", description=None, creator=creator
        )
        
        with pytest.raises(NotFoundError):
            await team_member_service.add_member(team, 99999)

    @pytest.mark.asyncio
    async def test_update_member_role(self, db):
        """测试更新成员角色"""
        creator = await User.create(
            username="role_update_creator",
            hashed_password=get_password_hash("password"),
            display_name="角色更新创建者",
        )
        member = await User.create(
            username="role_update_member",
            hashed_password=get_password_hash("password"),
            display_name="角色更新成员",
        )
        team = await team_service.create_team(
            name="角色更新团队", description=None, creator=creator
        )
        await team_member_service.add_member(team, member.id)
        
        updated = await team_member_service.update_member_role(
            team, member.id, TeamRole.ADMIN
        )
        assert updated.role == TeamRole.ADMIN

    @pytest.mark.asyncio
    async def test_update_creator_role_forbidden(self, db):
        """测试禁止修改创建者角色"""
        creator = await User.create(
            username="creator_role_test",
            hashed_password=get_password_hash("password"),
            display_name="创建者角色测试",
        )
        team = await team_service.create_team(
            name="创建者角色团队", description=None, creator=creator
        )
        
        with pytest.raises(ConflictError) as exc_info:
            await team_member_service.update_member_role(
                team, creator.id, TeamRole.MEMBER
            )
        assert "无法修改团队创建者" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_remove_member(self, db):
        """测试移除成员"""
        creator = await User.create(
            username="remove_member_creator",
            hashed_password=get_password_hash("password"),
            display_name="移除成员创建者",
        )
        member = await User.create(
            username="to_remove_member",
            hashed_password=get_password_hash("password"),
            display_name="待移除成员",
        )
        team = await team_service.create_team(
            name="移除成员团队", description=None, creator=creator
        )
        await team_member_service.add_member(team, member.id)
        
        await team_member_service.remove_member(team, member.id)
        
        # 验证已移除
        membership = await team_member_repository.get_membership(team.id, member.id)
        assert membership is None

    @pytest.mark.asyncio
    async def test_remove_creator_forbidden(self, db):
        """测试禁止移除创建者"""
        creator = await User.create(
            username="remove_creator_test",
            hashed_password=get_password_hash("password"),
            display_name="移除创建者测试",
        )
        team = await team_service.create_team(
            name="移除创建者团队", description=None, creator=creator
        )
        
        with pytest.raises(ConflictError) as exc_info:
            await team_member_service.remove_member(team, creator.id)
        assert "无法移除团队创建者" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_leave_team(self, db):
        """测试离开团队"""
        creator = await User.create(
            username="leave_team_creator",
            hashed_password=get_password_hash("password"),
            display_name="离开团队创建者",
        )
        member = await User.create(
            username="leaving_member",
            hashed_password=get_password_hash("password"),
            display_name="离开成员",
        )
        team = await team_service.create_team(
            name="离开团队测试", description=None, creator=creator
        )
        await team_member_service.add_member(team, member.id)
        
        await team_member_service.leave_team(team, member)

        # 验证已离开
        membership = await team_member_repository.get_membership(team.id, member.id)
        assert membership is None

    @pytest.mark.asyncio
    async def test_leave_team_creator_forbidden(self, db):
        """测试创建者禁止离开"""
        creator = await User.create(
            username="creator_leave_test",
            hashed_password=get_password_hash("password"),
            display_name="创建者离开测试",
        )
        team = await team_service.create_team(
            name="创建者离开团队", description=None, creator=creator
        )
        
        with pytest.raises(ConflictError) as exc_info:
            await team_member_service.leave_team(team, creator)
        assert "创建者无法离开" in str(exc_info.value)

    @pytest.mark.asyncio
    async def test_add_members_batch(self, db):
        """测试批量添加成员"""
        creator = await User.create(
            username="batch_creator",
            hashed_password=get_password_hash("password"),
            display_name="批量创建者",
        )
        members = []
        for i in range(3):
            m = await User.create(
                username=f"batch_member_{i}",
                hashed_password=get_password_hash("password"),
                display_name=f"批量成员{i}",
            )
            members.append(m)
        
        team = await team_service.create_team(
            name="批量添加团队", description=None, creator=creator
        )
        
        success_ids, failed = await team_member_service.add_members_batch(
            team, [m.id for m in members]
        )
        assert len(success_ids) == 3
        assert len(failed) == 0


class TestBoardService:
    """看板服务测试"""

    @pytest.mark.asyncio
    async def test_create_board_success(self, db):
        """测试成功创建看板"""
        creator = await User.create(
            username="board_svc_creator",
            hashed_password=get_password_hash("password"),
            display_name="看板服务创建者",
        )
        team = await team_service.create_team(
            name="看板服务团队", description=None, creator=creator
        )
        
        board = await board_service.create_board(
            name="服务测试看板",
            description="描述",
            team_id=team.id,
            creator=creator,
        )
        assert board.id is not None
        assert board.name == "服务测试看板"

    @pytest.mark.asyncio
    async def test_create_board_not_member(self, db):
        """测试非成员创建看板"""
        creator = await User.create(
            username="board_team_creator",
            hashed_password=get_password_hash("password"),
            display_name="看板团队创建者",
        )
        outsider = await User.create(
            username="board_outsider",
            hashed_password=get_password_hash("password"),
            display_name="看板局外人",
        )
        team = await team_service.create_team(
            name="私有看板团队", description=None, creator=creator
        )
        
        with pytest.raises(ForbiddenError):
            await board_service.create_board(
                name="非法看板",
                description=None,
                team_id=team.id,
                creator=outsider,
            )

    @pytest.mark.asyncio
    async def test_get_user_boards(self, db):
        """测试获取用户看板"""
        creator = await User.create(
            username="user_boards_creator",
            hashed_password=get_password_hash("password"),
            display_name="用户看板创建者",
        )
        team = await team_service.create_team(
            name="用户看板团队", description=None, creator=creator
        )
        
        await board_service.create_board(
            name="看板A", description=None, team_id=team.id, creator=creator
        )
        await board_service.create_board(
            name="看板B", description=None, team_id=team.id, creator=creator
        )
        
        boards = await board_service.get_user_boards(creator.id)
        assert len(boards) == 2


class TestBoardListService:
    """看板列表服务测试"""

    @pytest.mark.asyncio
    async def test_create_board_list(self, db):
        """测试创建列表"""
        creator = await User.create(
            username="list_svc_creator",
            hashed_password=get_password_hash("password"),
            display_name="列表服务创建者",
        )
        team = await team_service.create_team(
            name="列表服务团队", description=None, creator=creator
        )
        board = await board_service.create_board(
            name="列表服务看板", description=None, team_id=team.id, creator=creator
        )
        
        board_list = await board_list_service.create_board_list(
            board_id=board.id, name="待办"
        )
        assert board_list.id is not None
        assert board_list.name == "待办"

    @pytest.mark.asyncio
    async def test_get_board_lists(self, db):
        """测试获取看板列表"""
        creator = await User.create(
            username="lists_svc_creator",
            hashed_password=get_password_hash("password"),
            display_name="列表列表创建者",
        )
        team = await team_service.create_team(
            name="列表列表团队", description=None, creator=creator
        )
        board = await board_service.create_board(
            name="列表列表看板", description=None, team_id=team.id, creator=creator
        )
        
        await board_list_service.create_board_list(board_id=board.id, name="待办")
        await board_list_service.create_board_list(board_id=board.id, name="进行中")
        
        lists = await board_list_service.get_board_lists(board.id)
        assert len(lists) == 2

    @pytest.mark.asyncio
    async def test_reorder_lists(self, db):
        """测试重排序列表"""
        creator = await User.create(
            username="reorder_svc_creator",
            hashed_password=get_password_hash("password"),
            display_name="重排序创建者",
        )
        team = await team_service.create_team(
            name="重排序团队", description=None, creator=creator
        )
        board = await board_service.create_board(
            name="重排序看板", description=None, team_id=team.id, creator=creator
        )
        
        list1 = await board_list_service.create_board_list(board_id=board.id, name="列表1")
        list2 = await board_list_service.create_board_list(board_id=board.id, name="列表2")
        
        # 交换位置
        reordered = await board_list_service.reorder_lists(
            board.id,
            [{"id": list1.id, "position": 2}, {"id": list2.id, "position": 1}]
        )
        
        assert len(reordered) == 2

    @pytest.mark.asyncio
    async def test_reorder_lists_invalid_id(self, db):
        """测试重排序无效ID"""
        creator = await User.create(
            username="invalid_reorder_creator",
            hashed_password=get_password_hash("password"),
            display_name="无效重排序创建者",
        )
        team = await team_service.create_team(
            name="无效重排序团队", description=None, creator=creator
        )
        board = await board_service.create_board(
            name="无效重排序看板", description=None, team_id=team.id, creator=creator
        )
        
        with pytest.raises(ServiceException) as exc_info:
            await board_list_service.reorder_lists(
                board.id,
                [{"id": 99999, "position": 1}]
            )
        assert "不属于此看板" in str(exc_info.value)


class TestServiceExceptions:
    """服务异常测试"""

    def test_not_found_error(self):
        """测试NotFoundError"""
        error = NotFoundError("用户")
        assert error.status_code == 404
        assert "用户不存在" in error.message

    def test_conflict_error(self):
        """测试ConflictError"""
        error = ConflictError("资源冲突")
        assert error.status_code == 409
        assert "资源冲突" in error.message

    def test_forbidden_error(self):
        """测试ForbiddenError"""
        error = ForbiddenError("权限不足")
        assert error.status_code == 403
        assert "权限不足" in error.message

    def test_service_exception_default(self):
        """测试ServiceException默认状态码"""
        error = ServiceException("通用错误")
        assert error.status_code == 400
        assert "通用错误" in error.message
