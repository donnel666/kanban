"""系统相关的请求/响应模式"""

from pydantic import BaseModel, Field


class SystemStatusResponse(BaseModel):
    """系统状态响应"""
    activated: bool = Field(..., description="系统是否已激活")


class SystemActivateRequest(BaseModel):
    """系统激活请求"""
    username: str = Field(..., min_length=3, max_length=50, description="管理员用户名")
    password: str = Field(..., min_length=6, max_length=100, description="管理员密码")
    display_name: str = Field(..., min_length=1, max_length=100, description="显示名称")
