"""权限服务测试"""

import pytest
import pytest_asyncio
from httpx import AsyncClient

from app.models import User, Team, Board, Task, UserRole
from app.models.permission import CasbinRule, ResourceOwner
from app.core.security import get_password_hash
from app.services.permission import permission_service


class TestPermissionService:
    """权限服务单元测试"""

    @pytest_asyncio.fixture
    async def init_permission_service(self, db):
        """初始化权限服务"""
        # 重置所有状态确保可以重新初始化
        permission_service._initialized = False
        permission_service._enforcer = None
        permission_service.reset_locks()  # 重置锁，避免跨事件循环问题
        await permission_service.init()
        yield
        # 清理所有状态
        permission_service._enforcer = None
        permission_service._initialized = False
        permission_service.reset_locks()

    @pytest_asyncio.fixture
    async def test_user(self, db):
        """创建测试用户"""
        user = await User.create(
            username="permtest",
            hashed_password=get_password_hash("test123"),
            display_name="权限测试用户",
            role=UserRole.MEMBER,
            is_active=True,
        )
        return user

    @pytest_asyncio.fixture
    async def admin_user(self, db):
        """创建管理员用户"""
        user = await User.create(
            username="permadmin",
            hashed_password=get_password_hash("admin123"),
            display_name="权限管理员",
            role=UserRole.ADMIN,
            is_active=True,
        )
        return user

    @pytest_asyncio.fixture
    async def system_admin_user(self, db):
        """创建系统管理员用户"""
        user = await User.create(
            username="sysadmin",
            hashed_password=get_password_hash("sysadmin123"),
            display_name="系统管理员",
            role=UserRole.SYSTEM_ADMIN,
            is_active=True,
        )
        return user

    @pytest.mark.asyncio
    async def test_add_global_role(self, init_permission_service, test_user):
        """测试添加全局角色"""
        result = await permission_service._add_g2(str(test_user.id), "admin")
        assert result is True

        # 验证角色已添加
        roles = await permission_service.get_global_roles(test_user.id)
        assert "admin" in roles

    @pytest.mark.asyncio
    async def test_remove_global_role(self, init_permission_service, test_user):
        """测试移除全局角色"""
        # 先添加角色
        await permission_service._add_g2(str(test_user.id), "admin")

        # 移除角色
        result = await permission_service.remove_global_role(test_user.id, "admin")
        assert result is True

        # 验证角色已移除
        roles = await permission_service.get_global_roles(test_user.id)
        assert "admin" not in roles

    @pytest.mark.asyncio
    async def test_is_system_admin(self, init_permission_service, test_user):
        """测试系统管理员检查"""
        # 普通用户不是系统管理员
        is_admin = await permission_service.is_system_admin(test_user.id)
        assert is_admin is False

        # 添加系统管理员角色
        await permission_service._add_g2(str(test_user.id), "system_admin")
        is_admin = await permission_service.is_system_admin(test_user.id)
        assert is_admin is True

    @pytest.mark.asyncio
    async def test_add_team_admin(self, init_permission_service, test_user):
        """测试添加团队管理员"""
        team_id = 1
        result = await permission_service.add_team_admin(test_user.id, team_id)
        assert result is True

        # 验证角色
        is_admin = await permission_service.is_team_admin(test_user.id, team_id)
        assert is_admin is True

    @pytest.mark.asyncio
    async def test_add_resource_owner(self, init_permission_service, test_user):
        """测试添加资源所有者"""
        await permission_service.add_resource_owner(test_user.id, "team", 1)

        # 验证所有者记录
        is_owner = await permission_service.is_resource_owner(test_user.id, "team", 1)
        assert is_owner is True

        # 获取所拥有的资源
        owned = await permission_service.get_owned_resources(test_user.id, "team")
        assert 1 in owned

    @pytest.mark.asyncio
    async def test_check_permission_system_admin(
        self, init_permission_service, system_admin_user
    ):
        """测试系统管理员权限检查"""
        # 同步全局角色
        await permission_service.sync_user_global_role(
            system_admin_user.id, UserRole.SYSTEM_ADMIN
        )

        # 系统管理员应该有所有权限
        has_perm = await permission_service.check_permission(
            system_admin_user.id, "team", 999, "delete"
        )
        assert has_perm is True

    @pytest.mark.asyncio
    async def test_check_permission_resource_owner(
        self, init_permission_service, test_user
    ):
        """测试资源所有者权限检查"""
        # 添加所有者记录
        await permission_service.add_resource_owner(test_user.id, "team", 1)

        # 所有者应该有权限
        has_perm = await permission_service.check_permission(
            test_user.id, "team", 1, "delete"
        )
        assert has_perm is True

        # 非所有者没有权限
        has_perm = await permission_service.check_permission(
            test_user.id, "team", 2, "delete"
        )
        assert has_perm is False

    @pytest.mark.asyncio
    async def test_handle_team_created(self, init_permission_service, test_user):
        """测试团队创建后权限设置"""
        team_id = 100
        await permission_service.handle_team_created(test_user.id, team_id)

        # 验证所有者记录
        is_owner = await permission_service.is_resource_owner(
            test_user.id, "team", team_id
        )
        assert is_owner is True

        # 验证团队管理员角色
        is_admin = await permission_service.is_team_admin(test_user.id, team_id)
        assert is_admin is True

    @pytest.mark.asyncio
    async def test_handle_board_created(self, init_permission_service, test_user):
        """测试看板创建后权限设置"""
        board_id = 100
        await permission_service.handle_board_created(test_user.id, board_id)

        # 验证所有者记录
        is_owner = await permission_service.is_resource_owner(
            test_user.id, "board", board_id
        )
        assert is_owner is True

        # 验证看板管理员角色
        is_admin = await permission_service.is_board_admin(test_user.id, board_id)
        assert is_admin is True

    @pytest.mark.asyncio
    async def test_get_user_permissions(self, init_permission_service, test_user):
        """测试获取用户权限数据"""
        # 设置一些权限
        await permission_service.handle_team_created(test_user.id, 1)
        await permission_service.handle_board_created(test_user.id, 1)

        # 获取权限数据
        permissions = await permission_service.get_user_permissions(test_user.id)

        assert permissions["globalRole"] == "member"
        assert 1 in permissions["teamRoles"]
        assert 1 in permissions["ownedResources"]["teams"]
        assert 1 in permissions["ownedResources"]["boards"]

    @pytest.mark.asyncio
    async def test_existing_admin_synced_on_init(self, db):
        """测试初始化时同步现有管理员用户的全局角色到 Casbin"""
        # 先创建管理员用户（此时权限服务未初始化，不会创建 g2 规则）
        system_admin = await User.create(
            username="existing_sysadmin",
            hashed_password=get_password_hash("test123"),
            display_name="现有系统管理员",
            role=UserRole.SYSTEM_ADMIN,
            is_active=True,
        )
        admin = await User.create(
            username="existing_admin",
            hashed_password=get_password_hash("test123"),
            display_name="现有普通管理员",
            role=UserRole.ADMIN,
            is_active=True,
        )

        # 确保初始时没有 g2 规则
        assert not await CasbinRule.exists(ptype="g2", v0=str(system_admin.id))
        assert not await CasbinRule.exists(ptype="g2", v0=str(admin.id))

        # 重置并初始化权限服务
        permission_service._initialized = False
        permission_service._enforcer = None
        permission_service.reset_locks()
        await permission_service.init()

        try:
            # 验证 g2 规则已创建
            assert await CasbinRule.exists(
                ptype="g2", v0=str(system_admin.id), v1="system_admin"
            )
            assert await CasbinRule.exists(
                ptype="g2", v0=str(admin.id), v1="admin"
            )

            # 验证 is_system_admin 检查正常工作
            assert await permission_service.is_system_admin(system_admin.id) is True
            assert await permission_service.is_system_admin(admin.id) is False

            # 验证全局角色获取正常
            sys_roles = await permission_service.get_global_roles(system_admin.id)
            assert "system_admin" in sys_roles

            admin_roles = await permission_service.get_global_roles(admin.id)
            assert "admin" in admin_roles
        finally:
            # 清理
            permission_service._enforcer = None
            permission_service._initialized = False
            permission_service.reset_locks()


