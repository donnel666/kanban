"""后端端到端集成测试"""

import pytest
from httpx import AsyncClient


async def create_member_user(
    client: AsyncClient, admin_headers: dict, username: str, password: str
) -> int:
    """创建团队成员用户"""
    resp = await client.post(
        "/api/users",
        headers=admin_headers,
        json={
            "username": username,
            "password": password,
            "display_name": "集成成员",
            "role": "member",
        },
    )
    assert resp.status_code == 200
    return resp.json()["data"]["id"]


async def login_headers(client: AsyncClient, username: str, password: str) -> dict:
    """获取登录后的认证头"""
    resp = await client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert resp.status_code == 200
    token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


class TestIntegrationFlow:
    """登录→团队→看板→列表→任务完整链路测试"""

    @pytest.mark.asyncio
    async def test_full_flow_and_permissions(
        self, client: AsyncClient, admin_headers: dict, auth_headers: dict
    ):
        """完整链路+权限校验"""
        member_username = "integration_member"
        member_password = "memberpass123"
        member_id = await create_member_user(
            client, admin_headers, member_username, member_password
        )

        team_resp = await client.post(
            "/api/teams",
            headers=admin_headers,
            json={"name": "集成测试团队", "description": "端到端链路"},
        )
        assert team_resp.status_code == 200
        team_id = team_resp.json()["data"]["id"]

        add_member_resp = await client.post(
            f"/api/teams/{team_id}/members",
            headers=admin_headers,
            json={"user_id": member_id},
        )
        assert add_member_resp.status_code == 200

        # 非团队成员无法在团队内创建看板
        forbidden_board = await client.post(
            "/api/boards",
            headers=auth_headers,
            json={"name": "越权看板", "team_id": team_id, "description": "无权限"},
        )
        assert forbidden_board.status_code == 403

        board_resp = await client.post(
            "/api/boards",
            headers=admin_headers,
            json={
                "name": "集成测试看板",
                "team_id": team_id,
                "description": "跨接口校验",
            },
        )
        assert board_resp.status_code == 200
        board_id = board_resp.json()["data"]["id"]

        list_resp = await client.post(
            f"/api/boards/{board_id}/lists",
            headers=admin_headers,
            json={"name": "待办"},
        )
        assert list_resp.status_code == 200
        list_id = list_resp.json()["data"]["id"]

        member_headers = await login_headers(client, member_username, member_password)

        task_resp = await client.post(
            f"/api/boards/{board_id}/tasks",
            headers=member_headers,
            json={
                "title": "集成任务",
                "description": "验证跨接口流程",
                "list_id": list_id,
                "assignee_id": member_id,
            },
        )
        assert task_resp.status_code == 200
        task_id = task_resp.json()["data"]["id"]

        tasks_resp = await client.get(
            f"/api/boards/{board_id}/tasks", headers=member_headers
        )
        assert tasks_resp.status_code == 200
        tasks = tasks_resp.json()["data"]
        assert len(tasks) == 1
        assert tasks[0]["title"] == "集成任务"

        update_resp = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=member_headers,
            json={
                "title": "更新后的任务",
                "description": "集成链路更新",
                "list_id": list_id,
            },
        )
        assert update_resp.status_code == 200
        assert update_resp.json()["data"]["title"] == "更新后的任务"

        # 非成员无法访问看板任务
        forbidden_tasks = await client.get(
            f"/api/boards/{board_id}/tasks", headers=auth_headers
        )
        assert forbidden_tasks.status_code == 403

        delete_resp = await client.delete(
            f"/api/boards/{board_id}/tasks/{task_id}", headers=member_headers
        )
        assert delete_resp.status_code == 200

        # 删除后任务列表为空
        tasks_after = await client.get(
            f"/api/boards/{board_id}/tasks", headers=member_headers
        )
        assert tasks_after.status_code == 200
        assert tasks_after.json()["data"] == []
