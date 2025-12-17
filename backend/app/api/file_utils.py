"""文件处理工具函数"""

import asyncio
import hashlib
import re
from collections import OrderedDict
from contextlib import asynccontextmanager
from urllib.parse import quote

from fastapi import HTTPException, UploadFile, status
from tortoise.exceptions import IntegrityError
from tortoise.expressions import F

from app.core.config import settings
from app.models.task import FileBlob

# 文件大小限制（从配置读取）
MAX_FILE_SIZE = settings.MAX_UPLOAD_FILE_SIZE
# 文件读取分块大小（64KB）
FILE_CHUNK_SIZE = 64 * 1024
# 文件名最大长度
MAX_FILENAME_LENGTH = 200

# 数量限制（从配置读取）
MAX_IMAGES_PER_TASK = settings.MAX_IMAGES_PER_TASK
MAX_ATTACHMENTS_PER_COMMENT = settings.MAX_ATTACHMENTS_PER_COMMENT

# 锁缓存最大数量
_LOCK_CACHE_MAX_SIZE = 1000
# 锁获取超时（秒）- 防止慢速上传无限期持有锁导致DoS
# 设置为15秒，平衡用户体验和防DoS需求
_LOCK_TIMEOUT_SECONDS = 15


class LRULockCache:
    """LRU锁缓存，防止锁无限增长"""

    def __init__(self, max_size: int = _LOCK_CACHE_MAX_SIZE):
        self._cache: OrderedDict[int, asyncio.Lock] = OrderedDict()
        self._max_size = max_size

    def get(self, key: int) -> asyncio.Lock:
        """获取或创建锁"""
        if key in self._cache:
            # 移动到末尾（最近使用）
            self._cache.move_to_end(key)
            return self._cache[key]

        # 创建新锁
        lock = asyncio.Lock()
        self._cache[key] = lock

        # 淘汰最旧的未使用锁（跳过被占用的锁继续尝试淘汰其他旧锁）
        if len(self._cache) > self._max_size:
            keys_to_remove = []
            for k, v in self._cache.items():
                if not v.locked():
                    keys_to_remove.append(k)
                    if len(self._cache) - len(keys_to_remove) <= self._max_size:
                        break
            for k in keys_to_remove:
                self._cache.pop(k)

        return lock

    @asynccontextmanager
    async def acquire_with_timeout(self, key: int, timeout: float = _LOCK_TIMEOUT_SECONDS):
        """
        获取锁并在超时后自动释放，防止慢速上传导致DoS

        Args:
            key: 锁的键
            timeout: 超时时间（秒）

        Raises:
            HTTPException: 获取锁超时
        """
        lock = self.get(key)
        try:
            await asyncio.wait_for(lock.acquire(), timeout=timeout)
        except asyncio.TimeoutError:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="服务繁忙，请稍后重试",
            )
        try:
            yield
        finally:
            lock.release()


# 上传限额并发锁（使用LRU缓存，防止内存泄漏）
task_image_locks = LRULockCache()
comment_attachment_locks = LRULockCache()

# 允许的图片MIME类型及其魔数签名
ALLOWED_IMAGE_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
}

