"""任务管理API测试"""

import pytest
from httpx import AsyncClient


async def create_board_with_list(client: AsyncClient, auth_headers: dict):
    """辅助函数：创建团队、看板和列表"""
    team_response = await client.post(
        "/api/teams",
        json={"name": f"任务测试团队{id(auth_headers)}"},
        headers=auth_headers,
    )
    team_id = team_response.json()["data"]["id"]

    board_response = await client.post(
        "/api/boards",
        json={"name": "任务测试看板", "team_id": team_id},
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


class TestCreateTask:
    """创建任务测试"""

    @pytest.mark.asyncio
    async def test_create_task_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功创建任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={
                "title": "测试任务",
                "description": "任务描述",
                "list_id": list_id,
                "priority": "medium",
            },
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["title"] == "测试任务"
        assert data["data"]["description"] == "任务描述"
        assert data["data"]["priority"] == "medium"
        assert data["data"]["list_id"] == list_id

    @pytest.mark.asyncio
    async def test_create_task_minimal(self, client: AsyncClient, auth_headers: dict):
        """测试最小参数创建任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "简单任务", "list_id": list_id},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["title"] == "简单任务"
        assert data["priority"] == "none"
        assert data["assignee_id"] is None

    @pytest.mark.asyncio
    async def test_create_task_with_assignee(self, client: AsyncClient, auth_headers: dict):
        """测试创建带负责人的任务"""
        from app.models.user import User

        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)
        
        # 获取当前用户ID
        user = await User.get(username="testuser")

        response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={
                "title": "有负责人的任务",
                "list_id": list_id,
                "assignee_id": user.id,
            },
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["assignee_id"] == user.id

    @pytest.mark.asyncio
    async def test_create_task_with_due_date(self, client: AsyncClient, auth_headers: dict):
        """测试创建带截止日期的任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={
                "title": "有截止日期的任务",
                "list_id": list_id,
                "due_date": "2025-12-31T23:59:59",
            },
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["due_date"] is not None

    @pytest.mark.asyncio
    async def test_original_due_date_preserved_after_postpone(self, client: AsyncClient, auth_headers: dict):
        """测试延期后original_due_date保持不变"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建带截止日期的任务
        original_due = "2025-12-31T23:59:59"
        create_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={
                "title": "测试延期任务",
                "list_id": list_id,
                "due_date": original_due,
            },
            headers=auth_headers,
        )
        assert create_response.status_code == 200
        task_data = create_response.json()["data"]
        task_id = task_data["id"]
        
        # 验证创建时original_due_date已设置
        assert task_data["original_due_date"] is not None
        assert task_data["original_due_date"].startswith("2025-12-31")
        
        # 延期3天
        new_due = "2026-01-03T23:59:59"
        update_response = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"due_date": new_due},
            headers=auth_headers,
        )
        assert update_response.status_code == 200
        updated_data = update_response.json()["data"]
        
        # 验证due_date已更新但original_due_date保持不变
        assert updated_data["due_date"].startswith("2026-01-03")
        assert updated_data["original_due_date"].startswith("2025-12-31")

    @pytest.mark.asyncio
    async def test_create_task_with_participants(self, client: AsyncClient, auth_headers: dict):
        """测试创建带参与人的任务"""
        from app.models.user import User
        from app.core.security import get_password_hash

        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)
        
        # 创建额外用户并添加到团队
        user2 = await User.create(
            username="participant1",
            hashed_password=get_password_hash("password123"),
            display_name="参与人1",
            role="member",
            is_active=True,
        )
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": user2.id},
            headers=auth_headers,
        )

        # 获取当前用户作为负责人
        creator = await User.get(username="testuser")

        response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={
                "title": "带参与人的任务",
                "list_id": list_id,
                "assignee_id": creator.id,
                "participant_ids": [user2.id, creator.id],  # 包含负责人，应被过滤
            },
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["title"] == "带参与人的任务"
        # 参与人不应包含负责人
        participant_ids = [p["id"] for p in data.get("participants", [])]
        assert user2.id in participant_ids
        assert creator.id not in participant_ids

    @pytest.mark.asyncio
    async def test_create_task_invalid_list(self, client: AsyncClient, auth_headers: dict):
        """测试使用无效列表ID创建任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "测试任务", "list_id": 99999},
            headers=auth_headers,
        )
        assert response.status_code == 400

    @pytest.mark.asyncio
    async def test_create_task_invalid_assignee(self, client: AsyncClient, auth_headers: dict):
        """测试分配非团队成员作为负责人"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={
                "title": "测试任务",
                "list_id": list_id,
                "assignee_id": 99999,
            },
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "团队成员" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_create_task_empty_title(self, client: AsyncClient, auth_headers: dict):
        """测试空标题创建任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "", "list_id": list_id},
            headers=auth_headers,
        )
        assert response.status_code == 422