class TestPermissionAPI:
    """权限 API 测试"""

    @pytest_asyncio.fixture
    async def init_permission_service(self, db):
        """初始化权限服务"""
        # 重置所有状态确保可以重新初始化
        permission_service._initialized = False
        permission_service._enforcer = None
        permission_service.reset_locks()  # 重置锁，避免跨事件循环问题
        await permission_service.init()
        yield
        # 清理所有状态
        permission_service._enforcer = None
        permission_service._initialized = False
        permission_service.reset_locks()

    @pytest.mark.asyncio
    async def test_get_permissions_unauthorized(self, client: AsyncClient):
        """测试未授权获取权限"""
        response = await client.get("/api/auth/permissions")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_permissions_success(
        self, client: AsyncClient, auth_headers: dict, init_permission_service
    ):
        """测试成功获取权限"""
        response = await client.get("/api/auth/permissions", headers=auth_headers)
        assert response.status_code == 200

        data = response.json()
        assert data["code"] == 0
        assert "globalRole" in data["data"]
        assert "teamRoles" in data["data"]
        assert "ownedResources" in data["data"]

    @pytest.mark.asyncio
    async def test_get_permissions_admin(
        self, client: AsyncClient, admin_headers: dict, init_permission_service
    ):
        """测试管理员获取权限"""
        response = await client.get("/api/auth/permissions", headers=admin_headers)
        assert response.status_code == 200

        data = response.json()
        assert data["data"]["globalRole"] == "admin"

    @pytest.mark.asyncio
    async def test_get_permissions_system_admin(
        self, client: AsyncClient, system_admin_headers: dict, init_permission_service
    ):
        """测试系统管理员获取权限"""
        response = await client.get("/api/auth/permissions", headers=system_admin_headers)
        assert response.status_code == 200

        data = response.json()
        assert data["data"]["globalRole"] == "system_admin"

    @pytest.mark.asyncio
    async def test_permissions_response_structure(
        self, client: AsyncClient, auth_headers: dict, init_permission_service
    ):
        """测试权限响应结构完整性"""
        response = await client.get("/api/auth/permissions", headers=auth_headers)
        assert response.status_code == 200

        data = response.json()["data"]
        # 检查响应结构
        assert isinstance(data["globalRole"], str)
        assert isinstance(data["teamRoles"], dict)
        assert isinstance(data["ownedResources"], dict)
        assert "teams" in data["ownedResources"]
        assert "boards" in data["ownedResources"]
        assert "tasks" in data["ownedResources"]
        assert isinstance(data["ownedResources"]["teams"], list)
        assert isinstance(data["ownedResources"]["boards"], list)
        assert isinstance(data["ownedResources"]["tasks"], list)


