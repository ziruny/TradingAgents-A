from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.routers.core.auth import get_current_user
from app.core.rbac import require_permissions
from app.services.user.quota.quota_service import quota_service


router = APIRouter(prefix="/system/quota", tags=["quota-admin"])


@router.post("/recover-expired", response_model=Dict[str, Any])
async def recover_expired_reservations(
    user: dict = Depends(require_permissions(["admin.quota.manage"])),
    limit: int = Query(500, ge=1, le=5000, description="最多回收多少条过期预扣"),
):
    try:
        result = await quota_service.recover_expired_reservations(limit=limit)
        return {
            "success": True,
            "data": result,
            "message": "ok",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/reservations/detail", response_model=Dict[str, Any])
async def get_quota_reservation_detail(
    user: dict = Depends(require_permissions(["admin.quota.manage"])),
    user_id: str = Query(..., description="目标用户ID"),
    task_id: str = Query(..., description="任务ID"),
):
    try:
        doc = await quota_service.get_reservation(user_id=str(user_id), task_id=str(task_id))
        return {"success": True, "data": {"reservation": doc}, "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/reservations/stale", response_model=Dict[str, Any])
async def list_stale_quota_reservations(
    user: dict = Depends(require_permissions(["admin.quota.manage"])),
    min_age_minutes: int = Query(30, ge=0, le=24 * 60, description="最小悬挂分钟数（0=显示所有预扣）"),
    limit: int = Query(200, ge=1, le=2000, description="最多返回多少条"),
):
    try:
        records = await quota_service.list_stale_reserved_reservations(
            min_age_minutes=int(min_age_minutes),
            limit=int(limit),
        )
        return {"success": True, "data": {"records": records, "total": len(records)}, "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/reservations/force-commit", response_model=Dict[str, Any])
async def force_commit_reservation(
    user: dict = Depends(require_permissions(["admin.quota.manage"])),
    user_id: str = Query(..., description="目标用户ID"),
    task_id: str = Query(..., description="任务ID"),
):
    try:
        await quota_service.commit_reservation(user_id=str(user_id), task_id=str(task_id))
        doc = await quota_service.get_reservation(user_id=str(user_id), task_id=str(task_id))
        return {"success": True, "data": {"reservation": doc}, "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/reservations/force-release", response_model=Dict[str, Any])
async def force_release_reservation(
    user: dict = Depends(require_permissions(["admin.quota.manage"])),
    user_id: str = Query(..., description="目标用户ID"),
    task_id: str = Query(..., description="任务ID"),
):
    try:
        await quota_service.release_reservation(user_id=str(user_id), task_id=str(task_id))
        doc = await quota_service.get_reservation(user_id=str(user_id), task_id=str(task_id))
        return {"success": True, "data": {"reservation": doc}, "message": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/usage-logs", response_model=Dict[str, Any])
async def list_quota_usage_logs(
    user: dict = Depends(require_permissions(["admin.quota.manage"])),
    user_id: str = Query(..., description="目标用户ID"),
    limit: int = Query(200, ge=1, le=1000, description="最多返回多少条"),
    task_id: Optional[str] = Query(None, description="可选：按任务ID过滤"),
    subscription_id: Optional[str] = Query(None, description="可选：按订阅ID过滤"),
):
    try:
        records: List[Dict[str, Any]] = await quota_service.list_usage_logs(
            user_id=str(user_id),
            limit=int(limit),
            task_id=str(task_id) if task_id else None,
            subscription_id=str(subscription_id) if subscription_id else None,
        )
        return {
            "success": True,
            "data": {"records": records, "total": len(records)},
            "message": "ok",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
