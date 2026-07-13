"""
任务管理路由
负责任务列表、历史查询、删除、僵尸任务管理等
"""

import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import StreamingResponse

from app.routers.core.auth import get_current_user
from app.core.rbac import require_permissions
from app.services.analysis.simple_analysis_service import get_simple_analysis_service
from app.services.core.websocket_manager import get_websocket_manager
from app.services.user.quota.quota_service import quota_service
from app.core.database import get_mongo_db
from ._shared import safe_string, safe_number, safe_list, safe_dict

router = APIRouter()
logger = logging.getLogger("webapi")


def normalize_research_analysis_type(value: Any, fallback_payload: Optional[Dict[str, Any]] = None) -> str:
    text = safe_string(value, "").strip().lower()
    if text == "news":
        text = "sentiment"
    if text in {"multi_agent", "technical", "sentiment"}:
        return text
    if isinstance(fallback_payload, dict) and fallback_payload.get("comprehensive_report"):
        return "technical"
    return "multi_agent"


def normalize_research_result_payload(raw: Dict[str, Any], task_id: str) -> Dict[str, Any]:
    reports = safe_dict(raw.get("reports"))
    return {
        "analysis_id": safe_string(raw.get("analysis_id"), "unknown"),
        "task_id": safe_string(raw.get("task_id"), task_id),
        "stock_name": safe_string(raw.get("stock_name"), ""),
        "stock_code": safe_string(raw.get("stock_code") or raw.get("stock_symbol"), "UNKNOWN"),
        "analysis_type": normalize_research_analysis_type(raw.get("analysis_type"), raw.get("state")),
        "analysis_date": safe_string(raw.get("analysis_date"), "2025-08-20"),
        "summary": safe_string(raw.get("summary"), "分析摘要暂无"),
        "recommendation": safe_string(raw.get("recommendation"), "投资建议暂无"),
        "confidence_score": safe_number(raw.get("confidence_score"), 0.0),
        "risk_level": safe_string(raw.get("risk_level"), "中等"),
        "key_points": safe_list(raw.get("key_points")),
        "execution_time": safe_number(raw.get("execution_time"), 0),
        "tokens_used": safe_number(raw.get("tokens_used"), 0),
        "analysts": safe_list(raw.get("analysts")),
        "research_depth": safe_string(raw.get("research_depth"), "快速"),
        "detailed_analysis": safe_dict(raw.get("detailed_analysis")),
        "state": safe_dict(raw.get("state")),
        "decision": safe_dict(raw.get("decision")),
        "reports": reports,
        "memory": raw.get("memory"),
        "created_at": raw.get("created_at"),
        "completed_at": raw.get("completed_at"),
        "updated_at": raw.get("updated_at"),
    }