class TestMemberRoleSync:
    """成员角色变更同步权限测试"""

    @pytest_asyncio.fixture
    async def init_permission_service(self, db):
        """初始化权限服务"""
        # 重置所有状态确保可以重新初始化
        permission_service._initialized = False
        permission_service._enforcer = None
        permission_service.reset_locks()  # 重置锁，避免跨事件循环问题
        await permission_service.init()
        yield
        # 清理所有状态
        permission_service._enforcer = None
        permission_service._initialized = False
        permission_service.reset_locks()

    @pytest_asyncio.fixture
    async def test_team(self, db):
        """创建测试团队"""
        from app.models.team import Team, TeamMember, TeamRole
        creator = await User.create(
            username="teamcreator",
            hashed_password=get_password_hash("test123"),
            display_name="团队创建者",
            role=UserRole.MEMBER,
            is_active=True,
        )
        team = await Team.create(
            name="测试团队",
            description="用于测试的团队",
            creator_id=creator.id,
        )
        # 创建者成为管理员
        await TeamMember.create(
            team_id=team.id,
            user_id=creator.id,
            role=TeamRole.ADMIN,
        )
        return team, creator

    @pytest_asyncio.fixture
    async def member_user(self, db):
        """创建测试成员"""
        user = await User.create(
            username="memberuser",
            hashed_password=get_password_hash("test123"),
            display_name="测试成员",
            role=UserRole.MEMBER,
            is_active=True,
        )
        return user

    @pytest.mark.asyncio
    async def test_role_upgrade_sync_permission(
        self, init_permission_service, test_team, member_user
    ):
        """测试成员提升为管理员时同步权限"""
        from app.models.team import TeamMember, TeamRole
        from app.services.team import team_member_service

        team, creator = test_team

        # 先添加成员
        await TeamMember.create(
            team_id=team.id,
            user_id=member_user.id,
            role=TeamRole.MEMBER,
        )

        # 提升为管理员前，不是团队管理员
        is_admin_before = await permission_service.is_team_admin(member_user.id, team.id)
        assert is_admin_before is False

        # 提升为管理员
        await team_member_service.update_member_role(team, member_user.id, TeamRole.ADMIN)

        # 提升后，应该是团队管理员
        is_admin_after = await permission_service.is_team_admin(member_user.id, team.id)
        assert is_admin_after is True

    @pytest.mark.asyncio
    async def test_role_downgrade_sync_permission(
        self, init_permission_service, test_team, member_user
    ):
        """测试管理员降级为成员时同步权限"""
        from app.models.team import TeamMember, TeamRole
        from app.services.team import team_member_service

        team, creator = test_team

        # 先添加成员为管理员
        await TeamMember.create(
            team_id=team.id,
            user_id=member_user.id,
            role=TeamRole.ADMIN,
        )
        # 手动添加权限
        await permission_service.add_team_admin(member_user.id, team.id)

        # 降级前是团队管理员
        is_admin_before = await permission_service.is_team_admin(member_user.id, team.id)
        assert is_admin_before is True

        # 降级为普通成员
        await team_member_service.update_member_role(team, member_user.id, TeamRole.MEMBER)

        # 降级后不再是团队管理员
        is_admin_after = await permission_service.is_team_admin(member_user.id, team.id)
        assert is_admin_after is False


