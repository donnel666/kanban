"""集成测试

测试完整的业务流程，包括：
- 用户工作流：注册→登录→更新→禁用
- 团队协作流程：创建团队→添加成员→创建看板→创建任务
- 任务生命周期：创建→分配→添加子任务→完成
"""

import pytest
from httpx import AsyncClient


class TestUserWorkflow:
    """用户完整工作流测试"""

    @pytest.mark.asyncio
    async def test_user_lifecycle(self, client: AsyncClient, system_admin_headers: dict):
        """测试用户完整生命周期：创建→获取→更新→禁用→启用"""
        # 1. 创建用户（需要系统管理员权限来设置 admin 角色）
        create_response = await client.post(
            "/api/users",
            json={
                "username": "lifecycle_user",
                "password": "password123",
                "display_name": "生命周期用户",
                "role": "member",
            },
            headers=system_admin_headers,
        )
        assert create_response.status_code == 200
        user_id = create_response.json()["data"]["id"]

        # 2. 获取用户详情
        get_response = await client.get(f"/api/users/{user_id}", headers=system_admin_headers)
        assert get_response.status_code == 200
        assert get_response.json()["data"]["username"] == "lifecycle_user"

        # 3. 更新用户信息（设置 admin 角色需要系统管理员权限）
        update_response = await client.put(
            f"/api/users/{user_id}",
            json={"display_name": "更新后的名称", "role": "admin"},
            headers=system_admin_headers,
        )
        assert update_response.status_code == 200
        assert update_response.json()["data"]["display_name"] == "更新后的名称"
        assert update_response.json()["data"]["role"] == "admin"

        # 4. 禁用用户
        disable_response = await client.put(
            f"/api/users/{user_id}/status",
            json={"is_active": False},
            headers=system_admin_headers,
        )
        assert disable_response.status_code == 200
        assert disable_response.json()["data"]["is_active"] is False

        # 5. 验证被禁用用户无法登录
        login_response = await client.post(
            "/api/auth/login",
            json={"username": "lifecycle_user", "password": "password123"},
        )
        assert login_response.status_code in [401, 403]  # 禁用用户登录失败

        # 6. 启用用户
        enable_response = await client.put(
            f"/api/users/{user_id}/status",
            json={"is_active": True},
            headers=system_admin_headers,
        )
        assert enable_response.status_code == 200
        assert enable_response.json()["data"]["is_active"] is True

        # 7. 验证用户可以登录
        login_response = await client.post(
            "/api/auth/login",
            json={"username": "lifecycle_user", "password": "password123"},
        )
        assert login_response.status_code == 200

    @pytest.mark.asyncio
    async def test_password_reset_and_login(self, client: AsyncClient, admin_headers: dict):
        """测试密码重置后登录"""
        # 创建用户
        create_response = await client.post(
            "/api/users",
            json={
                "username": "pwd_reset_user",
                "password": "oldpassword",
                "display_name": "密码重置用户",
            },
            headers=admin_headers,
        )
        user_id = create_response.json()["data"]["id"]

        # 重置密码
        reset_response = await client.put(
            f"/api/users/{user_id}/password",
            json={"password": "newpassword123"},
            headers=admin_headers,
        )
        assert reset_response.status_code == 200

        # 使用旧密码登录失败
        old_login = await client.post(
            "/api/auth/login",
            json={"username": "pwd_reset_user", "password": "oldpassword"},
        )
        assert old_login.status_code == 401

        # 使用新密码登录成功
        new_login = await client.post(
            "/api/auth/login",
            json={"username": "pwd_reset_user", "password": "newpassword123"},
        )
        assert new_login.status_code == 200