class TestGetTasks:
    """获取任务列表测试"""

    @pytest.mark.asyncio
    async def test_get_tasks_success(self, client: AsyncClient, auth_headers: dict):
        """测试获取任务列表"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建任务
        await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "任务1", "list_id": list_id},
            headers=auth_headers,
        )
        await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "任务2", "list_id": list_id},
            headers=auth_headers,
        )

        # 获取列表
        response = await client.get(f"/api/boards/{board_id}/tasks", headers=auth_headers)
        assert response.status_code == 200
        tasks = response.json()["data"]
        assert len(tasks) >= 2

    @pytest.mark.asyncio
    async def test_get_tasks_empty(self, client: AsyncClient, auth_headers: dict):
        """测试获取空任务列表"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.get(f"/api/boards/{board_id}/tasks", headers=auth_headers)
        assert response.status_code == 200
        assert response.json()["data"] == []


class TestGetTaskDetail:
    """获取任务详情测试"""

    @pytest.mark.asyncio
    async def test_get_task_detail_success(self, client: AsyncClient, auth_headers: dict):
        """测试获取任务详情"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "详情测试任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.get(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["title"] == "详情测试任务"
        assert "creator" in data
        assert "items" in data

    @pytest.mark.asyncio
    async def test_get_task_detail_not_found(self, client: AsyncClient, auth_headers: dict):
        """测试获取不存在的任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.get(
            f"/api/boards/{board_id}/tasks/99999",
            headers=auth_headers,
        )
        assert response.status_code == 404


class TestUpdateTask:
    """更新任务测试"""

    @pytest.mark.asyncio
    async def test_update_task_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功更新任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "原标题", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"title": "新标题", "description": "新描述"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["title"] == "新标题"
        assert data["description"] == "新描述"

    @pytest.mark.asyncio
    async def test_update_task_priority(self, client: AsyncClient, auth_headers: dict):
        """测试更新任务优先级"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "优先级任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"priority": "high"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["priority"] == "high"

    @pytest.mark.asyncio
    async def test_update_task_move_list(self, client: AsyncClient, auth_headers: dict):
        """测试移动任务到另一列表"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建第二个列表
        list2_response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "进行中"},
            headers=auth_headers,
        )
        list2_id = list2_response.json()["data"]["id"]

        # 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "移动任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 移动到新列表
        response = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"list_id": list2_id},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["list_id"] == list2_id

    @pytest.mark.asyncio
    async def test_update_task_clear_assignee(self, client: AsyncClient, auth_headers: dict):
        """测试清除任务负责人"""
        from app.models.user import User

        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)
        user = await User.get(username="testuser")

        # 创建有负责人的任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "清除负责人任务", "list_id": list_id, "assignee_id": user.id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 清除负责人
        response = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"assignee_id": 0},  # 0表示清除
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["assignee_id"] is None

    @pytest.mark.asyncio
    async def test_update_task_invalid_assignee(self, client: AsyncClient, auth_headers: dict):
        """测试更新任务时分配非团队成员作为负责人"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "测试任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"assignee_id": 99999},  # 不存在的用户
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "团队成员" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_update_task_participants(self, client: AsyncClient, auth_headers: dict):
        """测试更新任务参与人"""
        from app.models.user import User
        from app.core.security import get_password_hash

        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建额外用户并添加到团队
        user2 = await User.create(
            username="participant_update",
            hashed_password=get_password_hash("password123"),
            display_name="参与人更新",
            role="member",
            is_active=True,
        )
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": user2.id},
            headers=auth_headers,
        )

        # 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "更新参与人任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 更新参与人
        response = await client.put(
            f"/api/boards/{board_id}/tasks/{task_id}",
            json={"participant_ids": [user2.id]},
            headers=auth_headers,
        )
        assert response.status_code == 200
        participants = response.json()["data"].get("participants", [])
        participant_ids = [p["id"] for p in participants]
        assert user2.id in participant_ids


class TestDeleteTask:
    """删除任务测试"""

    @pytest.mark.asyncio
    async def test_delete_task_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功删除任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "待删除任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.delete(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=auth_headers,
        )
        assert response.status_code == 200

        # 确认已删除
        get_response = await client.get(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=auth_headers,
        )
        assert get_response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_task_not_found(self, client: AsyncClient, auth_headers: dict):
        """测试删除不存在的任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.delete(
            f"/api/boards/{board_id}/tasks/99999",
            headers=auth_headers,
        )
        assert response.status_code == 404