class TestCasbinRule:
    """CasbinRule 模型测试"""

    @pytest.mark.asyncio
    async def test_create_casbin_rule(self, db):
        """测试创建 Casbin 规则"""
        rule = await CasbinRule.create(
            ptype="p",
            v0="user1",
            v1="team_1",
            v2="team",
            v3="read",
        )
        assert rule.id is not None
        assert rule.ptype == "p"

    @pytest.mark.asyncio
    async def test_query_casbin_rule(self, db):
        """测试查询 Casbin 规则"""
        await CasbinRule.create(ptype="g", v0="1", v1="team_admin", v2="team_1")
        await CasbinRule.create(ptype="g", v0="2", v1="member", v2="team_1")

        rules = await CasbinRule.filter(ptype="g", v2="team_1").all()
        assert len(rules) == 2


class TestUserRoleCasbinSync:
    """用户角色同步到 Casbin 测试"""

    @pytest_asyncio.fixture
    async def init_permission_service(self, db):
        """初始化权限服务"""
        # 重置所有状态确保可以重新初始化
        permission_service._initialized = False
        permission_service._enforcer = None
        permission_service.reset_locks()
        await permission_service.init()
        yield
        # 清理所有状态
        permission_service._enforcer = None
        permission_service._initialized = False
        permission_service.reset_locks()

    @pytest.mark.asyncio
    async def test_create_admin_user_syncs_role(self, init_permission_service, db):
        """测试创建管理员用户时同步角色到 Casbin"""
        from app.services.user import user_service
        from app.models.user import User

        # 创建系统管理员用户作为操作者
        operator = await User.create(
            username="operator_sysadmin",
            hashed_password="hashed",
            display_name="操作者",
            role=UserRole.SYSTEM_ADMIN,
            is_active=True,
        )

        # 通过 user_service 创建管理员用户
        admin = await user_service.create_user(
            username="new_admin",
            password="admin123",
            display_name="新管理员",
            role=UserRole.ADMIN,
            operator=operator,
        )

        # 验证 Casbin 中存在 g2 策略
        roles = await permission_service.get_global_roles(admin.id)
        assert "admin" in roles

    @pytest.mark.asyncio
    async def test_update_user_role_syncs_to_casbin(self, init_permission_service, db):
        """测试更新用户角色时同步到 Casbin"""
        from app.services.user import user_service
        from app.models.user import User

        # 创建系统管理员用户作为操作者
        operator = await User.create(
            username="operator_sysadmin2",
            hashed_password="hashed",
            display_name="操作者",
            role=UserRole.SYSTEM_ADMIN,
            is_active=True,
        )

        # 创建普通成员
        member = await User.create(
            username="normal_member",
            hashed_password="hashed",
            display_name="普通成员",
            role=UserRole.MEMBER,
            is_active=True,
        )

        # 提升为管理员
        await user_service.update_user(
            user_id=member.id,
            role=UserRole.ADMIN,
            operator=operator,
        )

        # 验证 Casbin 中存在 g2 策略
        roles = await permission_service.get_global_roles(member.id)
        assert "admin" in roles

    @pytest.mark.asyncio
    async def test_downgrade_admin_to_member_removes_role(
        self, init_permission_service, db
    ):
        """测试降级管理员为成员时移除 Casbin 角色"""
        from app.services.user import user_service
        from app.models.user import User

        # 创建系统管理员用户作为操作者
        operator = await User.create(
            username="operator_sysadmin3",
            hashed_password="hashed",
            display_name="操作者",
            role=UserRole.SYSTEM_ADMIN,
            is_active=True,
        )

        # 创建管理员用户
        admin = await User.create(
            username="admin_to_demote",
            hashed_password="hashed",
            display_name="待降级管理员",
            role=UserRole.ADMIN,
            is_active=True,
        )
        # 手动同步到 Casbin（模拟旧数据）
        await permission_service.sync_user_global_role(admin.id, UserRole.ADMIN)

        # 验证初始状态
        roles = await permission_service.get_global_roles(admin.id)
        assert "admin" in roles

        # 降级为普通成员
        await user_service.update_user(
            user_id=admin.id,
            role=UserRole.MEMBER,
            operator=operator,
        )

        # 验证 Casbin 角色已移除
        roles = await permission_service.get_global_roles(admin.id)
        assert "admin" not in roles