# 文件魔数签名（用于验证实际文件类型）
# 注：image/webp 在 verify_file_signature() 中单独处理（RIFF....WEBP 格式）
FILE_SIGNATURES = {
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/gif": [b"GIF8"],  # GIF87a 和 GIF89a 都以 GIF8 开头
    "application/pdf": [b"%PDF"],
    "application/zip": [b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"],
    "application/x-rar-compressed": [b"Rar!\x1a\x07"],
    # Office Open XML 格式 (docx, xlsx) 实际上是 ZIP 文件
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": [b"PK\x03\x04"],
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": [b"PK\x03\x04"],
    # 旧版 Office 格式使用 OLE2 复合文档格式
    "application/msword": [b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"],  # OLE2/CFB
    "application/vnd.ms-excel": [b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"],  # OLE2/CFB
}

# 允许的附件MIME类型
ALLOWED_ATTACHMENT_TYPES = {
    "image/jpeg",
    "image/png",
    "image/gif",
    "image/webp",
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/zip",
    "application/x-rar-compressed",
    "text/plain",
}


def sanitize_filename(filename: str) -> str:
    """过滤文件名中的危险字符，防止路径遍历和注入攻击"""
    if not filename:
        return "file"
    # 移除路径分隔符和其他危险字符
    safe_name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', filename)
    # 移除开头的点（防止隐藏文件）
    safe_name = safe_name.lstrip('.')
    # 限制长度
    if len(safe_name) > MAX_FILENAME_LENGTH:
        safe_name = safe_name[:MAX_FILENAME_LENGTH]
    return safe_name or "file"


def verify_file_signature(content: bytes, content_type: str) -> bool:
    """
    通过文件魔数验证实际文件类型

    对于有魔数签名的类型，验证文件开头是否匹配。
    对于 text/plain，检查是否只包含可打印字符（允许UTF-8）。
    """
    if not content:
        return False

    # WebP 特殊处理：RIFF....WEBP 格式（偏移8-12字节为WEBP）
    if content_type == "image/webp":
        return (
            len(content) >= 12
            and content[:4] == b"RIFF"
            and content[8:12] == b"WEBP"
        )

    # text/plain 特殊处理：检查是否只包含文本内容
    if content_type == "text/plain":
        # 检查文件头是否包含常见可执行文件签名（防止伪装）
        dangerous_signatures = [
            b"MZ",           # Windows PE/DOS可执行文件
            b"\x7fELF",      # Linux ELF可执行文件
            b"#!",           # Unix脚本 shebang
            b"<?php",        # PHP脚本
            b"<script",      # JavaScript in HTML
            b"<html",        # HTML
            b"<!DOCTYPE",    # HTML doctype
        ]
        content_lower = content[:100].lower()
        for sig in dangerous_signatures:
            if content.startswith(sig) or content_lower.startswith(sig.lower()):
                return False
        # 检查是否大部分是可打印字符（允许UTF-8多字节）
        try:
            # 尝试解码为UTF-8
            content.decode('utf-8')
            return True
        except UnicodeDecodeError:
            # 如果不是有效UTF-8，检查是否有太多不可打印字符
            non_printable = sum(1 for b in content[:1000] if b < 32 and b not in (9, 10, 13))
            return non_printable < len(content[:1000]) * 0.1  # 允许10%非打印字符

    signatures = FILE_SIGNATURES.get(content_type)
    if not signatures:
        # 没有定义签名的类型，拒绝上传（更严格的安全策略）
        return False
    return any(content.startswith(sig) for sig in signatures)


def encode_content_disposition(filename: str, disposition: str = "attachment") -> str:
    """安全编码 Content-Disposition 头，支持 RFC 5987"""
    # ASCII 文件名
    ascii_filename = filename.encode('ascii', 'ignore').decode('ascii')
    # UTF-8 编码的文件名
    encoded_filename = quote(filename)
    return f'{disposition}; filename="{ascii_filename}"; filename*=UTF-8\'\'{encoded_filename}'


def calculate_sha256(content: bytes) -> str:
    """计算文件内容的SHA256哈希"""
    return hashlib.sha256(content).hexdigest()


async def get_or_create_blob(
    content: bytes,
    content_type: str,
    connection=None,
) -> FileBlob:
    """
    获取或创建FileBlob（按SHA256去重）

    使用乐观锁策略处理并发：先尝试创建，如果唯一约束冲突则查询已存在的记录。
    使用 F() 表达式进行原子递增，避免竞态条件。
    """
    sha256 = calculate_sha256(content)

    # 尝试原子递增已存在blob的引用计数
    query = FileBlob.filter(sha256=sha256)
    if connection:
        query = query.using_db(connection)
    updated = await query.update(ref_count=F("ref_count") + 1)

    if updated:
        # 成功递增，获取更新后的blob
        if connection:
            blob = await FileBlob.filter(sha256=sha256).using_db(connection).first()
        else:
            blob = await FileBlob.filter(sha256=sha256).first()
        return blob

    # 尝试创建新blob，处理并发插入导致的唯一约束冲突
    try:
        blob = await FileBlob.create(
            using_db=connection,
            sha256=sha256,
            content_type=content_type,
            data=content,
            size=len(content),
        )
        return blob
    except IntegrityError:
        # 并发插入导致唯一约束冲突，原子递增引用计数
        query = FileBlob.filter(sha256=sha256)
        if connection:
            query = query.using_db(connection)
        await query.update(ref_count=F("ref_count") + 1)
        if connection:
            blob = await FileBlob.filter(sha256=sha256).using_db(connection).first()
        else:
            blob = await FileBlob.filter(sha256=sha256).first()
        if blob:
            return blob
        # 如果还是找不到，重新抛出异常
        raise


async def read_upload_file(file: UploadFile, allowed_types: set[str], type_name: str = "文件") -> bytes:
    """
    读取上传文件并验证类型和大小

    Args:
        file: 上传的文件
        allowed_types: 允许的MIME类型集合
        type_name: 类型名称，用于错误消息（默认"文件"，图片上传时传"图片"）

    Returns:
        文件内容字节

    Raises:
        HTTPException: 文件类型不支持、大小超限或内容不匹配
    """
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"不支持的{type_name}类型: {file.content_type}",
        )

    if file.size is not None and file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"文件大小超过限制（最大{MAX_FILE_SIZE // 1024 // 1024}MB）",
        )

    chunks = []
    total_size = 0
    while True:
        chunk = await file.read(FILE_CHUNK_SIZE)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_FILE_SIZE:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"文件大小超过限制（最大{MAX_FILE_SIZE // 1024 // 1024}MB）",
            )
        chunks.append(chunk)
    content = b"".join(chunks)

    if not verify_file_signature(content, file.content_type):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="文件内容与声明的类型不匹配",
        )

    return content
