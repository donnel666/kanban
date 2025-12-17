"""回收站功能测试"""

import pytest
from httpx import AsyncClient

from app.models.board import Board, BoardList
from app.models.task import Task
from app.models.team import Team, TeamMember
from app.models.trash import TrashItem, TrashType
from app.models.user import User
from app.core.security import get_password_hash


@pytest.fixture
async def team_admin_setup(client: AsyncClient):
    """创建团队管理员和团队"""
    user = await User.create(
        username="teamadmin",
        hashed_password=get_password_hash("password123"),
        display_name="团队管理员",
        role="member",
        is_active=True,
    )
    team = await Team.create(name="测试团队", creator=user)
    await TeamMember.create(team=team, user=user, role="admin")

    response = await client.post(
        "/api/auth/login",
        json={"username": "teamadmin", "password": "password123"},
    )
    token = response.json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    return {"user": user, "team": team, "headers": headers}


@pytest.fixture
async def board_with_tasks(team_admin_setup):
    """创建带任务的看板"""
    setup = team_admin_setup
    board = await Board.create(
        name="测试看板",
        team=setup["team"],
        creator=setup["user"],
    )
    board_list = await BoardList.create(name="待办", board=board, position=0)
    task = await Task.create(
        title="测试任务",
        list=board_list,
        board=board,
        position=0,
        creator=setup["user"],
    )
    return {**setup, "board": board, "board_list": board_list, "task": task}


class TestTrashAPI:
    """回收站 API 测试"""

    @pytest.mark.asyncio
    async def test_get_trash_items_empty(self, client: AsyncClient, team_admin_setup):
        """测试获取空回收站"""
        setup = team_admin_setup
        response = await client.get(
            f"/api/teams/{setup['team'].id}/trash",
            headers=setup["headers"],
        )
        assert response.status_code == 200
        assert response.json()["data"] == []

    @pytest.mark.asyncio
    async def test_delete_task_moves_to_trash(self, client: AsyncClient, board_with_tasks):
        """测试删除任务移入回收站"""
        setup = board_with_tasks
        task_id = setup["task"].id
        board_id = setup["board"].id

        # 删除任务
        response = await client.delete(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=setup["headers"],
        )
        assert response.status_code == 200

        # 检查回收站
        response = await client.get(
            f"/api/teams/{setup['team'].id}/trash",
            headers=setup["headers"],
        )
        assert response.status_code == 200
        items = response.json()["data"]
        assert len(items) == 1
        assert items[0]["item_type"] == "task"
        assert items[0]["item_data"]["title"] == "测试任务"

    @pytest.mark.asyncio
    async def test_restore_task(self, client: AsyncClient, board_with_tasks):
        """测试恢复任务"""
        setup = board_with_tasks
        task_id = setup["task"].id
        board_id = setup["board"].id

        # 删除任务
        await client.delete(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=setup["headers"],
        )

        # 获取回收站项目
        response = await client.get(
            f"/api/teams/{setup['team'].id}/trash",
            headers=setup["headers"],
        )
        trash_item_id = response.json()["data"][0]["id"]

        # 恢复任务
        response = await client.post(
            f"/api/teams/{setup['team'].id}/trash/{trash_item_id}/restore",
            headers=setup["headers"],
        )
        assert response.status_code == 200

        # 检查回收站为空
        response = await client.get(
            f"/api/teams/{setup['team'].id}/trash",
            headers=setup["headers"],
        )
        assert response.json()["data"] == []

    @pytest.mark.asyncio
    async def test_delete_permanently(self, client: AsyncClient, board_with_tasks):
        """测试永久删除"""
        setup = board_with_tasks
        task_id = setup["task"].id
        board_id = setup["board"].id

        # 删除任务
        await client.delete(
            f"/api/boards/{board_id}/tasks/{task_id}",
            headers=setup["headers"],
        )

        # 获取回收站项目
        response = await client.get(
            f"/api/teams/{setup['team'].id}/trash",
            headers=setup["headers"],
        )
        trash_item_id = response.json()["data"][0]["id"]

        # 永久删除
        response = await client.delete(
            f"/api/teams/{setup['team'].id}/trash/{trash_item_id}",
            headers=setup["headers"],
        )
        assert response.status_code == 200

        # 检查回收站为空
        response = await client.get(
            f"/api/teams/{setup['team'].id}/trash",
            headers=setup["headers"],
        )
        assert response.json()["data"] == []


