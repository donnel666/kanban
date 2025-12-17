"""图片和附件API测试"""

import asyncio
import hashlib
import io
import pytest
from httpx import AsyncClient

from app.models.user import User
from app.models.team import Team, TeamMember
from app.models.board import Board, BoardList
from app.models.task import Task, TaskComment, FileBlob, TaskImage, Attachment
from app.core.security import get_password_hash, generate_signed_url_token


async def create_blob(content: bytes, content_type: str = "application/octet-stream") -> FileBlob:
    """创建FileBlob的辅助函数"""
    sha256 = hashlib.sha256(content).hexdigest()
    return await FileBlob.create(sha256=sha256, content_type=content_type, data=content, size=len(content))


@pytest.fixture
async def setup_task_with_comment(client: AsyncClient):
    """创建测试任务和评论"""
    # 创建用户
    user = await User.create(
        username="attachuser",
        hashed_password=get_password_hash("pass123"),
        display_name="附件测试用户",
        role="member",
        is_active=True,
    )
    
    # 登录
    response = await client.post(
        "/api/auth/login",
        json={"username": "attachuser", "password": "pass123"},
    )
    token = response.json()["data"]["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    
    # 创建团队
    team = await Team.create(name="测试团队", creator=user)
    await TeamMember.create(team=team, user=user, role="admin")
    
    # 创建看板
    board = await Board.create(name="测试看板", team=team, creator=user)
    board_list = await BoardList.create(name="待办", board=board, position=1)
    
    # 创建任务
    task = await Task.create(
        title="测试任务",
        description="任务描述",
        list=board_list,
        board=board,
        creator=user,
        position=1,
    )
    
    # 创建评论
    comment = await TaskComment.create(
        content="测试评论",
        task=task,
        user=user,
    )
    
    return {
        "user": user,
        "team": team,
        "board": board,
        "task": task,
        "comment": comment,
        "headers": headers,
    }


class TestTaskImages:
    """任务图片API测试"""

    @pytest.mark.asyncio
    async def test_upload_task_image(self, client: AsyncClient, setup_task_with_comment):
        """测试上传任务图片"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]
        
        # 创建测试图片
        image_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100  # 简单的PNG头部
        files = {"file": ("test.png", io.BytesIO(image_content), "image/png")}
        
        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )
        
        assert response.status_code == 200
        result = response.json()
        assert result["code"] == 0
        assert result["data"]["filename"] == "test.png"
        assert result["data"]["content_type"] == "image/png"
        assert result["data"]["task_id"] == task_id

    @pytest.mark.asyncio
    async def test_upload_task_image_concurrent_limit(self, client: AsyncClient, setup_task_with_comment, monkeypatch):
        """测试并发上传任务图片不会绕过数量限制"""
        from app.api import file_utils, images

        # 需要同时 patch file_utils 和 images 模块中的常量
        monkeypatch.setattr(file_utils, "MAX_IMAGES_PER_TASK", 1)
        monkeypatch.setattr(images, "MAX_IMAGES_PER_TASK", 1)

        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        image_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

        async def upload(filename: str):
            files = {"file": (filename, io.BytesIO(image_content), "image/png")}
            return await client.post(
                f"/api/tasks/{task_id}/images",
                headers=headers,
                files=files,
            )

        resp1, resp2 = await asyncio.gather(upload("a.png"), upload("b.png"))
        status_codes = sorted([resp1.status_code, resp2.status_code])
        assert status_codes == [200, 400]
        assert await TaskImage.filter(task_id=task_id).count() == 1

    @pytest.mark.asyncio
    async def test_upload_invalid_file_type(self, client: AsyncClient, setup_task_with_comment):
        """测试上传非图片文件"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]
        
        # 创建非图片文件
        files = {"file": ("test.txt", io.BytesIO(b"hello"), "text/plain")}
        
        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )
        
        assert response.status_code == 400
        assert "不支持的图片类型" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_get_task_image(self, client: AsyncClient, setup_task_with_comment):
        """测试获取任务图片"""
        data = setup_task_with_comment
        task = data["task"]
        user = data["user"]

        # 先创建图片
        image_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        blob = await create_blob(image_content)
        image = await TaskImage.create(
            task=task,
            filename="test.png",
            content_type="image/png",
            blob=blob,
            size=len(image_content),
        )

        # 生成签名 token
        token, _ = generate_signed_url_token("image", image.id, user.id)

        # 获取图片（使用签名 token）
        response = await client.get(f"/api/task-images/{image.id}?token={token}")

        assert response.status_code == 200
        assert response.headers["content-type"] == "image/png"
        assert response.content == image_content

    @pytest.mark.asyncio
    async def test_get_image_without_token(self, client: AsyncClient, setup_task_with_comment):
        """测试无 token 获取图片"""
        response = await client.get("/api/task-images/99999")

        assert response.status_code == 401
        assert "缺少访问令牌" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_get_nonexistent_image(self, client: AsyncClient, setup_task_with_comment):
        """测试获取不存在的图片"""
        data = setup_task_with_comment
        user = data["user"]
        token, _ = generate_signed_url_token("image", 99999, user.id)
        response = await client.get(f"/api/task-images/99999?token={token}")

        assert response.status_code == 404
        assert "图片不存在" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_delete_task_image(self, client: AsyncClient, setup_task_with_comment):
        """测试删除任务图片"""
        data = setup_task_with_comment
        task = data["task"]
        headers = data["headers"]

        # 先创建图片
        image_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        blob = await create_blob(image_content)
        image = await TaskImage.create(
            task=task,
            filename="test.png",
            content_type="image/png",
            blob=blob,
            size=len(image_content),
        )
        
        # 删除图片
        response = await client.delete(
            f"/api/task-images/{image.id}",
            headers=headers,
        )
        
        assert response.status_code == 200
        assert response.json()["code"] == 0
        
        # 验证图片已删除
        deleted_image = await TaskImage.get_or_none(id=image.id)
        assert deleted_image is None


