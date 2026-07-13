from fastapi import APIRouter, Depends

from app.core.rbac import require_permissions
from app.services.system.queue.queue_service import get_queue_service, QueueService

router = APIRouter()

@router.get("/stats")
async def queue_stats(
    user: dict = Depends(require_permissions(["admin.config.manage"])),
    svc: QueueService = Depends(get_queue_service),
):
    stats = await svc.stats()
    return {"user": user["id"], **stats}