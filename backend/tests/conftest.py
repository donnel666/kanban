"""测试配置和fixtures"""

import asyncio
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from tortoise import Tortoise

from app.main import app

# 配置 pytest-asyncio
pytest_plugins = ["pytest_asyncio"]


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """创建事件循环"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db() -> AsyncGenerator[None, None]:
    """初始化测试数据库"""
    await Tortoise.init(
        db_url="sqlite://:memory:",
        modules={"models": ["app.models"]},
    )
    await Tortoise.generate_schemas()
    yield
    await Tortoise.close_connections()


@pytest_asyncio.fixture
async def client(db: None) -> AsyncGenerator[AsyncClient, None]:
    """创建测试客户端"""
    # 重置速率限制器状态
    from app.core.rate_limit import upload_rate_limiter, password_verify_rate_limiter
    upload_rate_limiter._requests.clear()
    password_verify_rate_limiter._requests.clear()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def auth_headers(client: AsyncClient) -> dict[str, str]:
    """获取认证头（创建测试用户并登录）"""
    from app.models.user import User
    from app.core.security import get_password_hash

    # 创建测试用户
    await User.create(
        username="testuser",
        hashed_password=get_password_hash("testpass123"),
        display_name="测试用户",
        role="member",
        is_active=True,
    )

    # 登录获取token
    response = await client.post(
        "/api/auth/login",
        json={"username": "testuser", "password": "testpass123"},
    )
    token = response.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def admin_headers(client: AsyncClient) -> dict[str, str]:
    """获取管理员认证头"""
    from app.models.user import User
    from app.core.security import get_password_hash

    # 创建管理员用户
    await User.create(
        username="adminuser",
        hashed_password=get_password_hash("adminpass123"),
        display_name="管理员",
        role="admin",
        is_active=True,
    )

    response = await client.post(
        "/api/auth/login",
        json={"username": "adminuser", "password": "adminpass123"},
    )
    token = response.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def system_admin_headers(client: AsyncClient) -> dict[str, str]:
    """获取系统管理员认证头"""
    from app.models.user import User
    from app.core.security import get_password_hash

    # 创建系统管理员用户
    await User.create(
        username="sysadminuser",
        hashed_password=get_password_hash("sysadminpass123"),
        display_name="系统管理员",
        role="system_admin",
        is_active=True,
    )

    response = await client.post(
        "/api/auth/login",
        json={"username": "sysadminuser", "password": "sysadminpass123"},
    )
    token = response.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}
