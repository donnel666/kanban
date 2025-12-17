"""服务层基类模块

提供统一的业务逻辑处理接口。
"""

import logging
from typing import Any, Generic, TypeVar

from fastapi import HTTPException, status

from app.repositories.base import BaseRepository, PaginationResult

# 定义泛型类型变量
RepositoryType = TypeVar("RepositoryType", bound=BaseRepository)


class ServiceException(Exception):
    """服务层异常基类"""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


class NotFoundError(ServiceException):
    """资源不存在异常"""

    def __init__(self, resource: str = "资源"):
        super().__init__(f"{resource}不存在", status.HTTP_404_NOT_FOUND)


class ConflictError(ServiceException):
    """资源冲突异常"""

    def __init__(self, message: str):
        super().__init__(message, status.HTTP_409_CONFLICT)


class ForbiddenError(ServiceException):
    """权限不足异常"""

    def __init__(self, message: str = "权限不足"):
        super().__init__(message, status.HTTP_403_FORBIDDEN)


class BadRequestError(ServiceException):
    """请求参数错误异常"""

    def __init__(self, message: str):
        super().__init__(message, status.HTTP_400_BAD_REQUEST)


class RestoreDependencyError(ServiceException):
    """恢复依赖错误异常（用于回收站恢复时依赖项不存在）"""

    def __init__(self, message: str, hint: str | None = None):
        super().__init__(message, status.HTTP_400_BAD_REQUEST)
        self.hint = hint


class BaseService(Generic[RepositoryType]):
    """服务层基类
    
    提供通用的业务逻辑处理功能。
    子类需要设置repository属性。
    """

    repository: RepositoryType

    def __init__(self):
        self._logger = logging.getLogger(self.__class__.__name__)

    @property
    def logger(self) -> logging.Logger:
        """获取日志记录器"""
        return self._logger

    def _raise_not_found(self, resource: str = "资源") -> None:
        """抛出资源不存在异常"""
        raise NotFoundError(resource)

    def _raise_conflict(self, message: str) -> None:
        """抛出资源冲突异常"""
        raise ConflictError(message)

    def _raise_forbidden(self, message: str = "权限不足") -> None:
        """抛出权限不足异常"""
        raise ForbiddenError(message)

    def _raise_bad_request(self, message: str) -> None:
        """抛出请求参数错误异常"""
        raise BadRequestError(message)

    @staticmethod
    def handle_service_exception(e: ServiceException) -> HTTPException:
        """将服务异常转换为HTTP异常"""
        return HTTPException(status_code=e.status_code, detail=e.message)

    async def get_by_id(self, id: int, raise_not_found: bool = True) -> Any:
        """根据ID获取实体"""
        entity = await self.repository.get_by_id(id)
        if entity is None and raise_not_found:
            self._raise_not_found()
        return entity

    async def get_all(self) -> list[Any]:
        """获取所有实体"""
        return await self.repository.get_all()

    async def create(self, **data: Any) -> Any:
        """创建实体"""
        return await self.repository.create(**data)

    async def update(self, entity: Any, **data: Any) -> Any:
        """更新实体"""
        return await self.repository.update(entity, **data)

    async def delete(self, id: int) -> bool:
        """删除实体"""
        return await self.repository.delete_by_id(id)

    async def paginate(
        self,
        page: int = 1,
        page_size: int = 20,
        **kwargs: Any,
    ) -> PaginationResult:
        """分页查询"""
        return await self.repository.paginate(
            page=page,
            page_size=page_size,
            **kwargs,
        )
