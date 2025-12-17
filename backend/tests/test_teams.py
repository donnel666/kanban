"""团队管理API测试"""

import pytest
from httpx import AsyncClient


class TestCreateTeam:
    """创建团队测试"""

    @pytest.mark.asyncio
    async def test_create_team_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功创建团队"""
        response = await client.post(
            "/api/teams",
            json={"name": "测试团队", "description": "这是一个测试团队"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["name"] == "测试团队"
        assert data["data"]["description"] == "这是一个测试团队"

    @pytest.mark.asyncio
    async def test_create_team_duplicate_name(self, client: AsyncClient, auth_headers: dict):
        """测试创建重名团队"""
        # 先创建一个团队
        await client.post(
            "/api/teams",
            json={"name": "重复团队"},
            headers=auth_headers,
        )
        # 尝试创建同名团队
        response = await client.post(
            "/api/teams",
            json={"name": "重复团队"},
            headers=auth_headers,
        )
        assert response.status_code == 409  # 资源冲突
        assert "团队名称已存在" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_create_team_unauthorized(self, client: AsyncClient):
        """测试未认证创建团队"""
        response = await client.post(
            "/api/teams",
            json={"name": "测试团队"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_team_empty_name(self, client: AsyncClient, auth_headers: dict):
        """测试空名称创建团队"""
        response = await client.post(
            "/api/teams",
            json={"name": ""},
            headers=auth_headers,
        )
        assert response.status_code == 422  # Pydantic校验失败


class TestGetTeams:
    """获取团队列表测试"""

    @pytest.mark.asyncio
    async def test_get_my_teams_empty(self, client: AsyncClient, auth_headers: dict):
        """测试获取空团队列表"""
        response = await client.get("/api/teams", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"] == []

    @pytest.mark.asyncio
    async def test_get_my_teams_with_data(self, client: AsyncClient, auth_headers: dict):
        """测试获取有数据的团队列表"""
        # 先创建团队
        await client.post(
            "/api/teams",
            json={"name": "我的团队"},
            headers=auth_headers,
        )
        response = await client.get("/api/teams", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 1
        assert data["data"][0]["name"] == "我的团队"


class TestGetTeamDetail:
    """获取团队详情测试"""

    @pytest.mark.asyncio
    async def test_get_team_detail_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功获取团队详情"""
        # 先创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "详情测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        response = await client.get(f"/api/teams/{team_id}", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["name"] == "详情测试团队"

    @pytest.mark.asyncio
    async def test_get_team_detail_not_found(self, client: AsyncClient, auth_headers: dict):
        """测试获取不存在的团队"""
        response = await client.get("/api/teams/99999", headers=auth_headers)
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_team_detail_not_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非成员获取团队详情"""
        # 用auth_headers创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "私有团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 用admin_headers尝试访问（非成员）
        response = await client.get(f"/api/teams/{team_id}", headers=admin_headers)
        assert response.status_code == 403


class TestUpdateTeam:
    """更新团队测试"""

    @pytest.mark.asyncio
    async def test_update_team_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功更新团队"""
        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "原名称"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 更新团队
        response = await client.put(
            f"/api/teams/{team_id}",
            json={"name": "新名称", "description": "新描述"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["name"] == "新名称"
        assert data["data"]["description"] == "新描述"


class TestDeleteTeam:
    """删除团队测试"""

    @pytest.mark.asyncio
    async def test_delete_team_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功删除团队"""
        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "待删除团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 删除团队
        response = await client.delete(f"/api/teams/{team_id}", headers=auth_headers)
        assert response.status_code == 200

        # 确认已删除
        get_response = await client.get(f"/api/teams/{team_id}", headers=auth_headers)
        assert get_response.status_code == 404


class TestTeamMembers:
    """团队成员管理测试"""

    @pytest.mark.asyncio
    async def test_get_members_success(self, client: AsyncClient, auth_headers: dict):
        """测试获取成员列表"""
        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "成员测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        response = await client.get(f"/api/teams/{team_id}/members", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert len(data["data"]) == 1  # 创建者自动成为成员
        assert data["data"][0]["role"] == "admin"

    @pytest.mark.asyncio
    async def test_add_member_success(self, client: AsyncClient, auth_headers: dict):
        """测试添加成员"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建要添加的用户
        new_user = await User.create(
            username="newmember",
            hashed_password=get_password_hash("password"),
            display_name="新成员",
            role="member",
            is_active=True,
        )

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "添加成员团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 添加成员
        response = await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": new_user.id},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["role"] == "member"

    @pytest.mark.asyncio
    async def test_add_member_already_exists(self, client: AsyncClient, auth_headers: dict):
        """测试添加已存在的成员"""
        from app.models.user import User

        # 获取当前用户ID
        user = await User.get(username="testuser")

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "重复成员团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 尝试添加自己（创建者已自动加入）
        response = await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": user.id},
            headers=auth_headers,
        )
        assert response.status_code == 409  # 资源冲突
        assert "用户已是团队成员" in response.json()["detail"]


class TestBatchAddMembers:
    """批量添加成员测试"""

    @pytest.mark.asyncio
    async def test_batch_add_success(self, client: AsyncClient, auth_headers: dict):
        """测试批量添加成员"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建多个用户
        users = []
        for i in range(3):
            user = await User.create(
                username=f"batchuser{i}",
                hashed_password=get_password_hash("password"),
                display_name=f"批量用户{i}",
                role="member",
                is_active=True,
            )
            users.append(user)

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "批量添加团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 批量添加
        response = await client.post(
            f"/api/teams/{team_id}/members/batch",
            json={"user_ids": [u.id for u in users]},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert len(data["success"]) == 3
        assert len(data["failed"]) == 0

    @pytest.mark.asyncio
    async def test_batch_add_partial_failure(self, client: AsyncClient, auth_headers: dict):
        """测试批量添加部分失败"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建一个用户
        user = await User.create(
            username="partialuser",
            hashed_password=get_password_hash("password"),
            display_name="部分用户",
            role="member",
            is_active=True,
        )

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "部分失败团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 批量添加（包含不存在的用户ID）
        response = await client.post(
            f"/api/teams/{team_id}/members/batch",
            json={"user_ids": [user.id, 99999]},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert len(data["success"]) == 1
        assert len(data["failed"]) == 1
        assert data["failed"][0]["reason"] == "用户不存在"


class TestUpdateMemberRole:
    """更新成员角色测试"""

    @pytest.mark.asyncio
    async def test_update_role_without_body(self, client: AsyncClient, auth_headers: dict):
        """测试更新角色时没有请求体应返回422"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建要添加的用户
        new_user = await User.create(
            username="roleuser",
            hashed_password=get_password_hash("password"),
            display_name="角色测试用户",
            role="member",
            is_active=True,
        )

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "角色测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 添加成员
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": new_user.id},
            headers=auth_headers,
        )

        # 不带请求体尝试更新角色 - 应返回 422 而非服务器错误
        response = await client.put(
            f"/api/teams/{team_id}/members/{new_user.id}",
            headers=auth_headers,
        )
        assert response.status_code == 422  # Pydantic 校验失败，而非 500

    @pytest.mark.asyncio
    async def test_update_role_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功更新成员角色"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建要添加的用户
        new_user = await User.create(
            username="roleuser2",
            hashed_password=get_password_hash("password"),
            display_name="角色测试用户2",
            role="member",
            is_active=True,
        )

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "角色成功测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 添加成员
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": new_user.id},
            headers=auth_headers,
        )

        # 更新角色为管理员
        response = await client.put(
            f"/api/teams/{team_id}/members/{new_user.id}",
            json={"role": "admin"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["role"] == "admin"


class TestLeaveTeam:
    """离开团队测试"""

    @pytest.mark.asyncio
    async def test_leave_team_creator_forbidden(self, client: AsyncClient, auth_headers: dict):
        """测试创建者不能离开团队"""
        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "创建者离开测试"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 尝试离开
        response = await client.post(f"/api/teams/{team_id}/leave", headers=auth_headers)
        assert response.status_code == 409  # 资源冲突
        assert "创建者无法离开" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_leave_team_member_success(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试普通成员成功离开团队"""
        from app.models.user import User

        # 创建团队（用auth_headers）
        create_response = await client.post(
            "/api/teams",
            json={"name": "成员离开测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 获取admin用户ID并添加到团队
        admin_user = await User.get(username="adminuser")
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": admin_user.id},
            headers=auth_headers,
        )

        # admin用户离开团队
        response = await client.post(f"/api/teams/{team_id}/leave", headers=admin_headers)
        assert response.status_code == 200
        assert "已离开团队" in response.json()["message"]

    @pytest.mark.asyncio
    async def test_leave_team_not_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非成员离开团队被拒绝"""
        # 创建团队（用auth_headers）
        create_response = await client.post(
            "/api/teams",
            json={"name": "非成员离开测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # admin用户（非成员）尝试离开
        response = await client.post(f"/api/teams/{team_id}/leave", headers=admin_headers)
        assert response.status_code == 409  # 资源冲突
        assert "不是此团队成员" in response.json()["detail"]


class TestUpdateMemberRoleEdgeCases:
    """更新成员角色边缘情况测试"""

    @pytest.mark.asyncio
    async def test_update_creator_role_forbidden(self, client: AsyncClient, auth_headers: dict):
        """测试不能修改创建者角色"""
        from app.models.user import User

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "创建者角色测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]
        creator = await User.get(username="testuser")

        # 尝试修改创建者角色
        response = await client.put(
            f"/api/teams/{team_id}/members/{creator.id}",
            json={"role": "member"},
            headers=auth_headers,
        )
        assert response.status_code == 409  # 资源冲突
        assert "无法修改团队创建者" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_update_nonexistent_member(self, client: AsyncClient, auth_headers: dict):
        """测试更新不存在的成员"""
        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "不存在成员测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 尝试更新不存在的成员
        response = await client.put(
            f"/api/teams/{team_id}/members/99999",
            json={"role": "admin"},
            headers=auth_headers,
        )
        assert response.status_code == 404
        assert "成员不存在" in response.json()["detail"]


class TestRemoveMember:
    """移除成员测试"""

    @pytest.mark.asyncio
    async def test_remove_member_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功移除成员"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建要添加的用户
        new_user = await User.create(
            username="toremove",
            hashed_password=get_password_hash("password"),
            display_name="待移除用户",
            role="member",
            is_active=True,
        )

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "移除成员测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 添加成员
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": new_user.id},
            headers=auth_headers,
        )

        # 移除成员
        response = await client.delete(
            f"/api/teams/{team_id}/members/{new_user.id}",
            headers=auth_headers,
        )
        assert response.status_code == 200

        # 验证成员已被移除
        members_response = await client.get(f"/api/teams/{team_id}/members", headers=auth_headers)
        member_ids = [m["user_id"] for m in members_response.json()["data"]]
        assert new_user.id not in member_ids

    @pytest.mark.asyncio
    async def test_remove_creator_forbidden(self, client: AsyncClient, auth_headers: dict):
        """测试不能移除创建者"""
        from app.models.user import User

        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "移除创建者测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]
        creator = await User.get(username="testuser")

        # 尝试移除创建者
        response = await client.delete(
            f"/api/teams/{team_id}/members/{creator.id}",
            headers=auth_headers,
        )
        assert response.status_code == 409  # 资源冲突
        assert "无法移除团队创建者" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_remove_nonexistent_member(self, client: AsyncClient, auth_headers: dict):
        """测试移除不存在的成员"""
        # 创建团队
        create_response = await client.post(
            "/api/teams",
            json={"name": "移除不存在成员测试团队"},
            headers=auth_headers,
        )
        team_id = create_response.json()["data"]["id"]

        # 尝试移除不存在的成员
        response = await client.delete(
            f"/api/teams/{team_id}/members/99999",
            headers=auth_headers,
        )
        assert response.status_code == 404
        assert "成员不存在" in response.json()["detail"]
