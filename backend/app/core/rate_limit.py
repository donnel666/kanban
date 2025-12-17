"""速率限制工具"""

import asyncio
import time
from collections import defaultdict

from fastapi import HTTPException, status


class RateLimiter:
    """
    基于滑动窗口的速率限制器

    使用内存存储，适用于单实例部署。
    多实例部署建议使用 Redis 实现。
    """

    def __init__(self, requests_per_minute: int = 60, cleanup_interval: int = 300):
        """
        初始化速率限制器

        Args:
            requests_per_minute: 每分钟允许的请求数
            cleanup_interval: 清理过期记录的间隔（秒）
        """
        self.requests_per_minute = requests_per_minute
        self.window_size = 60  # 1分钟窗口
        self.cleanup_interval = cleanup_interval
        self._requests: dict[str, list[float]] = defaultdict(list)
        self._last_cleanup = time.time()
        self._lock = asyncio.Lock()  # 异步锁保证线程安全

    def _cleanup(self):
        """清理过期的请求记录"""
        now = time.time()
        if now - self._last_cleanup < self.cleanup_interval:
            return

        cutoff = now - self.window_size
        keys_to_delete = []
        for key, timestamps in self._requests.items():
            # 移除过期的时间戳
            self._requests[key] = [ts for ts in timestamps if ts > cutoff]
            if not self._requests[key]:
                keys_to_delete.append(key)

        for key in keys_to_delete:
            del self._requests[key]

        self._last_cleanup = now

    async def is_allowed(self, key: str) -> tuple[bool, int]:
        """
        检查请求是否被允许（线程安全）

        Args:
            key: 限制键（通常是用户ID或IP）

        Returns:
            (是否允许, 剩余请求数)
        """
        async with self._lock:
            self._cleanup()

            now = time.time()
            cutoff = now - self.window_size

            # 移除过期的时间戳
            self._requests[key] = [ts for ts in self._requests[key] if ts > cutoff]

            current_count = len(self._requests[key])
            remaining = max(0, self.requests_per_minute - current_count)

            if current_count >= self.requests_per_minute:
                return False, 0

            # 记录本次请求
            self._requests[key].append(now)
            return True, remaining - 1

    async def get_retry_after(self, key: str) -> int:
        """
        获取需要等待的秒数

        Args:
            key: 限制键

        Returns:
            需要等待的秒数
        """
        async with self._lock:
            if not self._requests[key]:
                return 0

            oldest = min(self._requests[key])
            retry_after = int(oldest + self.window_size - time.time()) + 1
            return max(0, retry_after)


# 上传速率限制器实例（每用户每分钟最多20次上传）
upload_rate_limiter = RateLimiter(requests_per_minute=20)

# 密码验证速率限制器实例（每用户每分钟最多3次，防止暴力破解）
password_verify_rate_limiter = RateLimiter(requests_per_minute=3)


async def check_upload_rate_limit(user_id: int):
    """
    检查上传速率限制

    Args:
        user_id: 用户ID

    Raises:
        HTTPException: 超过速率限制时抛出 429 错误
    """
    key = f"upload:{user_id}"
    allowed, remaining = await upload_rate_limiter.is_allowed(key)

    if not allowed:
        retry_after = await upload_rate_limiter.get_retry_after(key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"上传请求过于频繁，请在 {retry_after} 秒后重试",
            headers={"Retry-After": str(retry_after)},
        )


async def check_password_verify_rate_limit(user_id: int):
    """检查密码验证速率限制"""
    key = f"password_verify:{user_id}"
    allowed, _ = await password_verify_rate_limiter.is_allowed(key)

    if not allowed:
        retry_after = await password_verify_rate_limiter.get_retry_after(key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"密码验证请求过于频繁，请在 {retry_after} 秒后重试",
            headers={"Retry-After": str(retry_after)},
        )
