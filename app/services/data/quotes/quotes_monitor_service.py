"""
股票行情数据监控服务

功能：
- 监控同步任务状态（成功率、耗时、数据完整性）
- 监控数据质量（缺失、异常）
- 生成监控报告
- 触发告警
"""
import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from app.utils.timezone import now_utc_naive
from dataclasses import dataclass, asdict

from app.core.database import get_mongo_db

logger = logging.getLogger(__name__)


@dataclass
class SyncMetrics:
    """同步指标"""
    job_name: str
    start_time: datetime
    end_time: Optional[datetime] = None
    status: str = "running"  # running, success, failed
    total_count: int = 0
    success_count: int = 0
    failed_count: int = 0
    duration_seconds: float = 0.0
    error_message: Optional[str] = None
    
    @property
    def success_rate(self) -> float:
        """成功率"""
        if self.total_count == 0:
            return 0.0
        return (self.success_count / self.total_count) * 100
    
    def to_dict(self) -> dict:
        """转换为字典"""
        data = asdict(self)
        data['success_rate'] = self.success_rate
        return data


@dataclass
class DataQualityMetrics:
    """数据质量指标"""
    collection_name: str
    check_time: datetime
    total_records: int = 0
    missing_fields: Dict[str, int] = None
    invalid_values: Dict[str, int] = None
    duplicate_records: int = 0
    outdated_records: int = 0
    quality_score: float = 100.0
    
    def __post_init__(self):
        if self.missing_fields is None:
            self.missing_fields = {}
        if self.invalid_values is None:
            self.invalid_values = {}
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return asdict(self)


