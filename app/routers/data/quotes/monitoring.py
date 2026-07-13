"""
监控API路由

提供监控数据查询接口
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query

from app.routers.core.auth import get_current_user
from app.core.response import ok
from app.services.data.quotes.quotes_monitor_service import get_quotes_monitor_service
import logging

logger = logging.getLogger("webapi")

router = APIRouter(prefix="/api/monitoring", tags=["监控"])


@router.get("/sync/statistics")
async def get_sync_statistics(
    job_name: Optional[str] = Query(None, description="任务名称"),
    hours: int = Query(24, description="统计时间范围（小时）", ge=1, le=168),
    current_user: dict = Depends(get_current_user)
):
    """
    获取同步任务统计信息
    
    - **job_name**: 任务名称（可选，不指定则返回所有任务）
    - **hours**: 统计时间范围（小时，默认24小时）
    
    返回：
    - 任务执行次数
    - 成功率
    - 平均耗时
    - 成功/失败数量
    """
    try:
        service = get_quotes_monitor_service()
        stats = await service.get_sync_statistics(job_name=job_name, hours=hours)
        
        return ok(
            data=stats,
            message=f"获取最近{hours}小时的同步统计"
        )
        
    except Exception as e:
        logger.error(f"❌ 获取同步统计失败: {e}")
        return ok(data={}, message=f"获取统计失败: {str(e)}")


@router.get("/quality/stock-daily-quotes")
async def check_stock_daily_quotes_quality(
    current_user: dict = Depends(get_current_user)
):
    """
    检查历史日线数据质量
    
    返回：
    - 总记录数
    - 缺失字段统计
    - 无效值统计
    - 质量分数（0-100）
    """
    try:
        service = get_quotes_monitor_service()
        metrics = await service.check_stock_daily_quotes_quality()
        
        return ok(
            data=metrics.to_dict(),
            message="历史日线数据质量检查完成"
        )
        
    except Exception as e:
        logger.error(f"❌ 数据质量检查失败: {e}")
        return ok(data={}, message=f"检查失败: {str(e)}")


@router.get("/quality/realtime-quotes")
async def check_realtime_quotes_quality(
    current_user: dict = Depends(get_current_user)
):
    """
    检查实时行情数据质量
    
    返回：
    - 总记录数
    - 缺失字段统计
    - 无效值统计
    - 重复记录数
    - 过期记录数
    - 质量分数（0-100）
    """
    try:
        service = get_quotes_monitor_service()
        metrics = await service.check_realtime_quotes_quality()
        
        return ok(
            data=metrics.to_dict(),
            message="实时行情数据质量检查完成"
        )
        
    except Exception as e:
        logger.error(f"❌ 数据质量检查失败: {e}")
        return ok(data={}, message=f"检查失败: {str(e)}")


@router.get("/report")
async def generate_monitoring_report(
    hours: int = Query(24, description="统计时间范围（小时）", ge=1, le=168),
    current_user: dict = Depends(get_current_user)
):
    """
    生成监控报告
    
    - **hours**: 统计时间范围（小时，默认24小时）
    
    返回完整的监控报告，包括：
    - 同步任务统计
    - 数据质量检查
    - 告警统计
    - 总体摘要
    """
    try:
        service = get_quotes_monitor_service()
        report = await service.generate_monitoring_report(hours=hours)
        
        return ok(
            data=report,
            message=f"监控报告生成完成（最近{hours}小时）"
        )
        
    except Exception as e:
        logger.error(f"❌ 生成监控报告失败: {e}")
        return ok(data={}, message=f"生成报告失败: {str(e)}")


@router.get("/alerts")
async def get_recent_alerts(
    hours: int = Query(24, description="时间范围（小时）", ge=1, le=168),
    severity: Optional[str] = Query(None, description="严重程度（high/medium/low）"),
    limit: int = Query(50, description="返回数量限制", ge=1, le=200),
    current_user: dict = Depends(get_current_user)
):
    """
    获取最近的告警
    
    - **hours**: 时间范围（小时，默认24小时）
    - **severity**: 严重程度过滤（high/medium/low，可选）
    - **limit**: 返回数量限制（默认50）
    
    返回告警列表，包括：
    - 告警类型
    - 严重程度
    - 告警消息
    - 详细信息
    - 创建时间
    """
    try:
        service = get_quotes_monitor_service()
        alerts = await service.get_recent_alerts(
            hours=hours,
            severity=severity,
            limit=limit
        )
        
        return ok(
            data={
                "total": len(alerts),
                "alerts": alerts
            },
            message=f"获取最近{hours}小时的告警"
        )
        
    except Exception as e:
        logger.error(f"❌ 获取告警失败: {e}")
        return ok(data={"total": 0, "alerts": []}, message=f"获取告警失败: {str(e)}")


@router.get("/health")
async def get_monitoring_health(
    current_user: dict = Depends(get_current_user)
):
    """
    获取监控系统健康状态
    
    返回：
    - 最近1小时的同步成功率
    - 数据质量分数
    - 告警数量
    - 整体健康状态
    """
    try:
        service = get_quotes_monitor_service()
        
        # 获取最近1小时的统计
        sync_stats = await service.get_sync_statistics(hours=1)
        
        # 计算平均成功率
        avg_success_rate = 0
        if sync_stats:
            avg_success_rate = sum(s["success_rate"] for s in sync_stats.values()) / len(sync_stats)
        
        # 获取数据质量
        daily_quality = await service.check_stock_daily_quotes_quality()
        realtime_quality = await service.check_realtime_quotes_quality()
        avg_quality_score = (daily_quality.quality_score + realtime_quality.quality_score) / 2
        
        # 获取告警数量
        alert_stats = await service._get_alert_statistics(hours=1)
        
        # 判断健康状态
        health_status = "healthy"
        if avg_success_rate < 80 or avg_quality_score < 80:
            health_status = "warning"
        if avg_success_rate < 50 or avg_quality_score < 50:
            health_status = "critical"
        
        return ok(
            data={
                "status": health_status,
                "avg_success_rate": round(avg_success_rate, 2),
                "avg_quality_score": round(avg_quality_score, 2),
                "total_alerts": alert_stats["total_alerts"],
                "high_severity_alerts": alert_stats["by_severity"].get("high", 0),
                "timestamp": service._get_db().client.server_info()["localTime"].isoformat()
            },
            message="监控系统健康状态"
        )
        
    except Exception as e:
        logger.error(f"❌ 获取健康状态失败: {e}")
        return ok(
            data={"status": "unknown"},
            message=f"获取健康状态失败: {str(e)}"
        )