class TestTrashService:
    """回收站服务测试"""

    @pytest.mark.asyncio
    async def test_serialize_task_for_trash(self, db, board_with_tasks):
        """测试任务序列化"""
        from app.services.trash import serialize_task_for_trash

        setup = board_with_tasks
        data = await serialize_task_for_trash(setup["task"])

        assert data["title"] == "测试任务"
        assert "items" in data
        assert "comments" in data
        assert "images" in data

    @pytest.mark.asyncio
    async def test_restore_list_with_tasks(self, db, board_with_tasks):
        """测试恢复列表及其任务"""
        from app.services.trash import trash_service
        from app.services.board import board_list_service

        setup = board_with_tasks
        board_list = setup["board_list"]

        # 删除列表
        await board_list_service.delete_board_list(board_list, operator=setup["user"])

        # 检查回收站
        items = await trash_service.get_trash_items(setup["team"].id)
        assert len(items) == 1
        assert items[0].item_type == TrashType.LIST

        # 恢复列表
        await trash_service.restore_item(items[0].id, setup["team"].id, setup["user"])

        # 检查列表已恢复
        restored_list = await BoardList.filter(board_id=setup["board"].id).first()
        assert restored_list is not None

    @pytest.mark.asyncio
    async def test_blob_reference_counting(self, db, board_with_tasks):
        """测试 blob 引用计数：删除到回收站时保留，永久删除时释放"""
        from app.services.task import task_service
        from app.services.trash import trash_service
        from app.models.task import FileBlob, TaskImage

        setup = board_with_tasks
        task = setup["task"]

        # 创建一个图片（模拟上传）
        content = b"fake image content"
        from hashlib import sha256
        sha256_hash = sha256(content).hexdigest()

        # 创建 blob
        blob = await FileBlob.create(
            sha256=sha256_hash,
            content_type="image/png",
            data=content,
            size=len(content),
            ref_count=1,
        )

        # 关联到任务
        await TaskImage.create(
            task=task,
            filename="test.png",
            content_type="image/png",
            blob=blob,
            size=len(content),
        )

        # 删除任务到回收站
        await task_service.delete_task(task.id, setup["board"].id, setup["user"])

        # blob 应该仍然存在（删除到回收站时不释放引用）
        blob_exists = await FileBlob.filter(id=blob.id).exists()
        assert blob_exists, "Blob 在删除到回收站时应该保留"

        # 永久删除
        trash_items = await trash_service.get_trash_items(setup["team"].id)
        assert len(trash_items) == 1
        await trash_service.delete_permanently(trash_items[0].id, setup["team"].id)

        # 永久删除后 blob 应该被释放
        blob_exists = await FileBlob.filter(id=blob.id).exists()
        assert not blob_exists, "Blob 在永久删除后应该被释放"

    @pytest.mark.asyncio
    async def test_image_id_remapping(self, db, board_with_tasks):
        """测试恢复任务时图片 ID 的重新映射"""
        from app.services.task import task_service
        from app.services.trash import trash_service, serialize_task_for_trash
        from app.models.task import FileBlob, TaskImage, Task

        setup = board_with_tasks
        task = setup["task"]

        # 创建图片
        blob = await FileBlob.create(
            sha256="test_hash_123",
            content_type="image/png",
            data=b"test",
            size=4,
            ref_count=1,
        )
        image = await TaskImage.create(
            task=task,
            filename="test.png",
            content_type="image/png",
            blob=blob,
            size=4,
        )
        old_image_id = image.id

        # 更新任务描述，包含图片引用
        task.description = f"这是一张图片：![图片](/api/task-images/{old_image_id})"
        await task.save()

        # 删除任务
        await task_service.delete_task(task.id, setup["board"].id, setup["user"])

        # 恢复任务
        trash_items = await trash_service.get_trash_items(setup["team"].id)
        await trash_service.restore_item(trash_items[0].id, setup["team"].id, setup["user"])

        # 检查恢复后的任务
        restored_task = await Task.filter(title="测试任务").first()
        assert restored_task is not None

        # 检查图片 ID 已更新
        restored_images = await TaskImage.filter(task_id=restored_task.id).all()
        assert len(restored_images) == 1
        new_image_id = restored_images[0].id

        # 新 ID 应该与旧 ID 不同
        assert new_image_id != old_image_id

        # 描述中的图片链接应该更新
        assert f"/api/task-images/{new_image_id}" in restored_task.description
        assert f"/api/task-images/{old_image_id}" not in restored_task.description or "?invalid=1" in restored_task.description

    @pytest.mark.asyncio
    async def test_cascade_delete_board(self, db, board_with_tasks):
        """测试级联删除看板（看板 → 列表 → 任务）"""
        from app.services.board import board_service
        from app.services.trash import trash_service

        setup = board_with_tasks
        board = setup["board"]

        # 删除看板
        await board_service.delete_board(board.id, setup["user"])

        # 检查回收站
        trash_items = await trash_service.get_trash_items(setup["team"].id)
        assert len(trash_items) == 1
        assert trash_items[0].item_type == TrashType.BOARD

        # 检查看板数据包含列表和任务
        board_data = trash_items[0].item_data
        assert "lists" in board_data
        assert len(board_data["lists"]) == 1
        assert len(board_data["lists"][0]["tasks"]) == 1

    @pytest.mark.asyncio
    async def test_permission_restoration(self, db, board_with_tasks):
        """测试恢复时权限的正确设置"""
        from app.services.task import task_service
        from app.services.trash import trash_service
        from app.services.permission import permission_service
        from app.models.task import Task

        setup = board_with_tasks
        task = setup["task"]
        user = setup["user"]

        # 删除任务
        await task_service.delete_task(task.id, setup["board"].id, user)

        # 恢复任务
        trash_items = await trash_service.get_trash_items(setup["team"].id)
        await trash_service.restore_item(trash_items[0].id, setup["team"].id, user)

        # 检查权限
        restored_task = await Task.filter(title="测试任务").first()
        assert restored_task is not None

        # 检查用户是否是任务的所有者
        is_owner = await permission_service.is_resource_owner(user.id, "task", restored_task.id)
        assert is_owner, "恢复后用户应该是任务的所有者"

    @pytest.mark.asyncio
    async def test_team_isolation(self, db, client: AsyncClient, team_admin_setup):
        """测试团队隔离 - Team A 不能访问 Team B 的回收站"""
        # 创建 Team A
        setup_a = team_admin_setup
        
        # 创建 Team B 和用户
        user_b = await User.create(
            username="teamb_admin",
            hashed_password=get_password_hash("password123"),
            display_name="Team B 管理员",
            role="member",
            is_active=True,
        )
        team_b = await Team.create(name="Team B", creator=user_b)
        await TeamMember.create(team=team_b, user=user_b, role="admin")

        # Team B 创建看板
        board_b = await Board.create(
            name="Team B 看板",
            team=team_b,
            creator=user_b,
        )

        # 删除 Team B 的看板到回收站
        from app.services.board import board_service
        await board_service.delete_board(board_b.id, user_b)

        # Team A 尝试访问 Team B 的回收站项目
        from app.services.trash import trash_service
        items_b = await trash_service.get_trash_items(team_b.id)
        assert len(items_b) == 1

        # Team A 不应该能看到 Team B 的回收站项目
        items_a = await trash_service.get_trash_items(setup_a["team"].id)
        assert len(items_a) == 0, "Team A 不应该能看到 Team B 的回收站项目"
