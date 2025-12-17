"""异常处理中间件"""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse


class BusinessException(Exception):
    """业务异常"""

    def __init__(self, code: int = -1, message: str = "业务错误"):
        self.code = code
        self.message = message


def register_exception_handlers(app: FastAPI) -> None:
    """注册异常处理器"""

    @app.exception_handler(BusinessException)
    async def business_exception_handler(
        _request: Request, exc: BusinessException
    ) -> JSONResponse:
        """处理业务异常"""
        return JSONResponse(
            status_code=200,
            content={"code": exc.code, "message": exc.message, "data": None},
        )

    @app.exception_handler(ValueError)
    async def value_error_handler(
        _request: Request, exc: ValueError
    ) -> JSONResponse:
        """处理值错误"""
        return JSONResponse(
            status_code=400,
            content={"code": 400, "message": str(exc), "data": None},
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(
        _request: Request, exc: Exception
    ) -> JSONResponse:
        """处理通用异常"""
        return JSONResponse(
            status_code=500,
            content={"code": 500, "message": f"服务器内部错误: {str(exc)}", "data": None},
        )
