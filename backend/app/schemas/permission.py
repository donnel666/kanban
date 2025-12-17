# 权限相关 Schema

from pydantic import BaseModel


class OwnedResourcesResponse(BaseModel):
    """资源所有者列表响应"""
    teams: list[int]
    boards: list[int]
    tasks: list[int]
    subtasks: list[int] = []


class UserPermissionsResponse(BaseModel):
    """用户权限数据响应"""
    globalRole: str
    teamRoles: dict[int, str]
    ownedResources: OwnedResourcesResponse