def format_memory_for_frontend(raw_memory: Optional[Dict[str, Any]], created_at: Optional[datetime] = None, stock_symbol: Optional[str] = None, user_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """
    将后端的记忆数据转换为前端期望的格式
    
    Args:
        raw_memory: 后端保存的原始记忆数据
        created_at: 当前分析的创建时间（用于计算时间间隔）
        stock_symbol: 股票代码（用于查询上次分析时间）
        user_id: 用户ID（用于查询上次分析时间）
    
    Returns:
        格式化后的记忆数据，如果没有记忆则返回 None
    """
    if not raw_memory:
        return None
    
    try:
        from app.utils.timezone import now_tz, ensure_timezone, now_utc_naive, get_tz
        from datetime import timedelta, datetime as dt
        from app.core.database import get_mongo_db
        import asyncio
        
        # 🔥 从数据库查询上次分析时间（而不是从 memory.previous_date 读取）
        previous_date_display = "未知"
        time_diff_minutes = 0
        
        if stock_symbol and user_id:
            try:
                # 同步查询数据库（因为这是同步函数）
                from app.core.database import get_mongo_db_sync

                db = get_mongo_db_sync()

                # 查询该股票的上一条分析记录（按创建时间倒序，排除当前记录）
                query = {
                    "stock_symbol": stock_symbol,
                    "user_id": user_id
                }

                # 如果有当前分析的创建时间，排除它
                if created_at:
                    query["created_at"] = {"$lt": created_at}

                previous_report = db.analysis_tasks.find_one(
                    query,
                    sort=[("created_at", -1)]
                )

                if previous_report:
                    previous_created_at = previous_report.get("created_at")
                    if previous_created_at:
                        # 🔥 确保时区信息（数据库中的 naive datetime 是 UTC 时间）
                        from app.utils.timezone import ensure_utc
                        
                        # 给 naive datetime 添加 UTC 时区
                        previous_dt_utc = ensure_utc(previous_created_at)
                        
                        # 转换为北京时间显示
                        previous_dt_beijing = previous_dt_utc.astimezone(get_tz())
                        previous_date_display = previous_dt_beijing.strftime("%Y-%m-%d %H:%M")
                        
                        # 🔥 计算时间间隔 - 直接使用 naive UTC 时间
                        if created_at:
                            time_diff = created_at - previous_dt_utc
                            time_diff_minutes = time_diff.total_seconds() / 60
                        else:
                            time_diff = now_utc_naive() - previous_dt_utc
                            time_diff_minutes = time_diff.total_seconds() / 60
                        
                        logger.info(f"🕐 [记忆格式化] 从数据库查询到上次分析: {previous_date_display} (北京时间), 时间间隔: {time_diff_minutes:.1f}分钟")
                else:
                    logger.info(f"ℹ️ [记忆格式化] 未找到上次分析记录（首次分析）")
                    
            except Exception as e:
                logger.warning(f"⚠️ 查询上次分析时间失败: {e}")
                # 回退到使用 memory 中的数据
                time_diff_minutes = raw_memory.get("time_diff_minutes", 0) or 0
        else:
            logger.warning(f"⚠️ 缺少 stock_symbol 或 user_id，无法查询上次分析时间")
            time_diff_minutes = raw_memory.get("time_diff_minutes", 0) or 0
        
        # 构建前端期望的记忆结构
        formatted_memory = {
            # 摘要信息
            "summary": f"上次分析判断为「{raw_memory.get('previous_action', '未知')}」，置信度 {int((raw_memory.get('previous_confidence', 0) or 0) * 100)}%",
            
            # 可信度评分
            "credibility_score": raw_memory.get("credibility_score", 0) or 0,
            
            # 时间信息
            "previous_date": previous_date_display,
            "time_diff_minutes": round(time_diff_minutes, 1),
            
            # 历史判断
            "previous_decision": {
                "action": raw_memory.get("previous_action", "未知"),
                "confidence": raw_memory.get("previous_confidence", 0) or 0,
                "reasoning": raw_memory.get("previous_reasoning", "")
            },
            
            # 实际表现
            "actual_performance": {
                "price_change_pct": raw_memory.get("stock_return", 0) or 0,
                "alpha": raw_memory.get("alpha", 0) or 0,
                "industry_return": raw_memory.get("industry_return"),
                "market_return": raw_memory.get("market_return")
            },
            
            # 纠偏模式
            "correction_mode": (raw_memory.get("credibility_score", 0) or 0) < 0.3,
            
            # 时间周期
            "time_horizon": raw_memory.get("time_horizon", "short"),
            
            # 仓位建议
            "position_advice": raw_memory.get("position_advice")
        }
        
        return formatted_memory
    except Exception as e:
        logger.error(f"❌ 格式化记忆数据失败: {e}")
        return None



@router.get("/tasks/{task_id}/result", response_model=Dict[str, Any])
async def get_task_result(
    task_id: str,
    user: dict = Depends(get_current_user)
):
    """获取分析任务结果"""
    try:
        logger.info(f"🔍 [RESULT] 获取任务结果: {task_id}")

        analysis_service = get_simple_analysis_service()
        task_status = await analysis_service.get_task_status(task_id)

        result_data = None

        if task_status and task_status.get('status') == 'completed':
            result_data = task_status.get('result_data')
            logger.info(f"📊 [RESULT] 从内存中获取到结果数据")
            
            # 🔥 格式化内存中的记忆数据
            if result_data and result_data.get('memory'):
                result_data['memory'] = format_memory_for_frontend(
                    result_data.get('memory'),
                    result_data.get('created_at'),
                    result_data.get('stock_symbol'),  # 🔥 传入股票代码
                    user["id"]  # 🔥 传入用户ID
                )
            if result_data:
                result_data["task_id"] = task_id
                result_data["stock_code"] = result_data.get("stock_code") or result_data.get("stock_symbol")
                result_data["stock_name"] = result_data.get("stock_name") or ""
                result_data["analysis_type"] = normalize_research_analysis_type(
                    result_data.get("analysis_type"),
                    result_data.get("state"),
                )

        if not result_data:
            # 从MongoDB查找
            logger.info(f"📊 [RESULT] 内存中未找到，尝试从MongoDB查找")
            db = get_mongo_db()

            uid_candidates: List[Any] = [user["id"]]
            try:
                from bson import ObjectId
                uid_candidates.append(str(user["id"]))
                if ObjectId.is_valid(str(user["id"])):
                    uid_candidates.append(ObjectId(str(user["id"])))
            except Exception:
                uid_candidates.append(str(user["id"]))

            report_query: Dict[str, Any] = {
                "task_id": task_id,
                "$or": [
                    {"user_id": {"$in": uid_candidates}},
                    {"user": {"$in": uid_candidates}},
                ],
            }
            mongo_candidates = await db.analysis_tasks.find(report_query).sort("created_at", -1).to_list(length=10)
            mongo_result = None

            for candidate in mongo_candidates:
                if (
                    candidate.get("analysis_id")
                    or candidate.get("reports")
                    or candidate.get("summary")
                    or candidate.get("decision")
                ):
                    mongo_result = candidate
                    break

            if not mongo_result and mongo_candidates:
                mongo_result = mongo_candidates[0]

            if mongo_result:
                logger.info(f"✅ [RESULT] 从MongoDB找到结果")
                persisted_result = mongo_result.get("result", {}) if isinstance(mongo_result.get("result"), dict) else {}
                
                # 🔥 格式化MongoDB中的记忆数据
                formatted_memory = format_memory_for_frontend(
                    mongo_result.get("memory"),
                    mongo_result.get("created_at"),
                    mongo_result.get("stock_symbol"),  # 🔥 传入股票代码
                    str(mongo_result.get("user_id"))  # 🔥 传入用户ID
                )
                
                result_data = {
                    "analysis_id": mongo_result.get("analysis_id") or persisted_result.get("analysis_id"),
                    "task_id": task_id,
                    "stock_name": mongo_result.get("stock_name") or persisted_result.get("stock_name"),
                    "stock_symbol": (
                        mongo_result.get("stock_symbol")
                        or mongo_result.get("stock_code")
                        or persisted_result.get("stock_symbol")
                        or persisted_result.get("stock_code")
                    ),
                    "stock_code": (
                        mongo_result.get("stock_code")
                        or mongo_result.get("stock_symbol")
                        or persisted_result.get("stock_code")
                        or persisted_result.get("stock_symbol")
                    ),
                    "analysis_type": mongo_result.get("analysis_type") or persisted_result.get("analysis_type"),
                    "analysis_date": mongo_result.get("analysis_date") or persisted_result.get("analysis_date"),
                    "summary": mongo_result.get("summary") or persisted_result.get("summary", ""),
                    "recommendation": mongo_result.get("recommendation") or persisted_result.get("recommendation", ""),
                    "confidence_score": mongo_result.get("confidence_score", persisted_result.get("confidence_score", 0.0)),
                    "risk_level": mongo_result.get("risk_level") or persisted_result.get("risk_level", "中等"),
                    "key_points": mongo_result.get("key_points") or persisted_result.get("key_points", []),
                    "execution_time": mongo_result.get("execution_time", persisted_result.get("execution_time", 0)),
                    "tokens_used": mongo_result.get("tokens_used", persisted_result.get("tokens_used", 0)),
                    "analysts": mongo_result.get("analysts") or persisted_result.get("analysts", []),
                    "research_depth": mongo_result.get("research_depth") or persisted_result.get("research_depth", "快速"),
                    "reports": mongo_result.get("reports") or persisted_result.get("reports", {}),
                    "detailed_analysis": mongo_result.get("detailed_analysis") or persisted_result.get("detailed_analysis", {}),
                    "state": mongo_result.get("state") or persisted_result.get("state", {}),
                    "created_at": mongo_result.get("created_at"),
                    "completed_at": mongo_result.get("completed_at"),
                    "updated_at": mongo_result.get("updated_at"),
                    "status": mongo_result.get("status", "completed"),
                    "decision": mongo_result.get("decision") or persisted_result.get("decision", {}),
                    "memory": formatted_memory,  # 🔥 使用格式化后的记忆数据
                    "source": "mongodb"
                }

        if not result_data:
            raise HTTPException(status_code=404, detail="分析结果不存在")

        # 处理reports字段
        if 'reports' not in result_data or not result_data['reports']:
            import os
            from pathlib import Path

            stock_symbol = result_data.get('stock_symbol') or result_data.get('stock_code')
            analysis_date_raw = result_data.get('analysis_date')
            analysis_date = str(analysis_date_raw)[:10] if analysis_date_raw else None

            loaded_reports = {}
            try:
                base_env = os.getenv('TRADINGAGENTS_RESULTS_DIR')
                project_root = Path.cwd()
                if base_env:
                    base_path = Path(base_env)
                    if not base_path.is_absolute():
                        base_path = project_root / base_env
                else:
                    base_path = project_root / 'results'

                candidate_dirs = []
                if stock_symbol and analysis_date:
                    candidate_dirs.append(base_path / stock_symbol / analysis_date / 'reports')
                    candidate_dirs.append(project_root / 'data' / 'analysis_results' / stock_symbol / analysis_date / 'reports')

                for d in candidate_dirs:
                    if d.exists() and d.is_dir():
                        for f in d.glob('*.md'):
                            try:
                                content = f.read_text(encoding='utf-8')
                                if content and content.strip():
                                    loaded_reports[f.stem] = content.strip()
                            except Exception:
                                pass
                
                if loaded_reports:
                    result_data['reports'] = loaded_reports
            except Exception as fs_err:
                logger.warning(f"⚠️ [RESULT] 从文件系统加载报告失败: {fs_err}")

        # 确保reports字段中的所有内容都是字符串类型
        if 'reports' in result_data and result_data['reports']:
            reports = result_data['reports']
            if isinstance(reports, dict):
                cleaned_reports = {}
                for key, value in reports.items():
                    if isinstance(value, str) and value.strip():
                        cleaned_reports[key] = value.strip()
                    elif value is not None:
                        str_value = str(value).strip()
                        if str_value:
                            cleaned_reports[key] = str_value
                result_data['reports'] = cleaned_reports

        final_result_data = normalize_research_result_payload(result_data, task_id)

        return {
            "success": True,
            "data": final_result_data,
            "message": "分析结果获取成功"
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ [RESULT] 获取任务结果失败: {e}")
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/tasks/all", response_model=Dict[str, Any])
async def list_all_tasks(
    user: dict = Depends(require_permissions(["admin.config.manage"])),
    status: Optional[str] = Query(None, description="任务状态过滤"),
    limit: int = Query(20, ge=1, le=100, description="返回数量限制"),
    offset: int = Query(0, ge=0, description="偏移量")
):
    """获取所有任务列表（不限用户）"""
    try:
        tasks = await get_simple_analysis_service().list_all_tasks(
            status=status,
            limit=limit,
            offset=offset
        )

        return {
            "success": True,
            "data": {
                "tasks": tasks,
                "total": len(tasks),
                "limit": limit,
                "offset": offset
            },
            "message": "任务列表获取成功"
        }
    except Exception as e:
        logger.error(f"❌ 获取任务列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/tasks", response_model=Dict[str, Any])
async def list_user_tasks(
    user: dict = Depends(get_current_user),
    status: Optional[str] = Query(None, description="任务状态过滤"),
    limit: int = Query(20, ge=1, le=100, description="返回数量限制"),
    offset: int = Query(0, ge=0, description="偏移量"),
    user_id: Optional[str] = Query(None, description="用户ID（仅管理员可用）"),
):
    """获取用户的任务列表"""
    try:
        if user.get("is_admin"):
            target_uid = str(user_id).strip() if user_id else ""
            if target_uid:
                tasks = await get_simple_analysis_service().list_user_tasks(
                    user_id=target_uid,
                    status=status,
                    limit=limit,
                    offset=offset,
                )
            else:
                tasks = await get_simple_analysis_service().list_all_tasks(
                    status=status,
                    limit=limit,
                    offset=offset,
                )
        else:
            tasks = await get_simple_analysis_service().list_user_tasks(
                user_id=user["id"],
                status=status,
                limit=limit,
                offset=offset,
            )

        return {
            "success": True,
            "data": {
                "tasks": tasks,
                "total": len(tasks),
                "limit": limit,
                "offset": offset
            },
            "message": "任务列表获取成功"
        }
    except Exception as e:
        logger.error(f"❌ 获取任务列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/user/history")
async def get_user_analysis_history(
    user: dict = Depends(get_current_user),
    status: Optional[str] = Query(None, description="任务状态过滤"),
    start_date: Optional[str] = Query(None, description="开始日期，YYYY-MM-DD"),
    end_date: Optional[str] = Query(None, description="结束日期，YYYY-MM-DD"),
    symbol: Optional[str] = Query(None, description="股票代码"),
    stock_code: Optional[str] = Query(None, description="股票代码(已废弃,使用symbol)"),
    market_type: Optional[str] = Query(None, description="市场类型"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页大小"),
    user_id: Optional[str] = Query(None, description="用户ID（仅管理员可用）"),
):
    """获取用户分析历史"""
    try:
        if user.get("is_admin"):
            target_uid = str(user_id).strip() if user_id else ""
            if target_uid:
                raw_tasks = await get_simple_analysis_service().list_user_tasks(
                    user_id=target_uid,
                    status=status,
                    limit=page_size,
                    offset=(page - 1) * page_size,
                )
            else:
                raw_tasks = await get_simple_analysis_service().list_all_tasks(
                    status=status,
                    limit=page_size,
                    offset=(page - 1) * page_size,
                )
        else:
            raw_tasks = await get_simple_analysis_service().list_user_tasks(
                user_id=user["id"],
                status=status,
                limit=page_size,
                offset=(page - 1) * page_size,
            )

        # 进行基础筛选
        def in_date_range(t: Optional[str]) -> bool:
            if not t:
                return True
            try:
                dt = datetime.fromisoformat(t.replace('Z', '+00:00')) if 'Z' in t else datetime.fromisoformat(t)
            except Exception:
                return True
            ok = True
            if start_date:
                try:
                    ok = ok and (dt.date() >= datetime.fromisoformat(start_date).date())
                except Exception:
                    pass
            if end_date:
                try:
                    ok = ok and (dt.date() <= datetime.fromisoformat(end_date).date())
                except Exception:
                    pass
            return ok

        query_symbol = symbol or stock_code

        filtered = []
        for x in raw_tasks:
            if query_symbol:
                task_symbol = x.get("symbol") or x.get("stock_code") or x.get("stock_symbol")
                if task_symbol not in [query_symbol]:
                    continue
            if market_type:
                params = x.get("parameters") or {}
                if params.get("market_type") != market_type:
                    continue
            t = x.get("start_time") or x.get("created_at")
            if not in_date_range(t):
                continue
            filtered.append(x)

        return {
            "success": True,
            "data": {
                "tasks": filtered,
                "total": len(filtered),
                "page": page,
                "page_size": page_size
            },
            "message": "历史查询成功"
        }
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.websocket("/ws/task/{task_id}")
async def websocket_task_progress(websocket: WebSocket, task_id: str):
    """WebSocket 端点：实时获取任务进度"""
    import json
    websocket_manager = get_websocket_manager()

    try:
        await websocket_manager.connect(websocket, task_id)

        await websocket.send_text(json.dumps({
            "type": "connection_established",
            "task_id": task_id,
            "message": "WebSocket 连接已建立"
        }))

        while True:
            try:
                data = await websocket.receive_text()
                logger.debug(f"📡 收到 WebSocket 消息: {data}")
            except WebSocketDisconnect:
                break
            except Exception as e:
                logger.warning(f"⚠️ WebSocket 消息处理错误: {e}")
                break

    except WebSocketDisconnect:
        logger.info(f"🔌 WebSocket 客户端断开连接: {task_id}")
    except Exception as e:
        logger.error(f"❌ WebSocket 连接错误: {e}")
    finally:
        await websocket_manager.disconnect(websocket, task_id)


@router.get("/admin/zombie-tasks")
async def get_zombie_tasks(
    max_running_hours: int = Query(default=2, ge=1, le=72, description="最大运行时长（小时）"),
    user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """获取僵尸任务列表（仅管理员）"""
    try:
        svc = get_simple_analysis_service()
        zombie_tasks = await svc.get_zombie_tasks(max_running_hours)

        return {
            "success": True,
            "data": zombie_tasks,
            "total": len(zombie_tasks),
            "max_running_hours": max_running_hours
        }
    except Exception as e:
        logger.error(f"❌ 获取僵尸任务失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取僵尸任务失败: {str(e)}")


@router.post("/admin/cleanup-zombie-tasks")
async def cleanup_zombie_tasks(
    max_running_hours: int = Query(default=2, ge=1, le=72, description="最大运行时长（小时）"),
    user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """清理僵尸任务（仅管理员）"""
    try:
        svc = get_simple_analysis_service()
        result = await svc.cleanup_zombie_tasks(max_running_hours)

        return {
            "success": True,
            "data": result,
            "message": f"已清理 {result.get('total_cleaned', 0)} 个僵尸任务"
        }
    except Exception as e:
        logger.error(f"❌ 清理僵尸任务失败: {e}")
        raise HTTPException(status_code=500, detail=f"清理僵尸任务失败: {str(e)}")


@router.post("/tasks/{task_id}/mark-failed")
async def mark_task_as_failed(
    task_id: str,
    user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """将指定任务标记为失败"""
    try:
        svc = get_simple_analysis_service()

        from app.services.system.cache.memory_state_manager import TaskStatus
        await svc.memory_manager.update_task_status(
            task_id=task_id,
            status=TaskStatus.FAILED,
            message="手动标记为失败",
            error_message="用户手动标记为失败"
        )

        db = get_mongo_db()

        try:
            task_doc = await db.analysis_tasks.find_one({"task_id": task_id})
            task_user_id = str((task_doc or {}).get("user_id") or "")
            if task_user_id:
                await quota_service.release_reservation(user_id=task_user_id, task_id=task_id)
        except Exception as e:
            logger.warning(f"⚠️ 标记失败时释放额度预扣失败(忽略): {e}")

        result = await db.analysis_tasks.update_one(
            {"task_id": task_id},
            {
                "$set": {
                    "status": "failed",
                    "last_error": "用户手动标记为失败",
                    "completed_at": now_utc_naive(),
                    "updated_at": now_utc_naive()
                }
            }
        )

        if result.modified_count > 0:
            return {"success": True, "message": "任务已标记为失败"}
        else:
            return {"success": True, "message": "任务未找到或已是失败状态"}
    except Exception as e:
        logger.error(f"❌ 标记任务失败: {e}")
        raise HTTPException(status_code=500, detail=f"标记任务失败: {str(e)}")


@router.delete("/tasks/{task_id}")
async def delete_task(
    task_id: str,
    user: dict = Depends(get_current_user)
):
    """删除指定任务"""
    try:
        svc = get_simple_analysis_service()

        db = get_mongo_db()
        task_doc = await db.analysis_tasks.find_one({"task_id": str(task_id)}, {"user_id": 1})
        if not task_doc:
            return {"success": True, "message": "任务未找到"}

        owner_id = str(task_doc.get("user_id") or "")
        if (not user.get("is_admin")) and owner_id and owner_id != str(user.get("id")):
            raise HTTPException(status_code=403, detail="forbidden")

        await svc.memory_manager.remove_task(task_id)

        delete_query: Dict[str, Any] = {"task_id": str(task_id)}
        if not user.get("is_admin"):
            delete_query["user_id"] = str(user.get("id"))
        result = await db.analysis_tasks.delete_one(delete_query)

        if result.deleted_count > 0:
            return {"success": True, "message": "任务已删除"}
        else:
            return {"success": True, "message": "任务未找到"}
    except Exception as e:
        logger.error(f"❌ 删除任务失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除任务失败: {str(e)}")


async def _build_report_from_raw_result(result: dict, parts: list):
    """从非标准结果结构构建 markdown 报告（技术分析等）"""
    comprehensive = result.get("comprehensive_report")
    if comprehensive and isinstance(comprehensive, dict):
        # 综合评分概览
        score = comprehensive.get("score")
        recommendation = comprehensive.get("recommendation", "")
        confidence = comprehensive.get("confidence")
        if score is not None:
            parts.append("## 综合评分")
            parts.append(f"- **评分**: {score}")
            if recommendation:
                parts.append(f"- **建议**: {recommendation}")
            if confidence is not None:
                parts.append(f"- **置信度**: {confidence}")
            parts.append("")

            # 各项得分
            sub_scores = []
            for key, label in [("technical_score", "技术面"), ("fundamental_score", "基本面"), ("sentiment_score", "舆情面")]:
                val = comprehensive.get(key)
                if val is not None:
                    sub_scores.append(f"- **{label}**: {val}")
            if sub_scores:
                parts.append("### 分项得分")
                parts.extend(sub_scores)
                parts.append("")

        # 买卖理由
        reasons = comprehensive.get("reasons", [])
        if reasons:
            parts.append("## 分析理由")
            for r in reasons:
                parts.append(f"- {r}")
            parts.append("")

        # 交易计划
        entry = comprehensive.get("entry_point")
        target = comprehensive.get("target_price")
        stop = comprehensive.get("stop_loss")
        holding = comprehensive.get("holding_period")
        if any(v is not None for v in [entry, target, stop, holding]):
            parts.append("## 交易计划")
            if entry is not None:
                parts.append(f"- **入场点**: {entry}")
            if target is not None:
                parts.append(f"- **目标价**: {target}")
            if stop is not None:
                parts.append(f"- **止损价**: {stop}")
            if holding:
                parts.append(f"- **持仓周期**: {holding}")
            parts.append("")

        # 风险提示
        warnings = comprehensive.get("risk_warnings", [])
        if warnings:
            parts.append("## 风险提示")
            for w in warnings:
                parts.append(f"- {w}")
            parts.append("")

        # 冲突与解决
        conflicts = comprehensive.get("conflicts", [])
        resolution = comprehensive.get("conflict_resolution")
        if conflicts or resolution:
            parts.append("## 多维度冲突分析")
            if conflicts:
                for c in conflicts:
                    parts.append(f"- {c}")
            if resolution:
                parts.append(f"\n**解决方案**: {resolution}")
            parts.append("")

        model = comprehensive.get("model_used", "")
        if model:
            parts.append(f"*模型: {model}*")
            parts.append("")


@router.get("/tasks/{task_id}/download")
async def download_task_report(
    task_id: str,
    format: str = Query("markdown", description="下载格式: markdown, json"),
    user: dict = Depends(get_current_user)
):
    """下载任务分析报告"""
    try:
        db = get_mongo_db()
        # 兼容 engine 路由使用 "default" 作为 user_id 的情况
        uid = user["id"]
        task = await db.analysis_tasks.find_one({
            "task_id": task_id,
            "user_id": {"$in": [uid, str(uid), "default"]}
        })

        if not task:
            raise HTTPException(status_code=404, detail="报告不存在")

        stock_symbol = task.get("stock_code", task.get("stock_symbol", "unknown"))
        stock_name = task.get("stock_name", stock_symbol)
        created_at = task.get("created_at")
        date_str = str(created_at)[:10] if created_at else "unknown"

        result = task.get("result") or task.get("result_data") or {}

        if format == "json":
            import json
            content = json.dumps(result, ensure_ascii=False, indent=2, default=str)
            filename = f"{stock_symbol}_分析报告_{date_str}.json"
            media_type = "application/json"
        else:
            reports = result.get("reports", {})
            parts = [f"# {stock_name}({stock_symbol}) 分析报告", f"**分析日期**: {date_str}", ""]
            if result.get("summary"):
                parts.append("## 摘要")
                parts.append(str(result["summary"]))
                parts.append("")

            if reports:
                # 多智能体分析格式
                for module_name, module_content in reports.items():
                    if isinstance(module_content, str) and module_content.strip():
                        parts.append(f"## {module_name}")
                        parts.append(module_content)
                        parts.append("")
            else:
                # 可能来自技术分析 / 其他模式
                await _build_report_from_raw_result(result, parts)
            content = "\n".join(parts)
            filename = f"{stock_symbol}_分析报告_{date_str}.md"
            media_type = "text/markdown"

        def generate():
            yield content.encode('utf-8')

        return StreamingResponse(
            generate(),
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 下载报告失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
