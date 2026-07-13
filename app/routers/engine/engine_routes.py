"""
智能投研 API 路由

提供：多维画像、概念搜索、多智能体分析、技术分析、任务管理。
"""

import logging
import time
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Request, Query, status

from app.core.database import get_mongo_db
from app.core.rbac import require_permissions
from app.models.unified_analysis import (
    ConceptSearchRequest,
    DeepAnalysisRequest,
    SmartSearchResolveRequest,
)
from app.models.analysis import SingleAnalysisRequest, AnalysisParameters
from app.services.engine.research_search_service import ResearchSearchService
from app.services.engine.unified_analysis_engine import UnifiedAnalysisEngine

logger = logging.getLogger(__name__)

# ========= 速率限制 =========

_RATE_LIMIT_WINDOW = 60
_RATE_LIMIT_MAX = 30
_rate_limit_store: dict = {}


def _check_rate_limit(client_ip: str) -> bool:
    now = time.time()
    window_start = now - _RATE_LIMIT_WINDOW
    record = _rate_limit_store.get(client_ip)
    if not record:
        _rate_limit_store[client_ip] = [now]
        return True
    record[:] = [t for t in record if t > window_start]
    if len(record) >= _RATE_LIMIT_MAX:
        return False
    record.append(now)
    return True


async def _rate_limit(request: Request):
    client_ip = request.client.host if request.client else "unknown"
    if not _check_rate_limit(client_ip):
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")


router = APIRouter(
    prefix="/api/engine",
    tags=["smart-analysis"],
)


def _normalize_task_owner(task: dict[str, Any]) -> str:
    owner = task.get("user_id", task.get("user"))
    return str(owner or "").strip()


async def _get_owned_task_or_404(task_id: str, current_user: dict) -> dict[str, Any]:
    db = get_mongo_db()
    task = await db.analysis_tasks.find_one({"task_id": str(task_id)})
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="task not found")

    if current_user.get("is_admin"):
        return task

    current_user_id = str(current_user.get("id", "")).strip()
    task_owner = _normalize_task_owner(task)
    if not current_user_id or current_user_id != task_owner:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

    return task


# ========= 多维画像 =========