class TestCommentAttachments:
    """评论附件API测试"""

    @pytest.mark.asyncio
    async def test_upload_comment_attachment(self, client: AsyncClient, setup_task_with_comment):
        """测试上传评论附件"""
        data = setup_task_with_comment
        comment_id = data["comment"].id
        headers = data["headers"]
        
        # 创建测试文件
        file_content = b"%PDF" + b" content here..."
        files = {"file": ("document.pdf", io.BytesIO(file_content), "application/pdf")}
        
        response = await client.post(
            f"/api/comments/{comment_id}/attachments",
            headers=headers,
            files=files,
        )
        
        assert response.status_code == 200
        result = response.json()
        assert result["code"] == 0
        assert result["data"]["filename"] == "document.pdf"
        assert result["data"]["content_type"] == "application/pdf"
        assert result["data"]["comment_id"] == comment_id

    @pytest.mark.asyncio
    async def test_upload_comment_attachment_concurrent_limit(
        self, client: AsyncClient, setup_task_with_comment, monkeypatch
    ):
        """测试并发上传评论附件不会绕过数量限制"""
        from app.api import file_utils, attachments

        # 需要同时 patch file_utils 和 attachments 模块中的常量
        monkeypatch.setattr(file_utils, "MAX_ATTACHMENTS_PER_COMMENT", 1)
        monkeypatch.setattr(attachments, "MAX_ATTACHMENTS_PER_COMMENT", 1)

        data = setup_task_with_comment
        comment_id = data["comment"].id
        headers = data["headers"]

        file_content = b"%PDF" + b" content here..."

        async def upload(filename: str):
            files = {"file": (filename, io.BytesIO(file_content), "application/pdf")}
            return await client.post(
                f"/api/comments/{comment_id}/attachments",
                headers=headers,
                files=files,
            )

        resp1, resp2 = await asyncio.gather(upload("a.pdf"), upload("b.pdf"))
        status_codes = sorted([resp1.status_code, resp2.status_code])
        assert status_codes == [200, 400]
        assert await Attachment.filter(comment_id=comment_id).count() == 1

    @pytest.mark.asyncio
    async def test_upload_image_attachment(self, client: AsyncClient, setup_task_with_comment):
        """测试上传图片作为附件"""
        data = setup_task_with_comment
        comment_id = data["comment"].id
        headers = data["headers"]
        
        # 创建图片文件
        image_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        files = {"file": ("photo.png", io.BytesIO(image_content), "image/png")}
        
        response = await client.post(
            f"/api/comments/{comment_id}/attachments",
            headers=headers,
            files=files,
        )
        
        assert response.status_code == 200
        result = response.json()
        assert result["data"]["content_type"] == "image/png"

    @pytest.mark.asyncio
    async def test_upload_invalid_attachment_type(self, client: AsyncClient, setup_task_with_comment):
        """测试上传不支持的文件类型"""
        data = setup_task_with_comment
        comment_id = data["comment"].id
        headers = data["headers"]
        
        # 创建不支持的文件类型
        files = {"file": ("script.exe", io.BytesIO(b"binary"), "application/x-msdownload")}
        
        response = await client.post(
            f"/api/comments/{comment_id}/attachments",
            headers=headers,
            files=files,
        )
        
        assert response.status_code == 400
        assert "不支持的文件类型" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_get_attachment(self, client: AsyncClient, setup_task_with_comment):
        """测试下载附件"""
        data = setup_task_with_comment
        comment = data["comment"]
        user = data["user"]

        # 先创建附件
        file_content = b"File content for download test"
        blob = await create_blob(file_content)
        attachment = await Attachment.create(
            comment=comment,
            filename="download.txt",
            content_type="text/plain",
            blob=blob,
            size=len(file_content),
        )

        # 生成签名 token
        token, _ = generate_signed_url_token("attachment", attachment.id, user.id)

        # 下载附件（使用签名 token）
        response = await client.get(f"/api/attachments/{attachment.id}?token={token}")

        assert response.status_code == 200
        assert "text/plain" in response.headers["content-type"]
        assert response.content == file_content
        assert 'attachment' in response.headers.get("content-disposition", "")

    @pytest.mark.asyncio
    async def test_get_attachment_without_token(self, client: AsyncClient, setup_task_with_comment):
        """测试无 token 下载附件"""
        response = await client.get("/api/attachments/99999")

        assert response.status_code == 401
        assert "缺少访问令牌" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_get_nonexistent_attachment(self, client: AsyncClient, setup_task_with_comment):
        """测试下载不存在的附件"""
        data = setup_task_with_comment
        user = data["user"]
        token, _ = generate_signed_url_token("attachment", 99999, user.id)
        response = await client.get(f"/api/attachments/99999?token={token}")

        assert response.status_code == 404
        assert "附件不存在" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_delete_attachment(self, client: AsyncClient, setup_task_with_comment):
        """测试删除附件"""
        data = setup_task_with_comment
        comment = data["comment"]
        headers = data["headers"]

        # 先创建附件
        file_content = b"File to delete"
        blob = await create_blob(file_content)
        attachment = await Attachment.create(
            comment=comment,
            filename="delete.txt",
            content_type="text/plain",
            blob=blob,
            size=len(file_content),
        )
        
        # 删除附件
        response = await client.delete(
            f"/api/attachments/{attachment.id}",
            headers=headers,
        )
        
        assert response.status_code == 200
        assert response.json()["code"] == 0
        
        # 验证附件已删除
        deleted_attachment = await Attachment.get_or_none(id=attachment.id)
        assert deleted_attachment is None


