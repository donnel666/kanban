"""系统API测试"""

import pytest
from httpx import AsyncClient


class TestSystemStatus:
    """系统状态测试"""

    @pytest.mark.asyncio
    async def test_get_status_not_activated(self, client: AsyncClient, db):
        """测试系统未激活状态"""
        response = await client.get("/api/system/status")
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["activated"] is False

    @pytest.mark.asyncio
    async def test_get_status_activated(self, client: AsyncClient, auth_headers: dict):
        """测试系统已激活状态"""
        # auth_headers fixture已创建用户，所以系统应该已激活
        response = await client.get("/api/system/status")
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["activated"] is True


class TestSystemActivate:
    """系统激活测试"""

    @pytest.mark.asyncio
    async def test_activate_success(self, client: AsyncClient, db):
        """测试成功激活系统"""
        response = await client.post(
            "/api/system/activate",
            json={
                "username": "admin",
                "password": "admin123456",
                "display_name": "系统管理员",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["message"] == "系统激活成功"
        assert "access_token" in data["data"]
        assert data["data"]["token_type"] == "bearer"

    @pytest.mark.asyncio
    async def test_activate_already_activated(self, client: AsyncClient, auth_headers: dict):
        """测试重复激活"""
        # 系统已经通过auth_headers激活
        response = await client.post(
            "/api/system/activate",
            json={
                "username": "admin2",
                "password": "admin123456",
                "display_name": "第二个管理员",
            },
        )
        assert response.status_code == 403
        assert "已激活" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_activate_empty_username(self, client: AsyncClient, db):
        """测试空用户名激活"""
        response = await client.post(
            "/api/system/activate",
            json={
                "username": "",
                "password": "admin123456",
                "display_name": "管理员",
            },
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_activate_short_password(self, client: AsyncClient, db):
        """测试密码太短"""
        response = await client.post(
            "/api/system/activate",
            json={
                "username": "admin",
                "password": "123",
                "display_name": "管理员",
            },
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_activate_missing_display_name(self, client: AsyncClient, db):
        """测试缺少显示名称"""
        response = await client.post(
            "/api/system/activate",
            json={
                "username": "admin",
                "password": "admin123456",
            },
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_activate_and_login(self, client: AsyncClient, db):
        """测试激活后可以正常登录"""
        # 激活系统
        activate_response = await client.post(
            "/api/system/activate",
            json={
                "username": "firstadmin",
                "password": "password123",
                "display_name": "首位管理员",
            },
        )
        assert activate_response.status_code == 200

        # 使用相同凭证登录
        login_response = await client.post(
            "/api/auth/login",
            json={
                "username": "firstadmin",
                "password": "password123",
            },
        )
        assert login_response.status_code == 200
        assert "access_token" in login_response.json()["data"]

    @pytest.mark.asyncio
    async def test_activate_creates_admin_role(self, client: AsyncClient, db):
        """测试激活创建的用户是管理员角色"""
        # 激活系统
        activate_response = await client.post(
            "/api/system/activate",
            json={
                "username": "roleadmin",
                "password": "password123",
                "display_name": "角色测试管理员",
            },
        )
        token = activate_response.json()["data"]["access_token"]

        # 获取用户信息
        me_response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me_response.status_code == 200
        assert me_response.json()["data"]["role"] == "admin"


class TestHealthCheck:
    """健康检查测试"""

    @pytest.mark.asyncio
    async def test_health_check(self, client: AsyncClient, db):
        """测试健康检查端点"""
        response = await client.get("/api/health")
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["status"] == "healthy"
