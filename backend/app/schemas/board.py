"""看板相关的请求/响应模式"""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.user import UserResponse


class BoardCreate(BaseModel):
    """创建看板请求"""
    name: str = Field(..., min_length=1, max_length=100, description="看板名称")
    description: str | None = Field(None, description="看板描述")
    team_id: int = Field(..., description="所属团队ID")


class BoardUpdate(BaseModel):
    """更新看板请求"""
    name: str | None = Field(None, min_length=1, max_length=100, description="看板名称")
    description: str | None = Field(None, description="看板描述")


class BoardResponse(BaseModel):
    """看板响应"""
    id: int = Field(..., description="看板ID")
    name: str = Field(..., description="看板名称")
    description: str | None = Field(None, description="看板描述")
    team_id: int = Field(..., description="所属团队ID")
    creator_id: int = Field(..., description="创建者ID")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")


class BoardWithCreatorResponse(BoardResponse):
    """看板响应（含创建者信息）"""
    creator: UserResponse = Field(..., description="创建者信息")


class BoardListCreate(BaseModel):
    """创建列表请求"""
    name: str = Field(..., min_length=1, max_length=100, description="列表名称")


class BoardListUpdate(BaseModel):
    """更新列表请求"""
    name: str | None = Field(None, min_length=1, max_length=100, description="列表名称")


class BoardListResponse(BaseModel):
    """列表响应"""
    id: int = Field(..., description="列表ID")
    name: str = Field(..., description="列表名称")
    board_id: int = Field(..., description="所属看板ID")
    position: int = Field(..., description="排序位置")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")


class BoardListReorderItem(BaseModel):
    """列表排序项"""
    id: int = Field(..., description="列表ID")
    position: int = Field(..., ge=0, description="新排序位置")


class BoardListReorder(BaseModel):
    """批量更新列表排序请求"""
    items: list[BoardListReorderItem] = Field(..., min_length=1, description="排序项列表")
