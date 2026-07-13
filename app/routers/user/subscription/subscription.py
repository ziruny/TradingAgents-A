from __future__ import annotations

from datetime import datetime, timedelta
from app.utils.timezone import now_utc_naive
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from app.routers.core.auth import get_current_user
from app.core.rbac import require_permissions
from app.models.subscription import (
    SubscriptionMeResponse,
    AdminGrantSubscriptionRequest,
)
from app.services.user.subscription.subscription_service import subscription_service
from app.core.database import get_mongo_db
from app.models.subscription_admin import AdminUpdateSubscriptionRequest
from app.services.user.subscription.subscription_plan_service import subscription_plan_service


router = APIRouter(prefix="/subscription", tags=["subscription"])
admin_router = APIRouter(prefix="/admin/subscriptions", tags=["admin-subscriptions"])


@router.get("/me", response_model=Dict[str, Any])
async def get_my_subscription(current_user: dict = Depends(get_current_user)):
    try:
        sub = await subscription_service.get_active_subscription(current_user["id"])
        if not sub:
            # 自动创建试用订阅（按系统设置快照）
            sub = await subscription_service.ensure_trial_subscription(current_user["id"])

        return {
            "success": True,
            "data": SubscriptionMeResponse(has_subscription=True, subscription=sub).model_dump(),
            "message": "ok",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.patch("/{subscription_id}", response_model=Dict[str, Any])
async def admin_update_subscription(
    subscription_id: str,
    payload: AdminUpdateSubscriptionRequest,
    current_user: dict = Depends(require_permissions(["admin.subscription.manage"])),
):
    try:
        sub = await subscription_service.update_subscription(
            subscription_id,
            ends_at=payload.ends_at,
            markets_allowed=payload.markets_allowed,
            models_allowed=payload.models_allowed,
            quota_total=payload.quota_total,
            quota_remaining=payload.quota_remaining,
            status=payload.status,
        )
        if not sub:
            raise HTTPException(status_code=404, detail="subscription not found")
        return {
            "success": True,
            "data": sub.model_dump(by_alias=True),
            "message": "subscription updated",
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.get("/list", response_model=Dict[str, Any])
async def list_user_subscriptions(
    user_id: str,
    limit: int = 100,
    current_user: dict = Depends(require_permissions(["admin.subscription.manage"])),
):
    try:
        items = await subscription_service.list_user_subscriptions(user_id, limit=int(limit))
        return {
            "success": True,
            "data": {"subscriptions": [s.model_dump(by_alias=True) for s in items]},
            "message": "ok",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.get("/active", response_model=Dict[str, Any])
async def get_user_active_subscription(
    user_id: str,
    current_user: dict = Depends(require_permissions(["admin.subscription.manage"])),
):
    try:
        sub = await subscription_service.get_active_subscription(user_id)
        return {
            "success": True,
            "data": {"subscription": sub.model_dump(by_alias=True) if sub else None},
            "message": "ok",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@admin_router.post("", response_model=Dict[str, Any])
async def grant_subscription(
    payload: AdminGrantSubscriptionRequest,
    current_user: dict = Depends(require_permissions(["admin.subscription.manage"])),
):
    try:
        plan_snapshot = None
        plan_id = payload.plan_id
        if plan_id:
            plan = await subscription_plan_service.get_plan_by_id(str(plan_id))
            if not plan:
                raise HTTPException(status_code=400, detail="plan_id 无效")
            if not plan.enabled:
                raise HTTPException(status_code=400, detail="该套餐已禁用")

            plan_snapshot = plan.model_dump(by_alias=True)
            # fill fields from plan template
            payload.plan_code = plan.plan_code
            payload.plan_name = plan.plan_name
            if payload.duration_days is None and plan.duration_days is not None:
                payload.duration_days = int(plan.duration_days)
            if (not payload.markets_allowed) and plan.markets_allowed is not None:
                payload.markets_allowed = list(plan.markets_allowed)
            if (not payload.models_allowed) and plan.models_allowed is not None:
                payload.models_allowed = list(plan.models_allowed)
            if payload.quota_total == 0 and plan.quota_total is not None:
                payload.quota_total = int(plan.quota_total)
        else:
            if not payload.plan_code or not payload.plan_name:
                raise HTTPException(status_code=400, detail="plan_id 或 plan_code/plan_name 必须提供")

        starts_at = payload.starts_at or now_utc_naive()
        ends_at = payload.ends_at
        if not ends_at and payload.duration_days:
            ends_at = starts_at + timedelta(days=int(payload.duration_days))

        from app.models.subscription import SubscriptionCreateRequest

        req = SubscriptionCreateRequest(
            user_id=payload.user_id,
            plan_id=str(plan_id) if plan_id else None,
            plan_snapshot=plan_snapshot,
            plan_code=str(payload.plan_code or ""),
            plan_name=str(payload.plan_name or ""),
            is_trial=bool(payload.is_trial) if payload.is_trial is not None else False,
            starts_at=starts_at,
            ends_at=ends_at,
            markets_allowed=payload.markets_allowed,
            models_allowed=payload.models_allowed,
            quota_total=payload.quota_total,
        )

        sub = await subscription_service.create_subscription(req)
        return {
            "success": True,
            "data": sub.model_dump(by_alias=True),
            "message": "subscription granted",
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
