"""认证API测试"""

from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient


class TestLogin:
    """登录测试"""

    @pytest.mark.asyncio
    async def test_login_success(self, client: AsyncClient, auth_headers: dict):
        """测试正确的用户名密码登录"""
        # auth_headers fixture已经创建了testuser用户
        response = await client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "testpass123"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert "access_token" in data["data"]
        assert data["data"]["token_type"] == "bearer"
        expires_at = datetime.fromisoformat(data["data"]["expires_at"])
        delta = expires_at - datetime.now(timezone.utc)
        assert timedelta(hours=23) < delta < timedelta(hours=25)

    @pytest.mark.asyncio
    async def test_login_remember_me_30_days(self, client: AsyncClient, auth_headers: dict):
        """测试保持登录获取30天有效期"""
        response = await client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "testpass123", "remember_me": True},
        )
        assert response.status_code == 200
        data = response.json()
        expires_at = datetime.fromisoformat(data["data"]["expires_at"])
        delta = expires_at - datetime.now(timezone.utc)
        assert delta > timedelta(days=29)
        assert delta < timedelta(days=31)

    @pytest.mark.asyncio
    async def test_login_wrong_password(self, client: AsyncClient, auth_headers: dict):
        """测试错误密码登录"""
        response = await client.post(
            "/api/auth/login",
            json={"username": "testuser", "password": "wrongpassword"},
        )
        assert response.status_code == 401
        assert "密码错误" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_login_nonexistent_user(self, client: AsyncClient, db):
        """测试不存在的用户登录"""
        response = await client.post(
            "/api/auth/login",
            json={"username": "nonexistent", "password": "anypassword"},
        )
        assert response.status_code == 401
        assert "用户名或密码错误" in response.json()["detail"] or "用户不存在" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_login_disabled_user(self, client: AsyncClient):
        """测试禁用用户登录"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建一个禁用的用户
        await User.create(
            username="disableduser",
            hashed_password=get_password_hash("password123"),
            display_name="禁用用户",
            role="member",
            is_active=False,
        )

        response = await client.post(
            "/api/auth/login",
            json={"username": "disableduser", "password": "password123"},
        )
        assert response.status_code == 401
        assert "禁用" in response.json()["detail"] or "停用" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_login_missing_username(self, client: AsyncClient, db):
        """测试缺少用户名"""
        response = await client.post(
            "/api/auth/login",
            json={"password": "anypassword"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_login_missing_password(self, client: AsyncClient, db):
        """测试缺少密码"""
        response = await client.post(
            "/api/auth/login",
            json={"username": "anyuser"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_login_empty_credentials(self, client: AsyncClient, db):
        """测试空凭证"""
        response = await client.post(
            "/api/auth/login",
            json={"username": "", "password": ""},
        )
        assert response.status_code == 422


class TestGetCurrentUser:
    """获取当前用户信息测试"""

    @pytest.mark.asyncio
    async def test_get_me_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功获取当前用户信息"""
        response = await client.get("/api/auth/me", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["username"] == "testuser"
        assert data["data"]["display_name"] == "测试用户"
        assert data["data"]["role"] == "member"
        assert data["data"]["is_active"] is True

    @pytest.mark.asyncio
    async def test_get_me_as_admin(self, client: AsyncClient, admin_headers: dict):
        """测试管理员获取当前用户信息"""
        response = await client.get("/api/auth/me", headers=admin_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["username"] == "adminuser"
        assert data["data"]["role"] == "admin"

    @pytest.mark.asyncio
    async def test_get_me_unauthorized(self, client: AsyncClient, db):
        """测试未认证获取用户信息"""
        response = await client.get("/api/auth/me")
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_me_invalid_token(self, client: AsyncClient, db):
        """测试无效Token获取用户信息"""
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer invalid_token_here"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_get_me_expired_token(self, client: AsyncClient, db):
        """测试过期Token获取用户信息"""
        from datetime import timedelta
        from app.core.security import create_access_token
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建用户
        await User.create(
            username="expireduser",
            hashed_password=get_password_hash("password"),
            display_name="过期Token用户",
            role="member",
            is_active=True,
        )

        # 创建一个过期的token
        expired_token = create_access_token(
            {"sub": "expireduser"},
            expires_delta=timedelta(seconds=-1)  # 过期时间设为负数
        )

        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        assert response.status_code == 401
        assert "过期" in response.json()["detail"]


class TestTokenValidation:
    """Token验证测试"""

    @pytest.mark.asyncio
    async def test_token_without_bearer_prefix(self, client: AsyncClient, auth_headers: dict):
        """测试没有Bearer前缀的Token"""
        token = auth_headers["Authorization"].replace("Bearer ", "")
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": token},
        )
        # 应该返回401，因为格式不正确
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_malformed_authorization_header(self, client: AsyncClient, db):
        """测试格式错误的Authorization头"""
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": "NotBearer sometoken"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_deleted_user_token(self, client: AsyncClient):
        """测试已删除用户的Token"""
        from app.models.user import User
        from app.core.security import get_password_hash, create_access_token

        # 创建用户
        user = await User.create(
            username="tobedeleted",
            hashed_password=get_password_hash("password"),
            display_name="将被删除",
            role="member",
            is_active=True,
        )

        # 生成token
        token = create_access_token({"sub": str(user.id)})

        # 删除用户
        await user.delete()

        # 尝试使用token
        response = await client.get(
            "/api/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401
        assert "用户不存在" in response.json()["detail"]
