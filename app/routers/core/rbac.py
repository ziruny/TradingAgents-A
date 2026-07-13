from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Query

from app.routers.core.auth import get_current_user
from app.core.rbac import require_permissions
from app.models.rbac import (
    AssignRolesRequest,
    PermissionCreateRequest,
    RoleCreateRequest,
    RoleUpdateRequest,
    MenuCreateRequest,
    MenuUpdateRequest,
)
from app.services.core.rbac_service import rbac_service


admin_router = APIRouter(prefix="/admin/rbac", tags=["rbac-admin"])


@admin_router.post("/bootstrap", response_model=Dict[str, Any])
async def bootstrap_rbac(current_user: dict = Depends(require_permissions(["admin.rbac.manage"]))):
    try:
        result = await rbac_service.bootstrap_defaults()
        return {"success": True, "data": result, "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.get("/me/permissions", response_model=Dict[str, Any])
async def get_my_permissions(current_user: dict = Depends(get_current_user)):
    try:
        perms = await rbac_service.get_permissions_for_user(user=current_user)
        return {
            "success": True,
            "data": {"permissions": sorted(list(perms))},
            "message": "ok",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.get("/permissions", response_model=Dict[str, Any])
async def list_permissions(
    limit: int = Query(500, ge=1, le=2000),
    current_user: dict = Depends(require_permissions(["admin.rbac.manage"])),
):
    items = await rbac_service.list_permissions(limit=int(limit))
    return {"success": True, "data": {"permissions": [p.model_dump(by_alias=True) for p in items]}, "message": "ok"}


@admin_router.post("/permissions", response_model=Dict[str, Any])
async def upsert_permission(
    payload: PermissionCreateRequest,
    current_user: dict = Depends(require_permissions(["admin.rbac.manage"])),
):
    try:
        p = await rbac_service.upsert_permission(payload)
        return {"success": True, "data": p.model_dump(by_alias=True), "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.get("/roles", response_model=Dict[str, Any])
async def list_roles(
    limit: int = Query(500, ge=1, le=2000),
    current_user: dict = Depends(require_permissions(["admin.rbac.manage"])),
):
    items = await rbac_service.list_roles(limit=int(limit))
    return {"success": True, "data": {"roles": [r.model_dump(by_alias=True) for r in items]}, "message": "ok"}


@admin_router.post("/roles", response_model=Dict[str, Any])
async def create_role(
    payload: RoleCreateRequest,
    current_user: dict = Depends(require_permissions(["admin.rbac.manage"])),
):
    try:
        r = await rbac_service.create_role(payload)
        return {"success": True, "data": r.model_dump(by_alias=True), "message": "created"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.patch("/roles/{role_code}", response_model=Dict[str, Any])
async def update_role(
    role_code: str,
    payload: RoleUpdateRequest,
    current_user: dict = Depends(require_permissions(["admin.rbac.manage"])),
):
    try:
        r = await rbac_service.update_role(role_code, payload)
        if not r:
            raise HTTPException(status_code=404, detail="role not found")
        return {"success": True, "data": r.model_dump(by_alias=True), "message": "updated"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.get("/users/{user_id}/roles", response_model=Dict[str, Any])
async def get_user_roles(
    user_id: str,
    current_user: dict = Depends(require_permissions(["admin.rbac.manage"])),
):
    roles = await rbac_service.list_user_roles(user_id=str(user_id))
    return {"success": True, "data": {"user_id": str(user_id), "role_codes": roles}, "message": "ok"}


@admin_router.post("/users/assign-roles", response_model=Dict[str, Any])
async def assign_roles(
    payload: AssignRolesRequest,
    current_user: dict = Depends(require_permissions(["admin.rbac.manage"])),
):
    try:
        res = await rbac_service.set_user_roles(user_id=str(payload.user_id), role_codes=list(payload.role_codes or []))
        return {"success": True, "data": res, "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# 菜单管理API
@admin_router.get("/menus", response_model=Dict[str, Any])
async def list_menus(
    include_hidden: bool = Query(False),
    include_disabled: bool = Query(False, description="包含禁用的菜单"),
    current_user: dict = Depends(get_current_user),  # 临时使用 get_current_user 测试
):
    try:
        # 管理员默认看到所有菜单（包括禁用的）
        menus = await rbac_service.list_menus(include_hidden=include_hidden, include_disabled=True)
        return {"success": True, "data": {"menus": [m.model_dump(by_alias=True) for m in menus]}, "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.post("/menus", response_model=Dict[str, Any])
async def create_menu(
    payload: MenuCreateRequest,
    current_user: dict = Depends(get_current_user),  # 临时使用 get_current_user 测试
):
    try:
        menu = await rbac_service.create_menu(payload)
        return {"success": True, "data": menu.model_dump(by_alias=True), "message": "created"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.patch("/menus/{menu_id}", response_model=Dict[str, Any])
async def update_menu(
    menu_id: str,
    payload: MenuUpdateRequest,
    current_user: dict = Depends(get_current_user),  # 临时使用 get_current_user 测试
):
    try:
        menu = await rbac_service.update_menu(menu_id, payload)
        if not menu:
            raise HTTPException(status_code=404, detail="menu not found")
        return {"success": True, "data": menu.model_dump(by_alias=True), "message": "updated"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.delete("/menus/{menu_id}", response_model=Dict[str, Any])
async def delete_menu(
    menu_id: str,
    current_user: dict = Depends(get_current_user),  # 临时使用 get_current_user 测试
):
    try:
        success = await rbac_service.delete_menu(menu_id)
        if not success:
            raise HTTPException(status_code=404, detail="menu not found")
        return {"success": True, "data": {"deleted": True}, "message": "deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.get("/me/menus", response_model=Dict[str, Any])
async def get_my_menus(current_user: dict = Depends(get_current_user)):
    try:
        # 获取用户权限
        user_permissions = await rbac_service.get_permissions_for_user(user=current_user)
        
        # 获取所有启用的菜单
        all_menus = await rbac_service.list_menus(include_hidden=False, include_disabled=False)
        
        # 根据用户权限过滤菜单
        filtered_menus = []
        for menu in all_menus:
            # 检查用户是否有访问该菜单的权限
            if menu.permissions:
                # 如果菜单有权限要求，检查用户是否有对应权限
                # 管理员拥有所有权限 ("*")
                if "*" in user_permissions:
                    has_permission = True
                else:
                    has_permission = any(perm in user_permissions for perm in menu.permissions)
                if has_permission:
                    filtered_menus.append(menu)
            else:
                # 如果菜单没有权限要求，默认显示
                filtered_menus.append(menu)
        
        return {
            "success": True,
            "data": {
                "menus": [m.model_dump(by_alias=True) for m in filtered_menus],
                "flat": [m.model_dump(by_alias=True) for m in filtered_menus]
            },
            "message": "ok",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.post("/menus/bootstrap", response_model=Dict[str, Any])
async def bootstrap_menus(current_user: dict = Depends(get_current_user)):  # 临时使用 get_current_user 测试
    try:
        result = await rbac_service.bootstrap_menus()
        return {"success": True, "data": result, "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