@router.get("/quick-scan/{stock_code}", dependencies=[Depends(_rate_limit)])
async def quick_scan(
    stock_code: str,
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """快速扫描：返回单只股票的三维画像（舆情/基本面/技术面），< 2秒"""
    if not stock_code or len(stock_code) != 6 or not stock_code.isdigit():
        raise HTTPException(status_code=400, detail="股票代码必须为6位数字")
    try:
        db = get_mongo_db()
        engine = UnifiedAnalysisEngine(db)
        profile = await engine.quick_scan(stock_code)
        return profile.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"快速扫描失败 ({stock_code}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"扫描失败: {str(e)}")


# ========= 多智能体深度分析 =========


@router.post("/deep-analysis", dependencies=[Depends(_rate_limit)])
async def deep_analysis(
    request: DeepAnalysisRequest,
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """提交多智能体深度分析（异步），返回 task_id"""
    if not request.stock_code or len(request.stock_code) != 6:
        raise HTTPException(status_code=400, detail="股票代码必须为6位数字")
    try:
        db = get_mongo_db()
        engine = UnifiedAnalysisEngine(db)
        user_id = str(current_user.get("id", "")).strip()
        if not user_id:
            raise HTTPException(status_code=401, detail="user id missing")
        result = await engine.deep_analysis(
            stock_code=request.stock_code,
            analysis_mode="comprehensive",
            user_id=user_id,
            parameters=request.parameters,
        )
        return result.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"深度分析提交失败 ({request.stock_code}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"提交失败: {str(e)}")


# ========= 高级技术分析 =========


@router.post("/technical-analysis", dependencies=[Depends(_rate_limit)])
async def technical_analysis(
    request: DeepAnalysisRequest,
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """提交高级技术分析（异步），返回 task_id"""
    if not request.stock_code or len(request.stock_code) != 6:
        raise HTTPException(status_code=400, detail="股票代码必须为6位数字")
    try:
        db = get_mongo_db()
        engine = UnifiedAnalysisEngine(db)
        user_id = str(current_user.get("id", "")).strip()
        if not user_id:
            raise HTTPException(status_code=401, detail="user id missing")
        result = await engine.deep_analysis(
            stock_code=request.stock_code,
            analysis_mode="technical_only",
            user_id=user_id,
            parameters=request.parameters,
        )
        return result.model_dump()
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"技术分析提交失败 ({request.stock_code}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"提交失败: {str(e)}")


# ========= 任务管理 =========


@router.get("/tasks")
async def list_user_tasks(
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """获取用户的分析任务列表"""
    try:
        from app.services.analysis.simple_analysis_service import get_simple_analysis_service
        svc = get_simple_analysis_service()
        user_id = str(current_user.get("id", "")).strip()
        if not user_id:
            raise HTTPException(status_code=401, detail="user id missing")
        tasks = await svc.list_user_tasks(user_id=user_id, limit=50, offset=0)
        return {"tasks": tasks, "total": len(tasks)}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取任务列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取任务列表失败: {str(e)}")


@router.post("/tasks/{task_id}/stop")
async def stop_task(
    task_id: str,
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """停止运行中的分析任务"""
    try:
        await _get_owned_task_or_404(task_id, current_user)
        from app.services.analysis.simple_analysis_service import get_simple_analysis_service
        service = get_simple_analysis_service()
        ok = await service.cancel_task(task_id)
        return {"success": ok, "message": "任务已停止" if ok else "取消失败"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"停止任务失败 ({task_id}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"停止任务失败: {str(e)}")


@router.delete("/tasks/{task_id}")
async def delete_task(
    task_id: str,
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """删除已完成/失败的分析任务"""
    try:
        await _get_owned_task_or_404(task_id, current_user)
        db = get_mongo_db()
        delete_query: dict[str, Any] = {"task_id": str(task_id)}
        if not current_user.get("is_admin"):
            delete_query["$or"] = [
                {"user_id": str(current_user.get("id", "")).strip()},
                {"user": str(current_user.get("id", "")).strip()},
            ]
        result = await db.analysis_tasks.delete_one(delete_query)
        return {"success": result.deleted_count > 0, "message": "任务已删除" if result.deleted_count > 0 else "任务未找到"}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"删除任务失败 ({task_id}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"删除任务失败: {str(e)}")


# ========= 概念搜索 =========


@router.post("/research-search/resolve", dependencies=[Depends(_rate_limit)])
async def resolve_research_search(
    request: SmartSearchResolveRequest,
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """智能搜索解析：股票代码直通，其他输入统一走大模型解析行业候选。"""
    try:
        user_id = str(current_user.get("id", "")).strip()
        if not user_id:
            raise HTTPException(status_code=401, detail="user id missing")
        db = get_mongo_db()
        service = ResearchSearchService(db)
        result = await service.resolve_query(
            user_id=user_id,
            query=request.query,
            max_candidates=request.max_candidates,
        )
        return result
    except HTTPException:
        raise
    except ValueError as e:
        message = str(e)
        if "频繁" in message:
            raise HTTPException(status_code=429, detail=message)
        raise HTTPException(status_code=400, detail=message)
    except Exception as e:
        logger.error(f"智能搜索解析失败 ({request.query}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"智能搜索失败: {str(e)}")


@router.get("/research-search/industry-stocks", dependencies=[Depends(_rate_limit)])
async def get_research_industry_stocks(
    industry: str = Query(..., min_length=1, max_length=100, description="标准行业名称"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页大小"),
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """根据标准行业返回研究页股票列表。"""
    try:
        user_id = str(current_user.get("id", "")).strip()
        if not user_id:
            raise HTTPException(status_code=401, detail="user id missing")
        db = get_mongo_db()
        service = ResearchSearchService(db)
        result = await service.get_industry_stocks(
            user_id=user_id,
            industry=industry,
            page=page,
            page_size=page_size,
        )
        return result
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"获取行业股票失败 ({industry}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取行业股票失败: {str(e)}")


@router.post("/concept-to-stocks", dependencies=[Depends(_rate_limit)])
async def concept_to_stocks(
    request: ConceptSearchRequest,
    current_user: dict = Depends(require_permissions(["app.research.access"])),
):
    """概念搜索：输入概念/关键词，返回关联股票基础列表"""
    try:
        db = get_mongo_db()
        engine = UnifiedAnalysisEngine(db)
        result = await engine.concept_to_stocks(
            concept=request.concept,
            max_results=request.max_results,
        )
        return result
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"概念搜索失败 ({request.concept}): {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")