class TestCommentWithAttachments:
    """测试评论API返回附件信息"""

    @pytest.mark.asyncio
    async def test_get_comments_with_attachments(self, client: AsyncClient, setup_task_with_comment):
        """测试获取评论列表包含附件"""
        data = setup_task_with_comment
        task = data["task"]
        comment = data["comment"]
        headers = data["headers"]
        
        # 创建附件
        blob1 = await create_blob(b"image data")
        await Attachment.create(
            comment=comment,
            filename="attach1.png",
            content_type="image/png",
            blob=blob1,
            size=10,
        )
        blob2 = await create_blob(b"pdf data")
        await Attachment.create(
            comment=comment,
            filename="attach2.pdf",
            content_type="application/pdf",
            blob=blob2,
            size=8,
        )
        
        # 获取评论列表
        response = await client.get(
            f"/api/tasks/{task.id}/comments",
            headers=headers,
        )
        
        assert response.status_code == 200
        result = response.json()
        assert result["code"] == 0
        assert len(result["data"]) == 1
        
        comment_data = result["data"][0]
        assert "attachments" in comment_data
        assert len(comment_data["attachments"]) == 2
        
        filenames = [a["filename"] for a in comment_data["attachments"]]
        assert "attach1.png" in filenames
        assert "attach2.pdf" in filenames