class TestTeamMemberAdditionSyncPermission:
    """添加团队成员时同步权限测试"""

    @pytest_asyncio.fixture
    async def init_permission_service(self, db):
        """初始化权限服务"""
        permission_service._initialized = False
        permission_service._enforcer = None
        permission_service.reset_locks()
        await permission_service.init()
        yield
        permission_service._enforcer = None
        permission_service._initialized = False
        permission_service.reset_locks()

    @pytest_asyncio.fixture
    async def test_team(self, db, init_permission_service):
        """创建测试团队"""
        from app.models.team import Team, TeamMember, TeamRole

        creator = await User.create(
            username="team_add_creator",
            hashed_password="hashed",
            display_name="创建者",
            role=UserRole.MEMBER,
            is_active=True,
        )
        team = await Team.create(
            name="成员添加测试团队",
            description="测试",
            creator_id=creator.id,
        )
        await TeamMember.create(team_id=team.id, user_id=creator.id, role=TeamRole.ADMIN)
        await permission_service.handle_team_created(creator.id, team.id)
        return team, creator

    @pytest.mark.asyncio
    async def test_add_member_syncs_to_casbin(self, init_permission_service, test_team):
        """测试添加成员时同步权限到 Casbin"""
        from app.services.team import team_member_service
        from app.models.permission import CasbinRule

        team, creator = test_team

        # 创建新成员
        new_member = await User.create(
            username="new_member_sync",
            hashed_password="hashed",
            display_name="新成员",
            role=UserRole.MEMBER,
            is_active=True,
        )

        # 添加成员
        await team_member_service.add_member(team, new_member.id)

        # 验证 Casbin 中存在 member 角色
        rule = await CasbinRule.get_or_none(
            ptype="g",
            v0=str(new_member.id),
            v1="member",
            v2=f"team_{team.id}"
        )
        assert rule is not None

    @pytest.mark.asyncio
    async def test_add_members_batch_syncs_to_casbin(
        self, init_permission_service, test_team
    ):
        """测试批量添加成员时同步权限到 Casbin"""
        from app.services.team import team_member_service
        from app.models.permission import CasbinRule

        team, creator = test_team

        # 创建多个新成员
        member1 = await User.create(
            username="batch_member1",
            hashed_password="hashed",
            display_name="批量成员1",
            role=UserRole.MEMBER,
            is_active=True,
        )
        member2 = await User.create(
            username="batch_member2",
            hashed_password="hashed",
            display_name="批量成员2",
            role=UserRole.MEMBER,
            is_active=True,
        )

        # 批量添加成员
        success_ids, _ = await team_member_service.add_members_batch(
            team, [member1.id, member2.id]
        )

        # 验证两个成员都在 Casbin 中
        for member_id in success_ids:
            rule = await CasbinRule.get_or_none(
                ptype="g",
                v0=str(member_id),
                v1="member",
                v2=f"team_{team.id}"
            )
            assert rule is not None


