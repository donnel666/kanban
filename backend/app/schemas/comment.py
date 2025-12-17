"""评论相关的请求/响应模式"""

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.user import UserResponse


class CommentCreate(BaseModel):
    """创建评论请求"""
    content: str = Field(..., min_length=1, max_length=2000, description="评论内容")


class CommentUpdate(BaseModel):
    """更新评论请求"""
    content: str = Field(..., min_length=1, max_length=2000, description="评论内容")


class CommentResponse(BaseModel):
    """评论响应"""
    id: int = Field(..., description="评论ID")
    content: str = Field(..., description="评论内容")
    task_id: int = Field(..., description="所属任务ID")
    user_id: int = Field(..., description="评论者ID")
    created_at: datetime = Field(..., description="创建时间")
    updated_at: datetime = Field(..., description="更新时间")


class AttachmentResponse(BaseModel):
    """附件响应"""
    id: int = Field(..., description="附件ID")
    comment_id: int = Field(..., description="所属评论ID")
    filename: str = Field(..., description="原始文件名")
    content_type: str = Field(..., description="MIME类型")
    size: int = Field(..., description="文件大小（字节）")
    created_at: datetime = Field(..., description="创建时间")
    url: str | None = Field(None, description="签名访问URL")
    expires_at: int | None = Field(None, description="URL过期时间戳（秒）")


class CommentWithUserResponse(CommentResponse):
    """评论响应（含用户信息）"""
    user: UserResponse = Field(..., description="评论者信息")
    attachments: list[AttachmentResponse] = Field(default_factory=list, description="附件列表")