class TestFileSizeLimit:
    """文件大小限制测试"""

    @pytest.mark.asyncio
    async def test_upload_image_exceeds_size_limit(self, client: AsyncClient, setup_task_with_comment):
        """测试上传超过大小限制的图片"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建超过10MB的文件（10MB + 1字节）
        large_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * (10 * 1024 * 1024 + 1)
        files = {"file": ("large.png", io.BytesIO(large_content), "image/png")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 400
        assert "文件大小超过限制" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_upload_attachment_exceeds_size_limit(self, client: AsyncClient, setup_task_with_comment):
        """测试上传超过大小限制的附件"""
        data = setup_task_with_comment
        comment_id = data["comment"].id
        headers = data["headers"]

        # 创建超过10MB的文件
        large_content = b"%PDF" + b"\x00" * (10 * 1024 * 1024 + 1)
        files = {"file": ("large.pdf", io.BytesIO(large_content), "application/pdf")}

        response = await client.post(
            f"/api/comments/{comment_id}/attachments",
            headers=headers,
            files=files,
        )

        assert response.status_code == 400
        assert "文件大小超过限制" in response.json()["detail"]


class TestFileSignatureValidation:
    """文件魔数签名验证测试"""

    @pytest.mark.asyncio
    async def test_upload_fake_png_image(self, client: AsyncClient, setup_task_with_comment):
        """测试上传伪造的PNG图片（内容不是真正的PNG）"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建假的PNG文件（声称是PNG但内容不是）
        fake_content = b"This is not a PNG file"
        files = {"file": ("fake.png", io.BytesIO(fake_content), "image/png")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 400
        assert "文件内容与声明的类型不匹配" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_upload_fake_jpeg_image(self, client: AsyncClient, setup_task_with_comment):
        """测试上传伪造的JPEG图片"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建假的JPEG文件
        fake_content = b"Not a JPEG"
        files = {"file": ("fake.jpg", io.BytesIO(fake_content), "image/jpeg")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 400
        assert "文件内容与声明的类型不匹配" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_upload_valid_jpeg_image(self, client: AsyncClient, setup_task_with_comment):
        """测试上传有效的JPEG图片"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建有效的JPEG文件（以正确的魔数开头）
        valid_jpeg = b"\xff\xd8\xff" + b"\x00" * 100
        files = {"file": ("valid.jpg", io.BytesIO(valid_jpeg), "image/jpeg")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 200
        assert response.json()["code"] == 0

    @pytest.mark.asyncio
    async def test_upload_fake_pdf_attachment(self, client: AsyncClient, setup_task_with_comment):
        """测试上传伪造的PDF附件"""
        data = setup_task_with_comment
        comment_id = data["comment"].id
        headers = data["headers"]

        # 创建假的PDF文件
        fake_content = b"Not a PDF file"
        files = {"file": ("fake.pdf", io.BytesIO(fake_content), "application/pdf")}

        response = await client.post(
            f"/api/comments/{comment_id}/attachments",
            headers=headers,
            files=files,
        )

        assert response.status_code == 400
        assert "文件内容与声明的类型不匹配" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_upload_valid_pdf_attachment(self, client: AsyncClient, setup_task_with_comment):
        """测试上传有效的PDF附件"""
        data = setup_task_with_comment
        comment_id = data["comment"].id
        headers = data["headers"]

        # 创建有效的PDF文件
        valid_pdf = b"%PDF-1.4" + b"\x00" * 100
        files = {"file": ("valid.pdf", io.BytesIO(valid_pdf), "application/pdf")}

        response = await client.post(
            f"/api/comments/{comment_id}/attachments",
            headers=headers,
            files=files,
        )

        assert response.status_code == 200
        assert response.json()["code"] == 0

    @pytest.mark.asyncio
    async def test_upload_valid_gif_image(self, client: AsyncClient, setup_task_with_comment):
        """测试上传有效的GIF图片"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建有效的GIF文件（GIF89a格式）
        valid_gif = b"GIF89a" + b"\x00" * 100
        files = {"file": ("valid.gif", io.BytesIO(valid_gif), "image/gif")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 200
        assert response.json()["code"] == 0

    @pytest.mark.asyncio
    async def test_upload_fake_gif_image(self, client: AsyncClient, setup_task_with_comment):
        """测试上传伪造的GIF图片"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建假的GIF文件
        fake_content = b"Not a GIF"
        files = {"file": ("fake.gif", io.BytesIO(fake_content), "image/gif")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 400
        assert "文件内容与声明的类型不匹配" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_upload_valid_webp_image(self, client: AsyncClient, setup_task_with_comment):
        """测试上传有效的WebP图片"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建有效的WebP文件（RIFF....WEBP格式）
        # WebP格式：RIFF + 4字节文件大小 + WEBP + 数据
        valid_webp = b"RIFF" + b"\x00\x00\x00\x00" + b"WEBP" + b"\x00" * 100
        files = {"file": ("valid.webp", io.BytesIO(valid_webp), "image/webp")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 200
        assert response.json()["code"] == 0

    @pytest.mark.asyncio
    async def test_upload_fake_webp_image(self, client: AsyncClient, setup_task_with_comment):
        """测试上传伪造的WebP图片（RIFF但不是WEBP）"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建假的WebP文件（RIFF开头但不是WEBP，如AVI文件）
        fake_webp = b"RIFF" + b"\x00\x00\x00\x00" + b"AVI " + b"\x00" * 100
        files = {"file": ("fake.webp", io.BytesIO(fake_webp), "image/webp")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 400
        assert "文件内容与声明的类型不匹配" in response.json()["detail"]

    @pytest.mark.asyncio
    async def test_upload_webp_too_short(self, client: AsyncClient, setup_task_with_comment):
        """测试上传过短的WebP文件"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建过短的文件（少于12字节）
        short_content = b"RIFF"
        files = {"file": ("short.webp", io.BytesIO(short_content), "image/webp")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 400
        assert "文件内容与声明的类型不匹配" in response.json()["detail"]


class TestFilenameSanitization:
    """文件名过滤测试"""

    @pytest.mark.asyncio
    async def test_upload_image_with_dangerous_filename(self, client: AsyncClient, setup_task_with_comment):
        """测试上传带有危险字符的文件名"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建带有路径遍历字符的文件名
        image_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        files = {"file": ("../../../etc/passwd.png", io.BytesIO(image_content), "image/png")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 200
        result = response.json()
        # 验证文件名已被过滤，不包含路径分隔符
        assert "/" not in result["data"]["filename"]
        assert "\\" not in result["data"]["filename"]

    @pytest.mark.asyncio
    async def test_upload_image_with_special_characters(self, client: AsyncClient, setup_task_with_comment):
        """测试上传带有特殊字符的文件名"""
        data = setup_task_with_comment
        task_id = data["task"].id
        headers = data["headers"]

        # 创建带有特殊字符的文件名
        image_content = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
        files = {"file": ('test<script>alert("xss")</script>.png', io.BytesIO(image_content), "image/png")}

        response = await client.post(
            f"/api/tasks/{task_id}/images",
            headers=headers,
            files=files,
        )

        assert response.status_code == 200
        result = response.json()
        # 验证文件名已被过滤，不包含危险字符
        assert "<" not in result["data"]["filename"]
        assert ">" not in result["data"]["filename"]