class TestReorderTasks:
    """任务排序测试"""

    @pytest.mark.asyncio
    async def test_reorder_tasks_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功排序任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建任务
        task1 = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "任务1", "list_id": list_id},
            headers=auth_headers,
        )
        task2 = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "任务2", "list_id": list_id},
            headers=auth_headers,
        )
        task1_id = task1.json()["data"]["id"]
        task2_id = task2.json()["data"]["id"]

        # 重新排序
        response = await client.put(
            f"/api/boards/{board_id}/tasks/reorder",
            json={
                "items": [
                    {"id": task2_id, "list_id": list_id, "position": 0},
                    {"id": task1_id, "list_id": list_id, "position": 1},
                ]
            },
            headers=auth_headers,
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_reorder_tasks_cross_list(self, client: AsyncClient, auth_headers: dict):
        """测试跨列表移动任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建第二个列表
        list2_response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "进行中"},
            headers=auth_headers,
        )
        list2_id = list2_response.json()["data"]["id"]

        # 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "跨列表任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 移动到新列表
        response = await client.put(
            f"/api/boards/{board_id}/tasks/reorder",
            json={"items": [{"id": task_id, "list_id": list2_id, "position": 0}]},
            headers=auth_headers,
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_reorder_tasks_invalid_task_id(self, client: AsyncClient, auth_headers: dict):
        """测试排序时使用无效任务ID"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        response = await client.put(
            f"/api/boards/{board_id}/tasks/reorder",
            json={"items": [{"id": 99999, "list_id": list_id, "position": 0}]},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "任务ID" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_reorder_tasks_invalid_list_id(self, client: AsyncClient, auth_headers: dict):
        """测试排序时使用无效列表ID"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "测试任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.put(
            f"/api/boards/{board_id}/tasks/reorder",
            json={"items": [{"id": task_id, "list_id": 99999, "position": 0}]},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "列表ID" in response.json()["detail"]


class TestTaskItems:
    """子任务测试"""

    @pytest.mark.asyncio
    async def test_create_task_item_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功创建子任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务1"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["title"] == "子任务1"
        assert data["completed"] is False

    @pytest.mark.asyncio
    async def test_update_task_item_complete(self, client: AsyncClient, auth_headers: dict):
        """测试标记子任务完成"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        item_response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "待完成子任务"},
            headers=auth_headers,
        )
        item_id = item_response.json()["data"]["id"]

        response = await client.put(
            f"/api/tasks/{task_id}/items/{item_id}",
            json={"completed": True},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["completed"] is True
        assert response.json()["data"]["completed_at"] is not None

    @pytest.mark.asyncio
    async def test_update_task_item_uncomplete(self, client: AsyncClient, auth_headers: dict):
        """测试取消子任务完成状态"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        item_response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务"},
            headers=auth_headers,
        )
        item_id = item_response.json()["data"]["id"]

        # 先标记完成
        await client.put(
            f"/api/tasks/{task_id}/items/{item_id}",
            json={"completed": True},
            headers=auth_headers,
        )

        # 取消完成
        response = await client.put(
            f"/api/tasks/{task_id}/items/{item_id}",
            json={"completed": False},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["completed"] is False
        assert response.json()["data"]["completed_at"] is None

    @pytest.mark.asyncio
    async def test_delete_task_item(self, client: AsyncClient, auth_headers: dict):
        """测试删除子任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        item_response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "待删除子任务"},
            headers=auth_headers,
        )
        item_id = item_response.json()["data"]["id"]

        response = await client.delete(
            f"/api/tasks/{task_id}/items/{item_id}",
            headers=auth_headers,
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_create_task_item_not_team_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非团队成员创建子任务被拒绝"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # admin_headers 对应的用户不是该团队成员
        response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务"},
            headers=admin_headers,
        )
        assert response.status_code == 403
        assert "无权限" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_update_task_item_not_team_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非团队成员更新子任务被拒绝"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        item_response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务"},
            headers=auth_headers,
        )
        item_id = item_response.json()["data"]["id"]

        response = await client.put(
            f"/api/tasks/{task_id}/items/{item_id}",
            json={"completed": True},
            headers=admin_headers,
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_batch_update_items_not_team_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非团队成员批量更新子任务被拒绝"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.put(
            f"/api/tasks/{task_id}/items/batch?completed=true",
            headers=admin_headers,
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_delete_task_item_not_team_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非团队成员删除子任务被拒绝"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        item_response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务"},
            headers=auth_headers,
        )
        item_id = item_response.json()["data"]["id"]

        response = await client.delete(
            f"/api/tasks/{task_id}/items/{item_id}",
            headers=admin_headers,
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_task_item_not_found(self, client: AsyncClient, auth_headers: dict):
        """测试更新/删除不存在的子任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        response = await client.put(
            f"/api/tasks/{task_id}/items/99999",
            json={"completed": True},
            headers=auth_headers,
        )
        assert response.status_code == 404

        response = await client.delete(
            f"/api/tasks/{task_id}/items/99999",
            headers=auth_headers,
        )
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_batch_update_items_complete(self, client: AsyncClient, auth_headers: dict):
        """测试批量完成子任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 创建多个子任务
        await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务1"},
            headers=auth_headers,
        )
        await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务2"},
            headers=auth_headers,
        )

        # 批量完成
        response = await client.put(
            f"/api/tasks/{task_id}/items/batch?completed=true",
            headers=auth_headers,
        )
        assert response.status_code == 200
        items = response.json()["data"]
        assert all(item["completed"] for item in items)

    @pytest.mark.asyncio
    async def test_batch_update_items_uncomplete(self, client: AsyncClient, auth_headers: dict):
        """测试批量取消完成子任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "父任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 创建并完成子任务
        item1 = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务1"},
            headers=auth_headers,
        )
        await client.put(
            f"/api/tasks/{task_id}/items/{item1.json()['data']['id']}",
            json={"completed": True},
            headers=auth_headers,
        )

        # 批量取消完成
        response = await client.put(
            f"/api/tasks/{task_id}/items/batch?completed=false",
            headers=auth_headers,
        )
        assert response.status_code == 200
        items = response.json()["data"]
        assert all(not item["completed"] for item in items)


class TestTaskCompletion:
    """任务完成状态测试"""

    @pytest.mark.asyncio
    async def test_task_auto_complete_when_all_items_done(self, client: AsyncClient, auth_headers: dict):
        """测试所有子任务完成时任务自动标记完成"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "自动完成任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 创建子任务
        item_response = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "唯一子任务"},
            headers=auth_headers,
        )
        item_id = item_response.json()["data"]["id"]

        # 完成子任务
        await client.put(
            f"/api/tasks/{task_id}/items/{item_id}",
            json={"completed": True},
            headers=auth_headers,
        )

        # 检查任务状态
        task_detail = await client.get(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=auth_headers,
        )
        assert task_detail.json()["data"]["completed_at"] is not None


