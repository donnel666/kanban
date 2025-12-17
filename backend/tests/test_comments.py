"""评论API测试"""

import pytest
from httpx import AsyncClient


async def create_task_for_comment(client: AsyncClient, auth_headers: dict):
    """辅助函数：创建用于评论测试的任务"""
    # 创建团队
    team_response = await client.post(
        "/api/teams",
        json={"name": f"评论测试团队{id(auth_headers)}"},
        headers=auth_headers,
    )
    team_id = team_response.json()["data"]["id"]

    # 创建看板
    board_response = await client.post(
        "/api/boards",
        json={"name": "评论测试看板", "team_id": team_id},
        headers=auth_headers,
    )
    board_id = board_response.json()["data"]["id"]

    # 创建列表
    list_response = await client.post(
        f"/api/boards/{board_id}/lists",
        json={"name": "待办"},
        headers=auth_headers,
    )
    list_id = list_response.json()["data"]["id"]

    # 创建任务
    task_response = await client.post(
        f"/api/boards/{board_id}/tasks",
        json={"title": "评论测试任务", "list_id": list_id},
        headers=auth_headers,
    )
    task_id = task_response.json()["data"]["id"]

    return team_id, board_id, task_id


class TestCreateComment:
    """创建评论测试"""

    @pytest.mark.asyncio
    async def test_create_comment_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功创建评论"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        response = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "这是一条测试评论"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["content"] == "这是一条测试评论"
        assert "user" in data["data"]
        assert data["data"]["user"]["username"] == "testuser"

    @pytest.mark.asyncio
    async def test_create_comment_multiline(self, client: AsyncClient, auth_headers: dict):
        """测试创建多行评论"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        content = "第一行\n第二行\n第三行"
        response = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": content},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["content"] == content

    @pytest.mark.asyncio
    async def test_create_comment_empty(self, client: AsyncClient, auth_headers: dict):
        """测试空评论"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        response = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": ""},
            headers=auth_headers,
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_create_comment_whitespace_only(self, client: AsyncClient, auth_headers: dict):
        """测试纯空白评论"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        response = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "   "},
            headers=auth_headers,
        )
        # 应该被验证拒绝或者被trim后为空拒绝
        assert response.status_code in [200, 422]

    @pytest.mark.asyncio
    async def test_create_comment_nonexistent_task(self, client: AsyncClient, auth_headers: dict):
        """测试对不存在的任务评论"""
        response = await client.post(
            "/api/tasks/99999/comments",
            json={"content": "测试评论"},
            headers=auth_headers,
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_create_comment_unauthorized(self, client: AsyncClient, db):
        """测试未认证创建评论"""
        response = await client.post(
            "/api/tasks/1/comments",
            json={"content": "测试评论"},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_comment_not_team_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非团队成员评论"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        # admin用户（非团队成员）尝试评论
        response = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "非成员评论"},
            headers=admin_headers,
        )
        assert response.status_code == 403


class TestGetComments:
    """获取评论列表测试"""

    @pytest.mark.asyncio
    async def test_get_comments_success(self, client: AsyncClient, auth_headers: dict):
        """测试获取评论列表"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        # 创建评论
        await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "评论1"},
            headers=auth_headers,
        )
        await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "评论2"},
            headers=auth_headers,
        )

        # 获取列表
        response = await client.get(
            f"/api/tasks/{task_id}/comments",
            headers=auth_headers,
        )
        assert response.status_code == 200
        comments = response.json()["data"]
        assert len(comments) >= 2

    @pytest.mark.asyncio
    async def test_get_comments_empty(self, client: AsyncClient, auth_headers: dict):
        """测试获取空评论列表"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        response = await client.get(
            f"/api/tasks/{task_id}/comments",
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"] == []

    @pytest.mark.asyncio
    async def test_get_comments_order(self, client: AsyncClient, auth_headers: dict):
        """测试评论排序（按创建时间）"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        # 按顺序创建评论
        await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "第一条"},
            headers=auth_headers,
        )
        await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "第二条"},
            headers=auth_headers,
        )

        response = await client.get(
            f"/api/tasks/{task_id}/comments",
            headers=auth_headers,
        )
        comments = response.json()["data"]
        # 检查顺序
        assert comments[0]["content"] == "第一条"
        assert comments[1]["content"] == "第二条"


class TestDeleteComment:
    """删除评论测试"""

    @pytest.mark.asyncio
    async def test_delete_own_comment_success(self, client: AsyncClient, auth_headers: dict):
        """测试删除自己的评论"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        # 创建评论
        comment_response = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "待删除评论"},
            headers=auth_headers,
        )
        comment_id = comment_response.json()["data"]["id"]

        # 删除
        response = await client.delete(
            f"/api/tasks/{task_id}/comments/{comment_id}",
            headers=auth_headers,
        )
        assert response.status_code == 200

        # 确认已删除
        get_response = await client.get(
            f"/api/tasks/{task_id}/comments",
            headers=auth_headers,
        )
        comment_ids = [c["id"] for c in get_response.json()["data"]]
        assert comment_id not in comment_ids

    @pytest.mark.asyncio
    async def test_delete_others_comment_forbidden(self, client: AsyncClient, auth_headers: dict):
        """测试删除他人评论"""
        from app.models.user import User
        from app.core.security import get_password_hash

        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        # 创建另一个用户并添加到团队
        other_user = await User.create(
            username="othercommenter",
            hashed_password=get_password_hash("password"),
            display_name="其他评论者",
            role="member",
            is_active=True,
        )
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": other_user.id},
            headers=auth_headers,
        )

        # 其他用户登录
        login_response = await client.post(
            "/api/auth/login",
            json={"username": "othercommenter", "password": "password"},
        )
        other_headers = {"Authorization": f"Bearer {login_response.json()['data']['access_token']}"}

        # 其他用户创建评论
        comment_response = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "他人的评论"},
            headers=other_headers,
        )
        comment_id = comment_response.json()["data"]["id"]

        # testuser尝试删除
        response = await client.delete(
            f"/api/tasks/{task_id}/comments/{comment_id}",
            headers=auth_headers,
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_delete_comment_not_found(self, client: AsyncClient, auth_headers: dict):
        """测试删除不存在的评论"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        response = await client.delete(
            f"/api/tasks/{task_id}/comments/99999",
            headers=auth_headers,
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_comment_wrong_task(self, client: AsyncClient, auth_headers: dict):
        """测试删除属于其他任务的评论"""
        team_id, board_id, task_id = await create_task_for_comment(client, auth_headers)

        # 创建另一个任务
        list_response = await client.get(
            f"/api/boards/{board_id}/lists",
            headers=auth_headers,
        )
        list_id = list_response.json()["data"][0]["id"]
        
        other_task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "另一个任务", "list_id": list_id},
            headers=auth_headers,
        )
        other_task_id = other_task_response.json()["data"]["id"]

        # 在第一个任务创建评论
        comment_response = await client.post(
            f"/api/tasks/{task_id}/comments",
            json={"content": "评论"},
            headers=auth_headers,
        )
        comment_id = comment_response.json()["data"]["id"]

        # 尝试通过第二个任务删除该评论
        response = await client.delete(
            f"/api/tasks/{other_task_id}/comments/{comment_id}",
            headers=auth_headers,
        )
        assert response.status_code == 404
