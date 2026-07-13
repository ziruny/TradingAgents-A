from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from bson import ObjectId
from pydantic import BaseModel, ConfigDict, Field, model_validator


class PermissionCreateRequest(BaseModel):
    code: str
    name: str
    description: Optional[str] = None


class PermissionDoc(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    code: str
    name: str
    description: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(populate_by_name=True)


class RoleCreateRequest(BaseModel):
    code: str
    name: str
    description: Optional[str] = None
    permission_codes: List[str] = Field(default_factory=list)


class RoleUpdateRequest(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    permission_codes: Optional[List[str]] = None


class RoleDoc(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    code: str
    name: str
    description: Optional[str] = None
    permission_codes: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(populate_by_name=True)


class AssignRolesRequest(BaseModel):
    user_id: str
    role_codes: List[str] = Field(default_factory=list)


class UserRoleDoc(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str
    role_code: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(populate_by_name=True)


# 菜单管理相关模型
class MenuCreateRequest(BaseModel):
    title: str
    index: str
    icon: Optional[str] = None
    type: str = Field(..., description="'item' | 'group'")
    path: Optional[str] = None
    parent_id: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)
    sort_order: int = 0
    is_hidden: bool = False
    is_enabled: bool = True


class MenuUpdateRequest(BaseModel):
    title: Optional[str] = None
    icon: Optional[str] = None
    type: Optional[str] = None
    path: Optional[str] = None
    parent_id: Optional[str] = None
    permissions: Optional[List[str]] = None
    sort_order: Optional[int] = None
    is_hidden: Optional[bool] = None
    is_enabled: Optional[bool] = None


class MenuDoc(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    title: str
    index: str
    icon: Optional[str] = None
    type: str
    path: Optional[str] = None
    parent_id: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)
    sort_order: int = 0
    is_hidden: bool = False
    is_enabled: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(populate_by_name=True)

    @model_validator(mode='before')
    @classmethod
    def _objectid_to_str(cls, data: Any) -> Dict[str, Any]:
        if not isinstance(data, dict):
            return data
        for field in ('_id', 'parent_id'):
            val = data.get(field)
            if isinstance(val, ObjectId):
                data[field] = str(val)
        return data
