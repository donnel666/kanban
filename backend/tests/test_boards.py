"""看板管理API测试"""

import pytest
from httpx import AsyncClient


class TestCreateBoard:
    """创建看板测试"""

    @pytest.mark.asyncio
    async def test_create_board_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功创建看板"""
        # 先创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "看板测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        # 创建看板
        response = await client.post(
            "/api/boards",
            json={
                "name": "测试看板",
                "description": "看板描述",
                "team_id": team_id,
            },
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert data["data"]["name"] == "测试看板"
        assert data["data"]["description"] == "看板描述"
        assert data["data"]["team_id"] == team_id

    @pytest.mark.asyncio
    async def test_create_board_without_description(self, client: AsyncClient, auth_headers: dict):
        """测试创建无描述的看板"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "无描述看板团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        response = await client.post(
            "/api/boards",
            json={"name": "无描述看板", "team_id": team_id},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["description"] is None

    @pytest.mark.asyncio
    async def test_create_board_nonexistent_team(self, client: AsyncClient, auth_headers: dict):
        """测试在不存在的团队创建看板"""
        response = await client.post(
            "/api/boards",
            json={"name": "测试看板", "team_id": 99999},
            headers=auth_headers,
        )
        assert response.status_code == 404
        assert "团队不存在" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_create_board_not_team_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非团队成员创建看板"""
        # auth_headers用户创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "权限测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        # admin_headers用户（非成员）尝试创建看板
        response = await client.post(
            "/api/boards",
            json={"name": "非法看板", "team_id": team_id},
            headers=admin_headers,
        )
        assert response.status_code == 403

    @pytest.mark.asyncio
    async def test_create_board_unauthorized(self, client: AsyncClient, db):
        """测试未认证创建看板"""
        response = await client.post(
            "/api/boards",
            json={"name": "测试看板", "team_id": 1},
        )
        assert response.status_code == 401

    @pytest.mark.asyncio
    async def test_create_board_empty_name(self, client: AsyncClient, auth_headers: dict):
        """测试空名称创建看板"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "空名称测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        response = await client.post(
            "/api/boards",
            json={"name": "", "team_id": team_id},
            headers=auth_headers,
        )
        assert response.status_code == 422


class TestGetBoards:
    """获取看板列表测试"""

    @pytest.mark.asyncio
    async def test_get_boards_success(self, client: AsyncClient, auth_headers: dict):
        """测试获取看板列表"""
        # 创建团队和看板
        team_response = await client.post(
            "/api/teams",
            json={"name": "列表测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        await client.post(
            "/api/boards",
            json={"name": "看板1", "team_id": team_id},
            headers=auth_headers,
        )
        await client.post(
            "/api/boards",
            json={"name": "看板2", "team_id": team_id},
            headers=auth_headers,
        )

        # 获取列表
        response = await client.get("/api/boards", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == 0
        assert len(data["data"]) >= 2

    @pytest.mark.asyncio
    async def test_get_boards_by_team(self, client: AsyncClient, auth_headers: dict):
        """测试按团队筛选看板"""
        # 创建两个团队
        team1 = await client.post(
            "/api/teams",
            json={"name": "团队1"},
            headers=auth_headers,
        )
        team1_id = team1.json()["data"]["id"]

        team2 = await client.post(
            "/api/teams",
            json={"name": "团队2"},
            headers=auth_headers,
        )
        team2_id = team2.json()["data"]["id"]

        # 各创建一个看板
        await client.post(
            "/api/boards",
            json={"name": "团队1看板", "team_id": team1_id},
            headers=auth_headers,
        )
        await client.post(
            "/api/boards",
            json={"name": "团队2看板", "team_id": team2_id},
            headers=auth_headers,
        )

        # 按团队1筛选
        response = await client.get(
            f"/api/boards?team_id={team1_id}",
            headers=auth_headers,
        )
        assert response.status_code == 200
        boards = response.json()["data"]
        assert all(b["team_id"] == team1_id for b in boards)

    @pytest.mark.asyncio
    async def test_get_boards_unauthorized_team(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试获取无权限团队的看板"""
        # auth_headers创建团队
        team_response = await client.post(
            "/api/teams",
            json={"name": "私有团队看板"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        # admin_headers尝试获取该团队的看板
        response = await client.get(
            f"/api/boards?team_id={team_id}",
            headers=admin_headers,
        )
        assert response.status_code == 403


class TestGetBoardDetail:
    """获取看板详情测试"""

    @pytest.mark.asyncio
    async def test_get_board_detail_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功获取看板详情"""
        # 创建团队和看板
        team_response = await client.post(
            "/api/teams",
            json={"name": "详情测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "详情测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 获取详情
        response = await client.get(f"/api/boards/{board_id}", headers=auth_headers)
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["name"] == "详情测试看板"
        assert "creator" in data["data"]

    @pytest.mark.asyncio
    async def test_get_board_detail_not_found(self, client: AsyncClient, auth_headers: dict):
        """测试获取不存在的看板"""
        response = await client.get("/api/boards/99999", headers=auth_headers)
        assert response.status_code == 404

    @pytest.mark.asyncio
    async def test_get_board_detail_not_member(self, client: AsyncClient, auth_headers: dict, admin_headers: dict):
        """测试非成员获取看板详情"""
        # auth_headers创建
        team_response = await client.post(
            "/api/teams",
            json={"name": "权限测试详情团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "权限测试详情看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # admin_headers尝试获取
        response = await client.get(f"/api/boards/{board_id}", headers=admin_headers)
        assert response.status_code == 403


class TestUpdateBoard:
    """更新看板测试"""

    @pytest.mark.asyncio
    async def test_update_board_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功更新看板"""
        # 创建
        team_response = await client.post(
            "/api/teams",
            json={"name": "更新测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "原名称", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 更新
        response = await client.put(
            f"/api/boards/{board_id}",
            json={"name": "新名称", "description": "新描述"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["name"] == "新名称"
        assert data["data"]["description"] == "新描述"

    @pytest.mark.asyncio
    async def test_update_board_partial(self, client: AsyncClient, auth_headers: dict):
        """测试部分更新看板"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "部分更新团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "原看板", "description": "原描述", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 只更新名称
        response = await client.put(
            f"/api/boards/{board_id}",
            json={"name": "新名称"},
            headers=auth_headers,
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_update_board_not_admin(self, client: AsyncClient, auth_headers: dict):
        """测试非管理员更新看板（普通成员）"""
        from app.models.user import User
        from app.core.security import get_password_hash

        # 创建普通成员
        member = await User.create(
            username="boardmember",
            hashed_password=get_password_hash("password"),
            display_name="普通成员",
            role="member",
            is_active=True,
        )

        # 创建团队和看板
        team_response = await client.post(
            "/api/teams",
            json={"name": "成员更新测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "成员更新测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 添加普通成员
        await client.post(
            f"/api/teams/{team_id}/members",
            json={"user_id": member.id},
            headers=auth_headers,
        )

        # 普通成员登录
        login_response = await client.post(
            "/api/auth/login",
            json={"username": "boardmember", "password": "password"},
        )
        member_token = login_response.json()["data"]["access_token"]
        member_headers = {"Authorization": f"Bearer {member_token}"}

        # 普通成员尝试更新看板
        response = await client.put(
            f"/api/boards/{board_id}",
            json={"name": "非法修改"},
            headers=member_headers,
        )
        assert response.status_code == 403


class TestDeleteBoard:
    """删除看板测试"""

    @pytest.mark.asyncio
    async def test_delete_board_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功删除看板"""
        # 创建
        team_response = await client.post(
            "/api/teams",
            json={"name": "删除测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "待删除看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 删除
        response = await client.delete(f"/api/boards/{board_id}", headers=auth_headers)
        assert response.status_code == 200

        # 确认已删除
        get_response = await client.get(f"/api/boards/{board_id}", headers=auth_headers)
        assert get_response.status_code == 404

    @pytest.mark.asyncio
    async def test_delete_board_not_found(self, client: AsyncClient, auth_headers: dict):
        """测试删除不存在的看板"""
        response = await client.delete("/api/boards/99999", headers=auth_headers)
        assert response.status_code == 404


class TestBoardLists:
    """看板列表管理测试"""

    @pytest.mark.asyncio
    async def test_create_list_success(self, client: AsyncClient, auth_headers: dict):
        """测试成功创建列表"""
        # 创建团队和看板
        team_response = await client.post(
            "/api/teams",
            json={"name": "列表创建测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "列表创建测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 创建列表
        response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "待办"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["data"]["name"] == "待办"
        assert data["data"]["position"] == 1

    @pytest.mark.asyncio
    async def test_create_multiple_lists(self, client: AsyncClient, auth_headers: dict):
        """测试创建多个列表（position递增）"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "多列表测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "多列表测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 创建多个列表
        list1 = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "列表1"},
            headers=auth_headers,
        )
        list2 = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "列表2"},
            headers=auth_headers,
        )
        list3 = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "列表3"},
            headers=auth_headers,
        )

        assert list1.json()["data"]["position"] == 1
        assert list2.json()["data"]["position"] == 2
        assert list3.json()["data"]["position"] == 3

    @pytest.mark.asyncio
    async def test_get_board_lists(self, client: AsyncClient, auth_headers: dict):
        """测试获取看板的所有列表"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "获取列表测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "获取列表测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 创建列表
        await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "待办"},
            headers=auth_headers,
        )
        await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "进行中"},
            headers=auth_headers,
        )

        # 获取列表
        response = await client.get(f"/api/boards/{board_id}/lists", headers=auth_headers)
        assert response.status_code == 200
        lists = response.json()["data"]
        assert len(lists) == 2
        assert lists[0]["name"] == "待办"
        assert lists[1]["name"] == "进行中"

    @pytest.mark.asyncio
    async def test_update_list(self, client: AsyncClient, auth_headers: dict):
        """测试更新列表"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "更新列表测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "更新列表测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        list_response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "原名称"},
            headers=auth_headers,
        )
        list_id = list_response.json()["data"]["id"]

        # 更新
        response = await client.put(
            f"/api/boards/{board_id}/lists/{list_id}",
            json={"name": "新名称"},
            headers=auth_headers,
        )
        assert response.status_code == 200
        assert response.json()["data"]["name"] == "新名称"

    @pytest.mark.asyncio
    async def test_delete_list(self, client: AsyncClient, auth_headers: dict):
        """测试删除列表"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "删除列表测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "删除列表测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        list_response = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "待删除"},
            headers=auth_headers,
        )
        list_id = list_response.json()["data"]["id"]

        # 删除
        response = await client.delete(
            f"/api/boards/{board_id}/lists/{list_id}",
            headers=auth_headers,
        )
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_reorder_lists(self, client: AsyncClient, auth_headers: dict):
        """测试重新排序列表"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "排序列表测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "排序列表测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 创建列表
        list1 = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "列表1"},
            headers=auth_headers,
        )
        list2 = await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "列表2"},
            headers=auth_headers,
        )
        list1_id = list1.json()["data"]["id"]
        list2_id = list2.json()["data"]["id"]

        # 重新排序（BoardListReorderItem只有id和position）
        response = await client.put(
            f"/api/boards/{board_id}/lists/reorder",
            json={
                "items": [
                    {"id": list1_id, "position": 2},
                    {"id": list2_id, "position": 1},
                ]
            },
            headers=auth_headers,
        )
        assert response.status_code == 200
        lists = response.json()["data"]
        # 返回按position排序，所以list2应该在前面
        assert lists[0]["id"] == list2_id
        assert lists[1]["id"] == list1_id

    @pytest.mark.asyncio
    async def test_reorder_lists_invalid_id(self, client: AsyncClient, auth_headers: dict):
        """测试排序时使用不属于该看板的列表ID"""
        team_response = await client.post(
            "/api/teams",
            json={"name": "非法排序测试团队"},
            headers=auth_headers,
        )
        team_id = team_response.json()["data"]["id"]

        board_response = await client.post(
            "/api/boards",
            json={"name": "非法排序测试看板", "team_id": team_id},
            headers=auth_headers,
        )
        board_id = board_response.json()["data"]["id"]

        # 先创建一个有效列表，否则items为空会触发422
        await client.post(
            f"/api/boards/{board_id}/lists",
            json={"name": "有效列表"},
            headers=auth_headers,
        )

        # 尝试用不存在的ID排序
        response = await client.put(
            f"/api/boards/{board_id}/lists/reorder",
            json={"items": [{"id": 99999, "position": 1}]},
            headers=auth_headers,
        )
        assert response.status_code == 400
