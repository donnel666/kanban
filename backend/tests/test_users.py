"""用户管理API测试"""

import pytest
from httpx import AsyncClient


class TestGetUsers:
    """获取用户列表测试"""

    @pytest.mark.asyncio
    async def test_get_users_as_admin(self, client: AsyncClient, admin_headers: dict):
        """测试管理员获取用户列表"""
        response = await client.get("/api/users", headers=admin_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert "items" in data["data"]
        assert "meta" in data["data"]

    @pytest.mark.asyncio
    async def test_get_users_as_member(self, client: AsyncClient, auth_headers: dict):
        """测试普通用户获取用户列表被拒绝"""
        response = await client.get("/api/users", headers=auth_headers)
        assert response.status_code == 403
        assert "权限不足" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_get_users_unauthorized(self, client: AsyncClient):
        """测试未认证获取用户列表"""
        response = await client.get("/api/users")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_users_with_pagination(self, client: AsyncClient, admin_headers: dict):
        """测试分页获取用户列表"""
        response = await client.get(
            "/api/users",
            params={"page": 1, "page_size": 10},
            headers=admin_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["meta"]["page"] == 1
        assert data["meta"]["page_size"] == 10

    @pytest.mark.asyncio
    async def test_get_users_with_search(self, client: AsyncClient, admin_headers: dict):
        """测试搜索用户列表"""
        response = await client.get(
            "/api/users",
            params={"q": "admin"},
            headers=admin_headers,
        )
        assert response.status_code == 200


class TestCreateUser:
    """创建用户测试"""

    @pytest.mark.asyncio
    async def test_create_user_success(self, client: AsyncClient, admin_headers: dict):
        """测试管理员成功创建用户"""
        response = await client.post(
            "/api/users",
            json={
                "username": "newuser",
                "password": "password123",
                "display_name": "新用户",
                "role": "member",
            },
            headers=admin_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["username"] == "newuser"
        assert data["data"]["display_name"] == "新用户"
        assert data["data"]["role"] == "member"
        assert data["data"]["is_active"] is True

    @pytest.mark.asyncio
    async def test_create_user_duplicate_username(self, client: AsyncClient, admin_headers: dict):
        """测试创建重复用户名"""
        # 先创建一个用户
        await client.post(
            "/api/users",
            json={
                "username": "duplicateuser",
                "password": "password123",
                "display_name": "重复用户",
            },
            headers=admin_headers,
        )
        # 尝试创建同名用户
        response = await client.post(
            "/api/users",
            json={
                "username": "duplicateuser",
                "password": "password123",
                "display_name": "重复用户2",
            },
            headers=admin_headers,
        )
        assert response.status_code == 409  # 资源冲突
        assert "用户名已存在" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_create_user_as_member(self, client: AsyncClient, auth_headers: dict):
        """测试普通用户创建用户被拒绝"""
        response = await client.post(
            "/api/users",
            json={
                "username": "newuser2",
                "password": "password123",
                "display_name": "新用户2",
            },
            headers=auth_headers,
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_create_user_missing_fields(self, client: AsyncClient, admin_headers: dict):
        """测试缺少必填字段"""
        response = await client.post(
            "/api/users",
            json={"username": "incomplete"},
            headers=admin_headers,
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_create_user_short_password(self, client: AsyncClient, admin_headers: dict):
        """测试密码太短"""
        response = await client.post(
            "/api/users",
            json={
                "username": "shortpwd",
                "password": "123",
                "display_name": "密码短",
            },
            headers=admin_headers,
        )
        assert response.status_code == 422


class TestGetUser:
    """获取用户详情测试"""

    @pytest.mark.asyncio
    async def test_get_user_success(self, client: AsyncClient, admin_headers: dict):
        """测试管理员获取用户详情"""
        # 先创建用户
        create_response = await client.post(
            "/api/users",
            json={
                "username": "detailuser",
                "password": "password123",
                "display_name": "详情用户",
            },
            headers=admin_headers,
        )
        user_id = create_response.json()["data"]["id"]

        response = await client.get(f"/api/users/{user_id}", headers=admin_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["username"] == "detailuser"

    @pytest.mark.asyncio
    async def test_get_user_not_found(self, client: AsyncClient, admin_headers: dict):
        """测试获取不存在的用户"""
        response = await client.get("/api/users/99999", headers=admin_headers)
        assert response.status_code == 404
        assert "用户不存在" in response.json()["detail"]


class TestUpdateUser:
    """更新用户信息测试"""

    @pytest.mark.asyncio
    async def test_update_user_success(self, client: AsyncClient, system_admin_headers: dict):
        """测试系统管理员成功更新用户"""
        # 先创建用户
        create_response = await client.post(
            "/api/users",
            json={
                "username": "updateuser",
                "password": "password123",
                "display_name": "原名称",
            },
            headers=system_admin_headers,
        )
        user_id = create_response.json()["data"]["id"]

        # 设置用户角色为 admin 需要系统管理员权限
        response = await client.put(
            f"/api/users/{user_id}",
            json={"display_name": "新名称", "role": "admin"},
            headers=system_admin_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["display_name"] == "新名称"
        assert data["data"]["role"] == "admin"

    @pytest.mark.asyncio
    async def test_update_user_not_found(self, client: AsyncClient, admin_headers: dict):
        """测试更新不存在的用户"""
        response = await client.put(
            "/api/users/99999",
            json={"display_name": "新名称"},
            headers=admin_headers,
        )
        assert response.status_code == 404


class TestUpdateUserStatus:
    """禁用/启用用户测试"""

    @pytest.mark.asyncio
    async def test_disable_user_success(self, client: AsyncClient, admin_headers: dict):
        """测试管理员成功禁用用户"""
        # 先创建用户
        create_response = await client.post(
            "/api/users",
            json={
                "username": "disableuser",
                "password": "password123",
                "display_name": "待禁用",
            },
            headers=admin_headers,
        )
        user_id = create_response.json()["data"]["id"]

        response = await client.put(
            f"/api/users/{user_id}/status",
            json={"is_active": False},
            headers=admin_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["is_active"] is False
        assert "禁用成功" in response.json()["message"]

    @pytest.mark.asyncio
    async def test_enable_user_success(self, client: AsyncClient, admin_headers: dict):
        """测试管理员成功启用用户"""
        # 先创建用户并禁用
        create_response = await client.post(
            "/api/users",
            json={
                "username": "enableuser",
                "password": "password123",
                "display_name": "待启用",
            },
            headers=admin_headers,
        )
        user_id = create_response.json()["data"]["id"]
        await client.put(
            f"/api/users/{user_id}/status",
            json={"is_active": False},
            headers=admin_headers,
        )

        response = await client.put(
            f"/api/users/{user_id}/status",
            json={"is_active": True},
            headers=admin_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["is_active"] is True
        assert "启用成功" in response.json()["message"]

    @pytest.mark.asyncio
    async def test_disable_self_forbidden(self, client: AsyncClient, admin_headers: dict):
        """测试管理员无法禁用自己"""
        from app.models.user import User

        admin = await User.get(username="adminuser")
        response = await client.put(
            f"/api/users/{admin.id}/status",
            json={"is_active": False},
            headers=admin_headers,
        )
        assert response.status_code == 409  # 资源冲突
        assert "无法禁用自己的账户" in response.json()["detail"]


class TestResetPassword:
    """重置密码测试"""

    @pytest.mark.asyncio
    async def test_reset_password_success(self, client: AsyncClient, admin_headers: dict):
        """测试管理员成功重置密码"""
        # 先创建用户
        create_response = await client.post(
            "/api/users",
            json={
                "username": "resetpwduser",
                "password": "oldpassword",
                "display_name": "重置密码",
            },
            headers=admin_headers,
        )
        user_id = create_response.json()["data"]["id"]

        response = await client.put(
            f"/api/users/{user_id}/password",
            json={"password": "newpassword123"},
            headers=admin_headers,
        )
        assert response.status_code == 200
        assert "密码重置成功" in response.json()["message"]

        # 验证新密码可以登录
        login_response = await client.post(
            "/api/auth/login",
            json={"username": "resetpwduser", "password": "newpassword123"},
        )
        assert login_response.status_code == 200

    @pytest.mark.asyncio
    async def test_reset_password_too_short(self, client: AsyncClient, admin_headers: dict):
        """测试密码太短"""
        # 先创建用户
        create_response = await client.post(
            "/api/users",
            json={
                "username": "shortresetuser",
                "password": "password123",
                "display_name": "短密码",
            },
            headers=admin_headers,
        )
        user_id = create_response.json()["data"]["id"]

        response = await client.put(
            f"/api/users/{user_id}/password",
            json={"password": "123"},
            headers=admin_headers,
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_reset_password_user_not_found(self, client: AsyncClient, admin_headers: dict):
        """测试重置不存在用户的密码"""
        response = await client.put(
            "/api/users/99999/password",
            json={"password": "newpassword123"},
            headers=admin_headers,
        )
        assert response.status_code == 404
