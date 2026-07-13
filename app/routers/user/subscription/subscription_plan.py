from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Query

from app.models.subscription_plan import (
    SubscriptionPlanCreateRequest,
    SubscriptionPlanUpdateRequest,
)
from app.routers.core.auth import get_current_user
from app.core.rbac import require_permissions
from app.services.user.subscription.subscription_plan_service import subscription_plan_service


admin_router = APIRouter(prefix="/admin/subscription-plans", tags=["subscription-plans"])


@admin_router.get("", response_model=Dict[str, Any])
async def list_subscription_plans(
    enabled_only: bool = Query(False, description="仅返回 enabled 的套餐"),
    include_deleted: bool = Query(False, description="是否包含已删除(软删)的套餐"),
    limit: int = Query(200, ge=1, le=1000),
    current_user: dict = Depends(require_permissions(["admin.subscription_plan.manage"])),
):
    try:
        plans = await subscription_plan_service.list_plans(
            enabled_only=bool(enabled_only), include_deleted=bool(include_deleted), limit=int(limit)
        )
        return {
            "success": True,
            "data": {"plans": [p.model_dump(by_alias=True) for p in plans]},
            "message": "ok",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.post("/{plan_id}/restore", response_model=Dict[str, Any])
async def restore_subscription_plan(
    plan_id: str,
    current_user: dict = Depends(require_permissions(["admin.subscription_plan.manage"])),
):
    try:
        ok = await subscription_plan_service.restore_plan(plan_id)
        if not ok:
            raise HTTPException(status_code=404, detail="plan not found")
        return {"success": True, "data": {"restored": True}, "message": "restored"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.delete("/{plan_id}", response_model=Dict[str, Any])
async def delete_subscription_plan(
    plan_id: str,
    hard: bool = Query(False, description="是否硬删除(不可恢复)，默认软删除"),
    current_user: dict = Depends(require_permissions(["admin.subscription_plan.manage"])),
):
    try:
        ok = await subscription_plan_service.delete_plan(plan_id, hard=bool(hard))
        if not ok:
            raise HTTPException(status_code=404, detail="plan not found")
        return {"success": True, "data": {"deleted": True, "hard": bool(hard)}, "message": "deleted"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.post("", response_model=Dict[str, Any])
async def create_subscription_plan(
    payload: SubscriptionPlanCreateRequest,
    current_user: dict = Depends(require_permissions(["admin.subscription_plan.manage"])),
):
    try:
        plan = await subscription_plan_service.create_plan(payload)
        return {"success": True, "data": plan.model_dump(by_alias=True), "message": "created"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.patch("/{plan_id}", response_model=Dict[str, Any])
async def update_subscription_plan(
    plan_id: str,
    payload: SubscriptionPlanUpdateRequest,
    current_user: dict = Depends(require_permissions(["admin.subscription_plan.manage"])),
):
    try:
        plan = await subscription_plan_service.update_plan(plan_id, payload)
        if not plan:
            raise HTTPException(status_code=404, detail="plan not found")
        return {"success": True, "data": plan.model_dump(by_alias=True), "message": "updated"}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