class TestTeamMemberRemovalRevokePermission:
    """移除团队成员时撤销权限测试"""

    @pytest_asyncio.fixture
    async def init_permission_service(self, db):
        """初始化权限服务"""
        permission_service._initialized = False
        permission_service._enforcer = None
        permission_service.reset_locks()
        await permission_service.init()
        yield
        permission_service._enforcer = None
        permission_service._initialized = False
        permission_service.reset_locks()

    @pytest_asyncio.fixture
    async def test_team_with_admin(self, db):
        """创建测试团队和管理员"""
        from app.models.team import Team, TeamMember, TeamRole

        creator = await User.create(
            username="team_creator_revoke",
            hashed_password="hashed",
            display_name="团队创建者",
            role=UserRole.MEMBER,
            is_active=True,
        )
        team = await Team.create(
            name="测试团队撤销权限",
            description="测试",
            creator_id=creator.id,
        )
        await TeamMember.create(
            team_id=team.id,
            user_id=creator.id,
            role=TeamRole.ADMIN,
        )

        admin = await User.create(
            username="team_admin_to_remove",
            hashed_password="hashed",
            display_name="待移除管理员",
            role=UserRole.MEMBER,
            is_active=True,
        )
        await TeamMember.create(
            team_id=team.id,
            user_id=admin.id,
            role=TeamRole.ADMIN,
        )

        return team, creator, admin

    @pytest.mark.asyncio
    async def test_remove_team_admin_revokes_casbin_permission(
        self, init_permission_service, test_team_with_admin
    ):
        """测试移除团队管理员时撤销 Casbin 权限"""
        from app.services.team import team_member_service

        team, creator, admin = test_team_with_admin

        # 添加 Casbin 权限
        await permission_service.add_team_admin(admin.id, team.id)

        # 验证初始状态
        is_admin_before = await permission_service.is_team_admin(admin.id, team.id)
        assert is_admin_before is True

        # 移除成员
        await team_member_service.remove_member(team, admin.id)

        # 验证权限已撤销
        is_admin_after = await permission_service.is_team_admin(admin.id, team.id)
        assert is_admin_after is False

    @pytest.mark.asyncio
    async def test_leave_team_revokes_casbin_permission(
        self, init_permission_service, test_team_with_admin
    ):
        """测试离开团队时撤销 Casbin 权限"""
        from app.services.team import team_member_service
        from app.models.team import TeamMember, TeamRole

        team, creator, admin = test_team_with_admin

        # 创建一个普通成员用于测试离开
        member = await User.create(
            username="member_to_leave",
            hashed_password="hashed",
            display_name="待离开成员",
            role=UserRole.MEMBER,
            is_active=True,
        )
        await TeamMember.create(
            team_id=team.id,
            user_id=member.id,
            role=TeamRole.ADMIN,
        )
        await permission_service.add_team_admin(member.id, team.id)

        # 验证初始状态
        is_admin_before = await permission_service.is_team_admin(member.id, team.id)
        assert is_admin_before is True

        # 离开团队
        await team_member_service.leave_team(team, member)

        # 验证权限已撤销
        is_admin_after = await permission_service.is_team_admin(member.id, team.id)
        assert is_admin_after is False