class QuotesMonitorService:
    """股票行情监控服务"""
    
    def __init__(self):
        self.db = None
    
    def _get_db(self):
        """获取数据库连接"""
        if self.db is None:
            self.db = get_mongo_db()
        return self.db
    
    # ==================== 同步状态监控 ====================
    
    async def record_sync_start(self, job_name: str, total_count: int = 0) -> str:
        """
        记录同步任务开始
        
        Args:
            job_name: 任务名称
            total_count: 预计处理总数
            
        Returns:
            监控记录ID
        """
        db = self._get_db()
        
        metrics = SyncMetrics(
            job_name=job_name,
            start_time=now_utc_naive(),
            status="running",
            total_count=total_count
        )
        
        result = await db.sync_metrics.insert_one(metrics.to_dict())
        
        logger.info(f"📊 [监控] {job_name} 开始，预计处理 {total_count} 条")
        
        return str(result.inserted_id)
    
    async def record_sync_progress(
        self,
        record_id: str,
        success_count: int,
        failed_count: int
    ):
        """
        更新同步进度
        
        Args:
            record_id: 监控记录ID
            success_count: 成功数量
            failed_count: 失败数量
        """
        from bson import ObjectId
        db = self._get_db()
        
        await db.sync_metrics.update_one(
            {"_id": ObjectId(record_id)},
            {
                "$set": {
                    "success_count": success_count,
                    "failed_count": failed_count,
                    "updated_at": now_utc_naive()
                }
            }
        )
    
    async def record_sync_end(
        self,
        record_id: str,
        status: str,
        success_count: int,
        failed_count: int,
        error_message: Optional[str] = None
    ):
        """
        记录同步任务结束
        
        Args:
            record_id: 监控记录ID
            status: 最终状态（success/failed）
            success_count: 成功数量
            failed_count: 失败数量
            error_message: 错误信息
        """
        from bson import ObjectId
        db = self._get_db()
        
        # 获取开始时间
        record = await db.sync_metrics.find_one({"_id": ObjectId(record_id)})
        if not record:
            logger.error(f"❌ [监控] 找不到记录: {record_id}")
            return
        
        start_time = record.get("start_time")
        end_time = now_utc_naive()
        duration = (end_time - start_time).total_seconds()
        
        # 更新记录
        await db.sync_metrics.update_one(
            {"_id": ObjectId(record_id)},
            {
                "$set": {
                    "end_time": end_time,
                    "status": status,
                    "success_count": success_count,
                    "failed_count": failed_count,
                    "duration_seconds": duration,
                    "error_message": error_message
                }
            }
        )
        
        # 计算成功率
        total = success_count + failed_count
        success_rate = (success_count / total * 100) if total > 0 else 0
        
        # 记录日志
        job_name = record.get("job_name")
        if status == "success":
            logger.info(
                f"✅ [监控] {job_name} 完成，"
                f"成功率: {success_rate:.1f}%，"
                f"耗时: {duration:.2f}秒"
            )
        else:
            logger.error(
                f"❌ [监控] {job_name} 失败，"
                f"成功: {success_count}，失败: {failed_count}，"
                f"错误: {error_message}"
            )
        
        # 检查是否需要告警
        await self._check_sync_alert(
            job_name=job_name,
            status=status,
            success_rate=success_rate,
            duration=duration,
            error_message=error_message
        )
    
    async def get_sync_statistics(
        self,
        job_name: Optional[str] = None,
        hours: int = 24
    ) -> Dict[str, Any]:
        """
        获取同步统计信息
        
        Args:
            job_name: 任务名称（可选）
            hours: 统计时间范围（小时）
            
        Returns:
            统计信息
        """
        db = self._get_db()
        
        # 构建查询条件
        query = {
            "start_time": {"$gte": now_utc_naive() - timedelta(hours=hours)}
        }
        if job_name:
            query["job_name"] = job_name
        
        # 聚合统计
        pipeline = [
            {"$match": query},
            {"$group": {
                "_id": "$job_name",
                "total_runs": {"$sum": 1},
                "success_runs": {
                    "$sum": {"$cond": [{"$eq": ["$status", "success"]}, 1, 0]}
                },
                "failed_runs": {
                    "$sum": {"$cond": [{"$eq": ["$status", "failed"]}, 1, 0]}
                },
                "avg_duration": {"$avg": "$duration_seconds"},
                "max_duration": {"$max": "$duration_seconds"},
                "min_duration": {"$min": "$duration_seconds"},
                "total_success": {"$sum": "$success_count"},
                "total_failed": {"$sum": "$failed_count"}
            }}
        ]
        
        stats = {}
        async for doc in db.sync_metrics.aggregate(pipeline):
            job = doc["_id"]
            total_runs = doc["total_runs"]
            success_runs = doc["success_runs"]
            
            stats[job] = {
                "total_runs": total_runs,
                "success_runs": success_runs,
                "failed_runs": doc["failed_runs"],
                "success_rate": (success_runs / total_runs * 100) if total_runs > 0 else 0,
                "avg_duration": round(doc["avg_duration"], 2) if doc["avg_duration"] else 0,
                "max_duration": round(doc["max_duration"], 2) if doc["max_duration"] else 0,
                "min_duration": round(doc["min_duration"], 2) if doc["min_duration"] else 0,
                "total_success": doc["total_success"],
                "total_failed": doc["total_failed"]
            }
        
        return stats
    
    # ==================== 数据质量监控 ====================
    
    async def check_data_quality(
        self,
        collection_name: str,
        required_fields: List[str]
    ) -> DataQualityMetrics:
        """
        检查数据质量
        
        Args:
            collection_name: 集合名称
            required_fields: 必需字段列表
            
        Returns:
            数据质量指标
        """
        db = self._get_db()
        collection = db[collection_name]
        
        metrics = DataQualityMetrics(
            collection_name=collection_name,
            check_time=now_utc_naive()
        )
        
        # 统计总记录数
        metrics.total_records = await collection.count_documents({})
        
        if metrics.total_records == 0:
            logger.warning(f"⚠️ [监控] {collection_name} 集合为空")
            metrics.quality_score = 0.0
            return metrics
        
        # 检查缺失字段
        for field in required_fields:
            missing_count = await collection.count_documents({
                field: {"$exists": False}
            })
            if missing_count > 0:
                metrics.missing_fields[field] = missing_count
        
        # 检查无效值（None、空字符串、0等）
        for field in required_fields:
            invalid_count = await collection.count_documents({
                "$or": [
                    {field: None},
                    {field: ""},
                    {field: 0}
                ]
            })
            if invalid_count > 0:
                metrics.invalid_values[field] = invalid_count
        
        # 检查重复记录（针对最新日线快照）
        if collection_name == "stock_daily_quotes":
            pipeline = [
                {"$match": {"period": "daily"}},
                {"$group": {
                    "_id": {
                        "symbol": "$symbol",
                        "trade_date": "$trade_date",
                    },
                    "count": {"$sum": 1}
                }},
                {"$match": {"count": {"$gt": 1}}}
            ]
            duplicates = await collection.aggregate(pipeline).to_list(length=None)
            metrics.duplicate_records = len(duplicates)
        
        # 检查过期记录（超过24小时未更新）
        if "updated_at" in required_fields:
            outdated_time = now_utc_naive() - timedelta(hours=24)
            metrics.outdated_records = await collection.count_documents({
                "updated_at": {"$lt": outdated_time}
            })
        
        # 计算质量分数
        metrics.quality_score = self._calculate_quality_score(metrics)
        
        # 记录到数据库
        await db.data_quality_metrics.insert_one(metrics.to_dict())
        
        # 记录日志
        logger.info(
            f"📊 [监控] {collection_name} 数据质量检查完成，"
            f"质量分数: {metrics.quality_score:.1f}，"
            f"总记录: {metrics.total_records}"
        )
        
        # 检查是否需要告警
        await self._check_quality_alert(metrics)
        
        return metrics
    
    def _calculate_quality_score(self, metrics: DataQualityMetrics) -> float:
        """
        计算数据质量分数（0-100）
        
        扣分规则：
        - 缺失字段：每个字段扣5分
        - 无效值：每个字段扣3分
        - 重复记录：扣10分
        - 过期记录：超过10%扣20分
        """
        score = 100.0
        
        # 缺失字段扣分
        score -= len(metrics.missing_fields) * 5
        
        # 无效值扣分
        score -= len(metrics.invalid_values) * 3
        
        # 重复记录扣分
        if metrics.duplicate_records > 0:
            score -= 10
        
        # 过期记录扣分
        if metrics.total_records > 0:
            outdated_rate = metrics.outdated_records / metrics.total_records
            if outdated_rate > 0.1:  # 超过10%
                score -= 20
        
        return max(0.0, score)
    
    async def check_stock_daily_quotes_quality(self) -> DataQualityMetrics:
        """检查历史日线数据质量"""
        required_fields = [
            "symbol", "trade_date", "open", "high", "low", "close",
            "volume", "amount", "data_source"
        ]
        return await self.check_data_quality("stock_daily_quotes", required_fields)
    
    async def check_realtime_quotes_quality(self) -> DataQualityMetrics:
        """检查最新日线快照质量"""
        required_fields = [
            "symbol", "trade_date", "close", "open", "high", "low",
            "volume", "amount", "updated_at"
        ]
        return await self.check_data_quality("stock_daily_quotes", required_fields)
    
    # ==================== 监控报告 ====================
    
    async def generate_monitoring_report(self, hours: int = 24) -> Dict[str, Any]:
        """
        生成监控报告
        
        Args:
            hours: 统计时间范围（小时）
            
        Returns:
            监控报告
        """
        logger.info(f"📊 [监控] 生成监控报告（最近{hours}小时）")
        
        # 同步统计
        sync_stats = await self.get_sync_statistics(hours=hours)
        
        # 数据质量检查
        daily_quality = await self.check_stock_daily_quotes_quality()
        realtime_quality = await self.check_realtime_quotes_quality()
        
        # 告警统计
        alert_stats = await self._get_alert_statistics(hours=hours)
        
        report = {
            "report_time": now_utc_naive().isoformat(),
            "time_range_hours": hours,
            "sync_statistics": sync_stats,
            "data_quality": {
                "stock_daily_quotes": daily_quality.to_dict(),
                "latest_daily_snapshot": realtime_quality.to_dict()
            },
            "alerts": alert_stats,
            "summary": {
                "total_sync_runs": sum(s["total_runs"] for s in sync_stats.values()),
                "avg_success_rate": sum(s["success_rate"] for s in sync_stats.values()) / len(sync_stats) if sync_stats else 0,
                "avg_quality_score": (daily_quality.quality_score + realtime_quality.quality_score) / 2,
                "total_alerts": alert_stats["total_alerts"]
            }
        }
        
        # 保存报告
        db = self._get_db()
        await db.monitoring_reports.insert_one(report)
        
        logger.info(
            f"✅ [监控] 报告生成完成，"
            f"平均成功率: {report['summary']['avg_success_rate']:.1f}%，"
            f"平均质量分数: {report['summary']['avg_quality_score']:.1f}"
        )
        
        return report
    
    # ==================== 告警机制 ====================
    
    async def _check_sync_alert(
        self,
        job_name: str,
        status: str,
        success_rate: float,
        duration: float,
        error_message: Optional[str] = None
    ):
        """检查同步告警"""
        alerts = []
        
        # 同步失败告警
        if status == "failed":
            alerts.append({
                "type": "sync_failed",
                "severity": "high",
                "message": f"同步任务失败: {job_name}",
                "details": error_message
            })
        
        # 成功率低告警
        if success_rate < 80:
            alerts.append({
                "type": "low_success_rate",
                "severity": "medium",
                "message": f"同步成功率过低: {job_name} ({success_rate:.1f}%)",
                "details": f"成功率低于80%阈值"
            })
        
        # 性能异常告警（耗时超过5分钟）
        if duration > 300:
            alerts.append({
                "type": "slow_sync",
                "severity": "low",
                "message": f"同步耗时过长: {job_name} ({duration:.1f}秒)",
                "details": f"耗时超过5分钟阈值"
            })
        
        # 记录告警
        for alert in alerts:
            await self._record_alert(job_name, alert)
    
    async def _check_quality_alert(self, metrics: DataQualityMetrics):
        """检查数据质量告警"""
        alerts = []
        
        # 质量分数低告警
        if metrics.quality_score < 80:
            alerts.append({
                "type": "low_quality_score",
                "severity": "medium",
                "message": f"数据质量分数过低: {metrics.collection_name} ({metrics.quality_score:.1f})",
                "details": f"质量分数低于80分阈值"
            })
        
        # 缺失字段告警
        if metrics.missing_fields:
            alerts.append({
                "type": "missing_fields",
                "severity": "high",
                "message": f"数据缺失字段: {metrics.collection_name}",
                "details": f"缺失字段: {list(metrics.missing_fields.keys())}"
            })
        
        # 重复记录告警
        if metrics.duplicate_records > 0:
            alerts.append({
                "type": "duplicate_records",
                "severity": "medium",
                "message": f"发现重复记录: {metrics.collection_name}",
                "details": f"重复记录数: {metrics.duplicate_records}"
            })
        
        # 过期记录告警
        if metrics.total_records > 0:
            outdated_rate = metrics.outdated_records / metrics.total_records
            if outdated_rate > 0.1:
                alerts.append({
                    "type": "outdated_records",
                    "severity": "low",
                    "message": f"过期记录过多: {metrics.collection_name}",
                    "details": f"过期记录占比: {outdated_rate*100:.1f}%"
                })
        
        # 记录告警
        for alert in alerts:
            await self._record_alert(metrics.collection_name, alert)
    
    async def _record_alert(self, source: str, alert: Dict[str, Any]):
        """记录告警"""
        db = self._get_db()
        
        alert_record = {
            "source": source,
            "type": alert["type"],
            "severity": alert["severity"],
            "message": alert["message"],
            "details": alert.get("details"),
            "created_at": now_utc_naive(),
            "resolved": False
        }
        
        await db.monitoring_alerts.insert_one(alert_record)
        
        # 记录日志
        severity_emoji = {
            "high": "🔴",
            "medium": "🟡",
            "low": "🟢"
        }
        emoji = severity_emoji.get(alert["severity"], "⚠️")
        
        logger.warning(
            f"{emoji} [告警] {alert['message']} - {alert.get('details', '')}"
        )
    
    async def _get_alert_statistics(self, hours: int = 24) -> Dict[str, Any]:
        """获取告警统计"""
        db = self._get_db()
        
        query = {
            "created_at": {"$gte": now_utc_naive() - timedelta(hours=hours)}
        }
        
        # 总告警数
        total_alerts = await db.monitoring_alerts.count_documents(query)
        
        # 按严重程度统计
        pipeline = [
            {"$match": query},
            {"$group": {
                "_id": "$severity",
                "count": {"$sum": 1}
            }}
        ]
        
        severity_stats = {}
        async for doc in db.monitoring_alerts.aggregate(pipeline):
            severity_stats[doc["_id"]] = doc["count"]
        
        # 按类型统计
        pipeline = [
            {"$match": query},
            {"$group": {
                "_id": "$type",
                "count": {"$sum": 1}
            }}
        ]
        
        type_stats = {}
        async for doc in db.monitoring_alerts.aggregate(pipeline):
            type_stats[doc["_id"]] = doc["count"]
        
        return {
            "total_alerts": total_alerts,
            "by_severity": severity_stats,
            "by_type": type_stats
        }
    
    async def get_recent_alerts(
        self,
        hours: int = 24,
        severity: Optional[str] = None,
        limit: int = 50
    ) -> List[Dict[str, Any]]:
        """
        获取最近的告警
        
        Args:
            hours: 时间范围（小时）
            severity: 严重程度过滤（high/medium/low）
            limit: 返回数量限制
            
        Returns:
            告警列表
        """
        db = self._get_db()
        
        query = {
            "created_at": {"$gte": now_utc_naive() - timedelta(hours=hours)}
        }
        if severity:
            query["severity"] = severity
        
        cursor = db.monitoring_alerts.find(query).sort("created_at", -1).limit(limit)
        
        alerts = []
        async for doc in cursor:
            doc["_id"] = str(doc["_id"])
            alerts.append(doc)
        
        return alerts


# 全局实例
_monitor_service: Optional[QuotesMonitorService] = None


def get_quotes_monitor_service() -> QuotesMonitorService:
    """获取监控服务实例"""
    global _monitor_service
    if _monitor_service is None:
        _monitor_service = QuotesMonitorService()
    return _monitor_service