class TestTaskItemReorder:
    """子任务排序测试"""

    @pytest.mark.asyncio
    async def test_reorder_task_items_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功排序子任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "排序测试任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 创建三个子任务
        item1_resp = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务1"},
            headers=auth_headers,
        )
        item1_id = item1_resp.json()["data"]["id"]

        item2_resp = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务2"},
            headers=auth_headers,
        )
        item2_id = item2_resp.json()["data"]["id"]

        item3_resp = await client.post(
            f"/api/tasks/{task_id}/items",
            json={"title": "子任务3"},
            headers=auth_headers,
        )
        item3_id = item3_resp.json()["data"]["id"]

        # 重新排序：3, 1, 2
        response = await client.put(
            f"/api/tasks/{task_id}/items/reorder",
            json={
                "items": [
                    {"id": item3_id, "position": 1},
                    {"id": item1_id, "position": 2},
                    {"id": item2_id, "position": 3},
                ]
            },
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0

        # 验证排序结果
        items = data["data"]
        assert len(items) == 3
        # 按 position 排序后，顺序应为：item3, item1, item2
        assert items[0]["id"] == item3_id
        assert items[1]["id"] == item1_id
        assert items[2]["id"] == item2_id

    @pytest.mark.asyncio
    async def test_reorder_task_items_invalid_item(self, client: AsyncClient, auth_headers: dict):
        """测试排序不属于任务的子任务"""
        team_id, board_id, list_id = await create_board_with_list(client, auth_headers)

        # 创建任务
        task_response = await client.post(
            f"/api/boards/{board_id}/tasks",
            json={"title": "测试任务", "list_id": list_id},
            headers=auth_headers,
        )
        task_id = task_response.json()["data"]["id"]

        # 尝试排序不存在的子任务
        response = await client.put(
            f"/api/tasks/{task_id}/items/reorder",
            json={"items": [{"id": 99999, "position": 1}]},
            headers=auth_headers,
        )
        assert response.status_code == 400
        assert "不属于此任务" in response.json().get("detail", "")

    @pytest.mark.asyncio
    async def test_reorder_task_items_task_not_found(self, client: AsyncClient, auth_headers: dict):
        """测试排序不存在的任务的子任务"""
        response = await client.put(
            "/api/tasks/99999/items/reorder",
            json={"items": [{"id": 1, "position": 1}]},
            headers=auth_headers,
        )
        assert response.status_code == 404