class TestResourceDeletionCleanup:
    """资源删除时清理权限测试"""

    @pytest_asyncio.fixture
    async def init_permission_service(self, db):
        """初始化权限服务"""
        permission_service._initialized = False
        permission_service._enforcer = None
        permission_service.reset_locks()
        await permission_service.init()
        yield
        permission_service._enforcer = None
        permission_service._initialized = False
        permission_service.reset_locks()

    @pytest.mark.asyncio
    async def test_delete_team_cleans_permissions(self, init_permission_service, db):
        """测试删除团队时清理所有相关权限"""
        from app.services.team import team_service
        from app.models.team import Team, TeamMember, TeamRole
        from app.models.permission import CasbinRule, ResourceOwner

        # 创建团队
        creator = await User.create(
            username="team_delete_creator",
            hashed_password="hashed",
            display_name="创建者",
            role=UserRole.MEMBER,
            is_active=True,
        )
        team = await Team.create(
            name="待删除团队",
            description="测试",
            creator_id=creator.id,
        )
        await TeamMember.create(team_id=team.id, user_id=creator.id, role=TeamRole.ADMIN)

        # 设置权限
        await permission_service.handle_team_created(creator.id, team.id)

        # 验证权限存在
        assert await CasbinRule.exists(ptype="g", v2=f"team_{team.id}")
        assert await ResourceOwner.exists(resource_type="team", resource_id=team.id)

        # 删除团队
        await team_service.delete_team(team.id)

        # 验证权限已清理
        assert not await CasbinRule.exists(ptype="g", v2=f"team_{team.id}")
        assert not await ResourceOwner.exists(resource_type="team", resource_id=team.id)

    @pytest.mark.asyncio
    async def test_delete_board_cleans_permissions(self, init_permission_service, db):
        """测试删除看板时清理所有相关权限"""
        from app.services.board import board_service
        from app.models.team import Team, TeamMember, TeamRole
        from app.models.board import Board
        from app.models.permission import CasbinRule, ResourceOwner

        # 创建团队和看板
        creator = await User.create(
            username="board_delete_creator",
            hashed_password="hashed",
            display_name="创建者",
            role=UserRole.MEMBER,
            is_active=True,
        )
        team = await Team.create(
            name="测试团队看板",
            description="测试",
            creator_id=creator.id,
        )
        await TeamMember.create(team_id=team.id, user_id=creator.id, role=TeamRole.ADMIN)
        board = await Board.create(
            name="待删除看板",
            team_id=team.id,
            creator_id=creator.id,
        )

        # 设置权限
        await permission_service.handle_board_created(creator.id, board.id)

        # 验证权限存在
        assert await CasbinRule.exists(ptype="g", v2=f"board_{board.id}")
        assert await ResourceOwner.exists(resource_type="board", resource_id=board.id)

        # 删除看板
        await board_service.delete_board(board.id, creator)

        # 验证权限已清理
        assert not await CasbinRule.exists(ptype="g", v2=f"board_{board.id}")
        assert not await ResourceOwner.exists(resource_type="board", resource_id=board.id)


class TestResourceOwner:
    """ResourceOwner 模型测试"""

    @pytest.mark.asyncio
    async def test_create_resource_owner(self, db):
        """测试创建资源所有者"""
        owner = await ResourceOwner.create(
            user_id=1,
            resource_type="team",
            resource_id=1,
        )
        assert owner.id is not None

    @pytest.mark.asyncio
    async def test_unique_constraint(self, db):
        """测试唯一约束"""
        await ResourceOwner.create(user_id=1, resource_type="team", resource_id=1)

        # 使用 get_or_create 不会报错
        owner, created = await ResourceOwner.get_or_create(
            user_id=1,
            resource_type="team",
            resource_id=1,
        )
        assert created is False

    @pytest.mark.asyncio
    async def test_query_owned_resources(self, db):
        """测试查询拥有的资源"""
        await ResourceOwner.create(user_id=1, resource_type="team", resource_id=1)
        await ResourceOwner.create(user_id=1, resource_type="team", resource_id=2)
        await ResourceOwner.create(user_id=1, resource_type="board", resource_id=1)

        teams = await ResourceOwner.filter(user_id=1, resource_type="team").all()
        assert len(teams) == 2

        boards = await ResourceOwner.filter(user_id=1, resource_type="board").all()
        assert len(boards) == 1
