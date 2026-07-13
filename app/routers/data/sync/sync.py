"""
Sync router for stock basics synchronization
- POST /api/sync/stock_basics/run -> trigger full sync
- GET  /api/sync/stock_basics/status -> get last status
- POST /api/sync/quotes/run -> return scheduled rt_k mode info
- GET  /api/sync/quotes/status -> get rt_k main-chain status
Requires MongoDB initialized by app lifespan.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Depends

from app.core.rbac import require_permissions
from app.core.database import get_mongo_db
from app.services.data.sync.basics_sync_service import get_basics_sync_service
from app.worker.daily_rtk_sync_service import JOB_KEY as DAILY_RTK_JOB_KEY

router = APIRouter(
    prefix="/api/sync",
    tags=["sync"],
)


@router.post("/stock_basics/run")
async def run_stock_basics_sync(
    force: bool = False,
    _: dict = Depends(require_permissions(["admin.config.manage"])),
):
    try:
        service = get_basics_sync_service()
        result = await service.run_full_sync(force=force)
        return {"success": True, "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stock_basics/status")
async def get_stock_basics_status(
    _: dict = Depends(require_permissions(["admin.config.manage"])),
):
    service = get_basics_sync_service()
    status = await service.get_status()
    return {"success": True, "data": status}


@router.post("/quotes/run")
async def get_daily_rtk_sync_mode(
    _: dict = Depends(require_permissions(["admin.config.manage"])),
):
    try:
        return {
            "success": True,
            "data": {
                "mode": "scheduled_only",
                "cron": "*/15 9-15 * * 1-5",
            },
            "message": "实时行情仅通过 rt_k 定时主链落库，不再支持手动触发"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/quotes/status")
async def get_daily_rtk_sync_status(
    _: dict = Depends(require_permissions(["app.stocks.access"])),
):
    try:
        db = get_mongo_db()
        status = await db.sync_status.find_one({"job": DAILY_RTK_JOB_KEY}, {"_id": 0})
        if status is None:
            status = await db.sync_status.find_one({"job": "realtime_quotes_sync"}, {"_id": 0})
        if status is None:
            status = {
                "status": "not_run",
                "job": DAILY_RTK_JOB_KEY,
                "message": "rt_k 主链尚未执行"
            }
        return {"success": True, "data": status}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
