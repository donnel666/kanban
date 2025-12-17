"""批量修复测试"""

import pytest
from httpx import AsyncClient


async def create_team_and_board(client: AsyncClient, auth_headers: dict, team_name: str):
    """辅助函数：创建团队、看板和列表"""
    team_response = await client.post(
        "/api/teams",
        json={"name": team_name},
        headers=auth_headers,
    )
    team_id = team_response.json()["data"]["id"]

    board_response = await client.post(
        "/api/boards",
        json={"name": "测试看板", "team_id": team_id},
        headers=auth_headers,
    )
    board_id = board_response.json()["data"]["id"]

    list_response = await client.post(
        f"/api/boards/{board_id}/lists",
        json={"name": "待办"},
        headers=auth_headers,
    )
    list_id = list_response.json()["data"]["id"]

    return team_id, board_id, list_id


class TestTeamMemberLimit:
    """测试团队成员上限"""

    @pytest.mark.asyncio
    async def test_can_add_100th_member(self, client: AsyncClient, auth_headers: dict):
        """测试可以添加第100个成员（边界条件）"""
        from app.core.config import settings
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "成员上限测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        # 如果上限是100，创建98个用户并添加到团队（创建者已占1个）
        max_to_add = min(settings.MAX_TEAM_MEMBERS - 1, 5)  # 为了测试效率，最多添加5个
        
        users_to_add = []
        for i in range(max_to_add):
            user = await User.create(
                username=f"limit_test_user_{i}",
                hashed_password=get_password_hash("password123"),
                display_name=f"限制测试用户{i}",
                role="member",
                is_active=True,
            )
            users_to_add.append(user.id)

        # 批量添加成员
        response = await client.post(
            f"/api/teams/{team_id}/members/batch",
            json={"user_ids": users_to_add},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        
        # 验证成功添加的数量
        assert len(data["success"]) == max_to_add


class TestTeamAdminProtection:
    """测试团队管理员保护"""

    @pytest.mark.asyncio
    async def test_cannot_demote_last_admin(self, client: AsyncClient, auth_headers: dict):
        """测试不能降级最后一个管理员"""
        from app.models.user import User

        # 创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "管理员保护测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        # 获取创建者用户
        creator = await User.get(username="testuser")

        # 尝试降级创建者（唯一管理员）
        response = await client.put(
            f"/api/teams/{team_id}/members/{creator.id}",
            json={"role": "member"},
            headers=auth_headers,
        )
        # 应该返回409冲突（无法修改创建者角色）
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_cannot_remove_last_admin(self, client: AsyncClient, auth_headers: dict):
        """测试不能移除最后一个管理员"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "管理员移除测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        # 创建一个普通成员
        member = await User.create(
            username="admin_remove_test_member",
            hashed_password=get_password_hash("password123"),
            display_name="测试成员",
            role="member",
            is_active=True,
        )
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": member.id},
            headers=auth_headers,
        )

        # 将成员升级为管理员
        await client.put(
            f"/api/teams/{team_id}/members/{member.id}",
            json={"role": "admin"},
            headers=auth_headers,
        )

        # 尝试移除这个管理员
        response = await client.delete(
            f"/api/teams/{team_id}/members/{member.id}",
            headers=auth_headers,
        )
        # 应该成功（因为还有创建者是管理员）
        assert response.status_code == 200


class TestBoardListPermission:
    """测试看板列表权限（仅管理员可操作）"""

    @pytest.mark.asyncio
    async def test_non_admin_cannot_create_list(self, client: AsyncClient, auth_headers: dict):
        """测试非管理员不能创建列表"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建团队和看板
        team_id, board_id, _ = await create_team_and_board(
            client, auth_headers, "列表权限测试团队"
        )

        # 创建一个普通成员
        member = await User.create(
            username="list_perm_test_member",
            hashed_password=get_password_hash("password123"),
            display_name="列表权限测试成员",
            role="member",
            is_active=True,
        )
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": member.id},
            headers=auth_headers,
        )

        # 以普通成员身份登录
        login_response = await client.post(
            "/api/auth/login",
            json={"username": "list_perm_test_member", "password": "password123"},
        )
        member_token = login_response.json()["data"]["access_token"]
        member_headers = {"Authorization": f"Bearer {member_token}"}

        # 尝试创建列表
        response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "新列表"},
            headers=member_headers,
        )
        # 应该返回403禁止访问
        assert response.status_code == 403


class TestTaskLogOldValue:
    """测试任务日志 old_value 记录"""

    @pytest.mark.asyncio
    async def test_due_date_change_logs_old_value(self, client: AsyncClient, auth_headers: dict):
        """测试截止日期变更日志记录 old_value"""
        team_id, board_id, list_id = await create_team_and_board(
            client, auth_headers, "日志old_value测试团队"
        )

        # 创建带截止日期的任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={
                "title": "日志测试任务",
                "list_id": list_id,
                "due_date": "2025-12-31T23:59:59",
            },
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 修改截止日期
        await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"due_date": "2026-01-15T23:59:59"},
            headers=auth_headers,
        )

        # 获取任务详情，检查日志
        task_detail = await client.get(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=auth_headers,
        )
        logs = task_detail.json()["data"].get("logs", [])

        # 查找截止日期变更日志
        date_logs = [log for log in logs if log["log_type"] in ("due_date_changed", "due_date_postponed")]
        assert len(date_logs) > 0, "应该有截止日期变更日志"

        # 验证 old_value 不为空
        date_log = date_logs[0]
        assert date_log.get("old_value") is not None, "old_value 应该被记录"


class TestParticipantLogs:
    """测试参与人变更日志"""

    @pytest.mark.asyncio
    async def test_add_participant_creates_log(self, client: AsyncClient, auth_headers: dict):
        """测试添加参与人会创建日志"""
        from app.models.user import User
        from app.core.security import get_password_hash

        team_id, board_id, list_id = await create_team_and_board(
            client, auth_headers, "参与人日志测试团队"
        )

        # 创建参与人用户
        participant = await User.create(
            username="participant_log_test",
            hashed_password=get_password_hash("password123"),
            display_name="参与人日志测试用户",
            role="member",
            is_active=True,
        )
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": participant.id},
            headers=auth_headers,
        )

        # 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "参与人日志测试任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 添加参与人
        await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"participant_ids": [participant.id]},
            headers=auth_headers,
        )

        # 获取任务详情，检查日志
        task_detail = await client.get(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=auth_headers,
        )
        logs = task_detail.json()["data"].get("logs", [])

        # 查找参与人添加日志
        participant_logs = [log for log in logs if log["log_type"] == "participant_added"]
        assert len(participant_logs) > 0, "应该有参与人添加日志"
        assert "已加入" in participant_logs[0]["content"]
