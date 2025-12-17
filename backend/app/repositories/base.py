"""仓储层基类模块

提供统一的数据访问接口，封装Tortoise ORM操作。
"""

import math
from typing import Any, Generic, TypeVar

from tortoise.expressions import Q
from tortoise.models import Model
from tortoise.queryset import QuerySet
from tortoise.transactions import in_transaction

# 定义泛型类型变量
ModelType = TypeVar("ModelType", bound=Model)


class PaginationResult(Generic[ModelType]):
    """分页结果"""

    def __init__(
        self,
        items: list[ModelType],
        total: int,
        page: int,
        page_size: int,
    ):
        self.items = items
        self.total = total
        self.page = page
        self.page_size = page_size
        self.total_pages = math.ceil(total / page_size) if total > 0 else 1


class BaseRepository(Generic[ModelType]):
    """仓储层基类
    
    提供通用的CRUD操作和分页查询功能。
    子类需要设置model_class类属性。
    """

    model_class: type[ModelType]

    def __init__(self):
        if not hasattr(self, "model_class") or self.model_class is None:
            raise ValueError("必须设置model_class类属性")

    def _get_queryset(self) -> QuerySet[ModelType]:
        """获取基础查询集"""
        return self.model_class.all()

    async def get_by_id(self, id: int) -> ModelType | None:
        """根据ID获取单个实体"""
        return await self.model_class.get_or_none(id=id)

    async def get_all(self) -> list[ModelType]:
        """获取所有实体"""
        return await self._get_queryset()

    async def get_by_ids(self, ids: list[int]) -> list[ModelType]:
        """根据ID列表获取多个实体"""
        return await self._get_queryset().filter(id__in=ids)

    async def exists(self, id: int) -> bool:
        """检查实体是否存在"""
        return await self.model_class.exists(id=id)

    async def count(self, **filters: Any) -> int:
        """统计符合条件的实体数量"""
        return await self._get_queryset().filter(**filters).count()

    async def create(self, **data: Any) -> ModelType:
        """创建新实体"""
        async with in_transaction() as connection:
            return await self.model_class.create(**data, using_db=connection)

    async def update(self, entity: ModelType, **data: Any) -> ModelType:
        """更新实体
        
        注意：所有传入的键值对都会被设置，包括 None 值。
        如果不想更新某个字段，请不要在 data 中包含该键。
        """
        async with in_transaction() as connection:
            for key, value in data.items():
                setattr(entity, key, value)
            await entity.save(using_db=connection)
        return entity

    async def delete(self, entity: ModelType) -> None:
        """删除实体"""
        async with in_transaction() as connection:
            await entity.delete(using_db=connection)

    async def delete_by_id(self, id: int) -> bool:
        """根据ID删除实体"""
        entity = await self.get_by_id(id)
        if entity:
            await self.delete(entity)
            return True
        return False

    async def find_one(self, **filters: Any) -> ModelType | None:
        """根据条件查找单个实体"""
        return await self.model_class.get_or_none(**filters)

    async def find_many(
        self,
        filters: dict[str, Any] | None = None,
        q_filters: Q | None = None,
        order_by: str | list[str] | None = None,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[ModelType]:
        """根据条件查找多个实体"""
        query = self._get_queryset()

        if filters:
            query = query.filter(**filters)

        if q_filters:
            query = query.filter(q_filters)

        if order_by:
            if isinstance(order_by, str):
                query = query.order_by(order_by)
            else:
                query = query.order_by(*order_by)

        if offset:
            query = query.offset(offset)

        if limit:
            query = query.limit(limit)

        return await query

    async def paginate(
        self,
        page: int = 1,
        page_size: int = 20,
        filters: dict[str, Any] | None = None,
        q_filters: Q | None = None,
        order_by: str | list[str] | None = "-created_at",
    ) -> PaginationResult[ModelType]:
        """分页查询"""
        query = self._get_queryset()

        if filters:
            query = query.filter(**filters)

        if q_filters:
            query = query.filter(q_filters)

        total = await query.count()

        if order_by:
            if isinstance(order_by, str):
                query = query.order_by(order_by)
            else:
                query = query.order_by(*order_by)

        offset = (page - 1) * page_size
        items = await query.offset(offset).limit(page_size)

        return PaginationResult(
            items=list(items),
            total=total,
            page=page,
            page_size=page_size,
        )
