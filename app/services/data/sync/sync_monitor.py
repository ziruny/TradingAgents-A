"""
同步监控服务

提供同步状态监控和统计功能：
- 监控同步状态
- 统计同步成功率
- 统计最新交易日覆盖率
"""
import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


class SyncMonitor:
    """
    同步监控器
    
    功能：
    - 监控同步状态
    - 统计最近7天的同步成功率
    - 统计最新交易日覆盖率
    """
    
    def __init__(self, db: AsyncIOMotorDatabase):
        """
        Args:
            db: MongoDB数据库实例
        """
        self.db = db
    
    async def monitor_sync_status(
        self,
        days: int = 7
    ) -> Dict:
        """
        监控同步状态
        
        Args:
            days: 统计最近N天的数据（默认7天）
            
        Returns:
            监控报告字典，包含：
            - success_rate: 同步成功率
            - latest_trade_date_coverage: 最新交易日覆盖率
            - recent_syncs: 最近的同步记录
            - failed_syncs: 失败的同步记录
        """
        logger.info(f"📊 [STATS] 开始监控同步状态（最近{days}天）")
        
        # 计算时间范围
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # 获取同步记录
        sync_records = await self._get_sync_records(start_date, end_date)
        
        # 计算成功率
        success_rate = await self._calculate_success_rate(sync_records)
        
        latest_trade_date_coverage = await self._calculate_latest_trade_date_coverage()
        
        # 获取失败的同步记录
        failed_syncs = [
            record for record in sync_records
            if record.get('status') == 'failed'
        ]
        
        report = {
            'period': {
                'start_date': start_date.isoformat(),
                'end_date': end_date.isoformat(),
                'days': days
            },
            'success_rate': success_rate,
            'latest_trade_date_coverage': latest_trade_date_coverage,
            'total_syncs': len(sync_records),
            'failed_syncs_count': len(failed_syncs),
            'failed_syncs': failed_syncs[:10],  # 只返回前10条失败记录
            'recent_syncs': sync_records[:10]  # 只返回前10条最近记录
        }
        
        logger.info(
            f"📊 [STATS] 同步监控完成: "
            f"成功率={success_rate['percentage']:.1f}%, "
            f"总同步次数={len(sync_records)}, "
            f"失败次数={len(failed_syncs)}"
        )
        
        return report
    
    async def _get_sync_records(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> List[Dict]:
        """
        获取同步记录
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            同步记录列表
        """
        try:
            # 查询 sync_status 集合
            cursor = self.db.sync_status.find({
                'updated_at': {
                    '$gte': start_date,
                    '$lte': end_date
                }
            }).sort('updated_at', -1)
            
            records = await cursor.to_list(length=None)
            
            logger.debug(f"💾 [DB] 获取到 {len(records)} 条同步记录")
            
            return records
            
        except Exception as e:
            logger.error(f"❌ [ERROR] 获取同步记录失败: {e}")
            return []
    
    async def _calculate_success_rate(
        self,
        sync_records: List[Dict]
    ) -> Dict:
        """
        计算同步成功率
        
        Args:
            sync_records: 同步记录列表
            
        Returns:
            成功率统计字典
        """
        if not sync_records:
            return {
                'total': 0,
                'success': 0,
                'failed': 0,
                'percentage': 0.0
            }
        
        total = len(sync_records)
        success = sum(
            1 for record in sync_records
            if record.get('status') == 'success'
        )
        failed = total - success
        percentage = (success / total * 100) if total > 0 else 0.0
        
        return {
            'total': total,
            'success': success,
            'failed': failed,
            'percentage': percentage
        }
    
    async def _calculate_latest_trade_date_coverage(self) -> Dict:
        """
        统计最新交易日覆盖率
        
        Returns:
            最新交易日覆盖率字典
        """
        try:
            total_stocks = await self.db.stock_basic_info.count_documents({})
            if total_stocks == 0:
                logger.warning("⚠️ [WARNING] 没有找到股票基础信息")
                return {}

            latest_doc = await self.db.stock_daily_quotes.find_one(
                {"period": "daily"},
                {"trade_date": 1, "_id": 0},
                sort=[("trade_date", -1)]
            )
            if latest_doc is None:
                return {}

            trade_date = latest_doc["trade_date"]
            count = await self.db.stock_daily_quotes.count_documents({
                "period": "daily",
                "trade_date": trade_date,
            })
            return {
                "trade_date": trade_date,
                "count": count,
                "percentage": (count / total_stocks * 100) if total_stocks > 0 else 0.0,
            }
            
        except Exception as e:
            logger.error(f"❌ [ERROR] 计算最新交易日覆盖率失败: {e}")
            return {}
    
    async def get_latest_sync_status(self, job: str) -> Optional[Dict]:
        """
        获取最新的同步状态
        
        Args:
            job: 任务名称（如 "daily_rtk_sync"）
            
        Returns:
            最新的同步状态记录，如果不存在则返回 None
        """
        try:
            record = await self.db.sync_status.find_one(
                {'job': job},
                sort=[('updated_at', -1)]
            )
            
            if record:
                logger.debug(f"💾 [DB] 获取到最新同步状态: {job}")
            else:
                logger.debug(f"💾 [DB] 未找到同步状态: {job}")
            
            return record
            
        except Exception as e:
            logger.error(f"❌ [ERROR] 获取最新同步状态失败: {e}")
            return None
    
    async def get_failed_stocks(
        self,
        days: int = 7,
        limit: int = 100
    ) -> List[Dict]:
        """
        获取最近失败的股票列表
        
        Args:
            days: 统计最近N天的数据（默认7天）
            limit: 返回的最大记录数（默认100）
            
        Returns:
            失败的股票列表
        """
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)
            
            # 查询失败的同步记录
            cursor = self.db.sync_status.find({
                'status': 'failed',
                'updated_at': {
                    '$gte': start_date,
                    '$lte': end_date
                }
            }).sort('updated_at', -1).limit(limit)
            
            failed_stocks = await cursor.to_list(length=limit)
            
            logger.info(
                f"📊 [STATS] 获取到 {len(failed_stocks)} 只失败的股票"
            )
            
            return failed_stocks
            
        except Exception as e:
            logger.error(f"❌ [ERROR] 获取失败股票列表失败: {e}")
            return []


# 日志格式常量
class LogFormat:
    """统一日志格式"""
    
    SUCCESS = "✅ [SUCCESS]"
    WARNING = "⚠️ [WARNING]"
    ERROR = "❌ [ERROR]"
    SYNC = "🔄 [SYNC]"
    STATS = "📊 [STATS]"
    DB = "💾 [DB]"
    
    @staticmethod
    def success(msg: str) -> str:
        """成功日志"""
        return f"{LogFormat.SUCCESS} {msg}"
    
    @staticmethod
    def warning(msg: str) -> str:
        """警告日志"""
        return f"{LogFormat.WARNING} {msg}"
    
    @staticmethod
    def error(msg: str) -> str:
        """错误日志"""
        return f"{LogFormat.ERROR} {msg}"
    
    @staticmethod
    def sync(msg: str) -> str:
        """同步日志"""
        return f"{LogFormat.SYNC} {msg}"
    
    @staticmethod
    def stats(msg: str) -> str:
        """统计日志"""
        return f"{LogFormat.STATS} {msg}"
    
    @staticmethod
    def db(msg: str) -> str:
        """数据库日志"""
        return f"{LogFormat.DB} {msg}"
