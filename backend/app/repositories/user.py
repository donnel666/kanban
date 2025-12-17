"""用户数据访问层"""

from tortoise.expressions import Q

from app.models.user import User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    """用户仓储"""

    model_class = User

    async def find_by_username(self, username: str) -> User | None:
        """根据用户名查找用户"""
        return await self.find_one(username=username)

    async def search_users(
        self,
        keyword: str,
        exclude_user_id: int | None = None,
        limit: int = 20,
        active_only: bool = True,
    ) -> list[User]:
        """搜索用户"""
        q_filters = Q(username__icontains=keyword) | Q(display_name__icontains=keyword)

        filters = {}
        if active_only:
            filters["is_active"] = True

        query = self._get_queryset().filter(q_filters, **filters)

        if exclude_user_id:
            query = query.exclude(id=exclude_user_id)

        return await query.limit(limit)

    async def get_active_users(self) -> list[User]:
        """获取所有启用的用户"""
        return await self.find_many(filters={"is_active": True})


# 单例实例
user_repository = UserRepository()
