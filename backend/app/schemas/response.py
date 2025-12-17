"""统一 API 响应格式"""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class ApiResponse(BaseModel, Generic[T]):
    """统一响应格式"""

    code: int = 0
    message: str = "成功"
    data: T | None = None


def success(data: Any = None, message: str = "成功") -> dict:
    """成功响应"""
    return {"code": 0, "message": message, "data": data}


def error(code: int = -1, message: str = "失败", data: Any = None) -> dict:
    """错误响应"""
    return {"code": code, "message": message, "data": data}