class TestTeamCollaboration:
    """团队协作流程测试"""

    @pytest.mark.asyncio
    async def test_team_collaboration_flow(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试团队协作完整流程"""
        from app.models.user import User

        # 1. 创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "协作测试团队", "description": "用于测试协作流程"},
            headers=auth_headers,
        )
        assert team_response.status_code == 200
        team_id = team_response.json()["data"]["id"]

        # 2. 获取admin用户ID并添加到团队
        admin_user = await User.get(username="adminuser")
        add_member_response = await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": admin_user.id},
            headers=auth_headers,
        )
        assert add_member_response.status_code == 200
        assert add_member_response.json()["data"]["role"] == "member"

        # 3. 验证成员列表
        members_response = await client.get(
            f"/api/teams/{team_id}/members", headers=auth_headers
        )
        assert members_response.status_code == 200
        assert len(members_response.json()["data"]) == 2

        # 4. 提升成员为管理员
        promote_response = await client.put(
            f"/api/teams/{team_id}/members/{admin_user.id}",
            json={"role": "admin"},
            headers=auth_headers,
        )
        assert promote_response.status_code == 200
        assert promote_response.json()["data"]["role"] == "admin"

        # 5. 新管理员创建看板
        board_response = await client.post(
            "/api/boards",
            json={"name": "协作看板", "team_id": team_id},
            headers=admin_headers,
        )
        assert board_response.status_code == 200
        board_id = board_response.json()["data"]["id"]

        # 6. 创建列表
        list_response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "待办"},
            headers=admin_headers,
        )
        assert list_response.status_code == 200
        list_id = list_response.json()["data"]["id"]

        # 7. 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "协作任务", "list_id": list_id},
            headers=admin_headers,
        )
        assert task_response.status_code == 200

        # 8. 原成员也能看到任务
        tasks_response = await client.get(
            f"/api/boards/{board_id}/tasks", headers=auth_headers
        )
        assert tasks_response.status_code == 200
        assert len(tasks_response.json()["data"]) == 1

    @pytest.mark.asyncio
    async def test_batch_add_members(self, client: AsyncClient, auth_headers: dict):
        """测试批量添加成员"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建测试用户
        users = []
        for i in range(3):
            user = await User.create(
                username=f"batch_collab_user_{i}",
                hashed_password=get_password_hash("password"),
                display_name=f"批量协作用户{i}",
                role="member",
                is_active=True,
            )
            users.append(user)

        # 创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "批量添加团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        # 批量添加成员
        batch_response = await client.post(
            f"/api/teams/{team_id}/members/batch",
            json={"user_ids": [u.id for u in users]},
            headers=auth_headers,
        )
        assert batch_response.status_code == 200
        assert len(batch_response.json()["data"]["success"]) == 3

        # 验证成员数量
        members_response = await client.get(
            f"/api/teams/{team_id}/members", headers=auth_headers
        )
        assert len(members_response.json()["data"]) == 4  # 创建者 + 3个新成员

    @pytest.mark.asyncio
    async def test_member_leave_team(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试成员离开团队"""
        from app.models.user import User

        # 创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "离开测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        # 添加成员
        admin_user = await User.get(username="adminuser")
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": admin_user.id},
            headers=auth_headers,
        )

        # 成员离开
        leave_response = await client.post(
            f"/api/teams/{team_id}/leave", headers=admin_headers
        )
        assert leave_response.status_code == 200

        # 验证已离开（无法访问团队）
        detail_response = await client.get(
            f"/api/teams/{team_id}", headers=admin_headers
        )
        assert detail_response.status_code == 403


class TestTaskLifecycle:
    """任务生命周期测试"""

    @pytest.mark.asyncio
    async def test_complete_task_lifecycle(self, client: AsyncClient, auth_headers: dict):
        """测试任务完整生命周期"""
        # 准备：创建团队、看板、列表
        team_response = await client.post(
            "/api/teams",
            json={"name": "任务生命周期团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "任务生命周期看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 创建多个列表
        todo_list = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "待办"},
            headers=auth_headers,
        )
        todo_list_id = todo_list.json()["data"]["id"]

        doing_list = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "进行中"},
            headers=auth_headers,
        )
        doing_list_id = doing_list.json()["data"]["id"]

        done_list = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "已完成"},
            headers=auth_headers,
        )
        done_list_id = done_list.json()["data"]["id"]

        # 1. 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={
                "title": "生命周期任务",
                "description": "测试任务生命周期",
                "list_id": todo_list_id,
                "priority": "high",
            },
            headers=auth_headers,
        )
        assert task_response.status_code == 200
        task_id = task_response.json()["data"]["id"]

        # 2. 添加子任务
        item1_response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务1"},
            headers=auth_headers,
        )
        assert item1_response.status_code == 200
        item1_id = item1_response.json()["data"]["id"]

        item2_response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务2"},
            headers=auth_headers,
        )
        assert item2_response.status_code == 200
        item2_id = item2_response.json()["data"]["id"]

        # 3. 移动任务到进行中
        move_response = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"list_id": doing_list_id},
            headers=auth_headers,
        )
        assert move_response.status_code == 200
        assert move_response.json()["data"]["list_id"] == doing_list_id

        # 4. 完成子任务
        complete_item1 = await client.put(
            f"/api/tasks/{task_id}/items/{item1_id}",
            json={"completed": True},
            headers=auth_headers,
        )
        assert complete_item1.status_code == 200
        assert complete_item1.json()["data"]["completed"] is True

        complete_item2 = await client.put(
            f"/api/tasks/{task_id}/items/{item2_id}",
            json={"completed": True},
            headers=auth_headers,
        )
        assert complete_item2.status_code == 200

        # 5. 获取任务详情，检查完成状态
        task_detail = await client.get(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=auth_headers,
        )
        assert task_detail.status_code == 200
        # 所有子任务完成后，任务应自动标记为已完成（completed_at 不为空）
        assert task_detail.json()["data"]["completed_at"] is not None

        # 6. 验证任务详情中的子任务都已完成
        items = task_detail.json()["data"].get("items", [])
        assert len(items) == 2
        for item in items:
            assert item["completed"] is True

    @pytest.mark.asyncio
    async def test_task_with_comments(self, client: AsyncClient, auth_headers: dict):
        """测试任务评论功能"""
        # 准备
        team_response = await client.post(
            "/api/teams",
            json={"name": "评论测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "评论测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        list_response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "待办"},
            headers=auth_headers,
        )
        list_id = list_response.json()["data"]["id"]

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "评论测试任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 添加评论
        comment1 = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "这是第一条评论"},
            headers=auth_headers,
        )
        assert comment1.status_code == 200

        comment2 = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "这是第二条评论"},
            headers=auth_headers,
        )
        assert comment2.status_code == 200

        # 获取评论列表
        comments_response = await client.get(
            f"/api/tasks/{task_id}/comments", headers=auth_headers
        )
        assert comments_response.status_code == 200
        comments = comments_response.json()["data"]
        assert len(comments) == 2


class TestBoardManagement:
    """看板管理流程测试"""

    @pytest.mark.asyncio
    async def test_board_with_multiple_lists(self, client: AsyncClient, auth_headers: dict):
        """测试看板多列表管理"""
        # 创建团队和看板
        team_response = await client.post(
            "/api/teams",
            json={"name": "多列表团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "多列表看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 创建多个列表
        lists = []
        for name in ["待办", "进行中", "测试中", "已完成"]:
            response = await client.post(
                f"/api/boards/{board_id}/lists",
                json={"name": name},
                headers=auth_headers,
            )
            lists.append(response.json()["data"])

        # 验证列表创建
        lists_response = await client.get(
            f"/api/boards/{board_id}/lists", headers=auth_headers
        )
        assert len(lists_response.json()["data"]) == 4

        # 重新排序列表
        reorder_response = await client.put(
            f"/api/boards/{board_id}/lists/reorder",
            json={
                "items": [
                    {"id": lists[3]["id"], "position": 1},  # 已完成放第一
                    {"id": lists[0]["id"], "position": 2},
                    {"id": lists[1]["id"], "position": 3},
                    {"id": lists[2]["id"], "position": 4},
                ]
            },
            headers=auth_headers,
        )
        assert reorder_response.status_code == 200

        # 验证新顺序
        new_lists = await client.get(
            f"/api/boards/{board_id}/lists", headers=auth_headers
        )
        first_list = new_lists.json()["data"][0]
        assert first_list["name"] == "已完成"

    @pytest.mark.asyncio
    async def test_board_access_control(self, client: AsyncClient, auth_headers: dict):
        """测试看板访问控制"""
        from app.models.user import User
        from app.core.security import get_password_hash, create_access_token

        # 创建一个普通用户（非管理员）作为非成员
        other_user = await User.create(
            username="other_member_user",
            hashed_password=get_password_hash("password123"),
            display_name="其他用户",
            role="member",
            is_active=True,
        )
        other_token = create_access_token({"sub": str(other_user.id)})
        other_headers = {"Authorization": f"Bearer {other_token}"}

        # 创建私有团队和看板
        team_response = await client.post(
            "/api/teams",
            json={"name": "私有访问团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "私有看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 非成员（普通用户）无法访问
        detail_response = await client.get(
            f"/api/boards/{board_id}", headers=other_headers
        )
        assert detail_response.status_code == 403

        # 非成员（普通用户）无法创建列表
        list_response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "非法列表"},
            headers=other_headers,
        )
        assert list_response.status_code == 403


class TestSearchAndFilter:
    """搜索和过滤测试"""

    @pytest.mark.asyncio
    async def test_user_search(self, client: AsyncClient, admin_headers: dict, auth_headers: dict):
        """测试用户搜索功能"""
        # 创建多个测试用户
        for i in range(5):
            await client.post(
                "/api/users",
                json={
                    "username": f"search_test_user_{i}",
                    "password": "password123",
                    "display_name": f"搜索测试用户{i}",
                },
                headers=admin_headers,
            )

        # 搜索用户
        search_response = await client.get(
            "/api/users/search",
            params={"q": "search_test"},
            headers=auth_headers,
        )
        assert search_response.status_code == 200
        assert len(search_response.json()["data"]) == 5

    @pytest.mark.asyncio
    async def test_user_pagination(self, client: AsyncClient, admin_headers: dict):
        """测试用户分页"""
        # 先创建一些用户
        for i in range(5):
            await client.post(
                "/api/users",
                json={
                    "username": f"page_test_user_{i}",
                    "password": "password123",
                    "display_name": f"分页测试用户{i}",
                },
                headers=admin_headers,
            )

        # 获取第一页
        page1_response = await client.get(
            "/api/users",
            params={"page": 1, "page_size": 2},
            headers=admin_headers,
        )
        assert page1_response.status_code == 200
        data = page1_response.json()["data"]
        assert len(data["items"]) == 2
        assert data["meta"]["page"] == 1

        # 获取第二页
        page2_response = await client.get(
            "/api/users",
            params={"page": 2, "page_size": 2},
            headers=admin_headers,
        )
        assert page2_response.status_code == 200
        data = page2_response.json()["data"]
        assert data["meta"]["page"] == 2
