"""
实时行情主链服务

功能:
- 在交易时段内定时同步当天行情快照
- 使用 Tushare `rt_k` 获取全市场数据
- 写入 `stock_daily_quotes` 与 `sync_status`
"""
import logging
from typing import Optional
from datetime import datetime, timezone, timedelta
from app.utils.timezone import now_utc_naive

from app.core.database import get_database
from app.services.data.stock.stock_data_standardizer import StockDataStandardizer, StockDataValidator
from tradingagents.dataflows.providers.china.tushare import TushareProvider

logger = logging.getLogger(__name__)
JOB_KEY = "daily_rtk_sync"


class DailyRtkSyncService:
    """每日rt_k同步服务"""
    
    def __init__(self):
        self.tushare_provider = TushareProvider()
        self.standardizer = StockDataStandardizer()
        self.validator = StockDataValidator()
    
    async def sync_daily_quotes(self, trade_date: Optional[str] = None, force: bool = False):
        """
        同步当日行情数据
        
        Args:
            trade_date: 交易日期 (YYYY-MM-DD), None表示当前日期
            force: 是否强制执行(跳过交易日检查和数据存在检查)
        
        注意: 当前仅保留 Tushare `rt_k` 单一主链
        """
        # 确定交易日期
        if trade_date is None:
            cn_tz = timezone(timedelta(hours=8))
            now_cn = datetime.now(cn_tz)
            trade_date = now_cn.strftime("%Y-%m-%d")

        if not force and not self._is_trading_time():
            logger.info("⏸️ 当前不在A股连续竞价交易时段，跳过 rt_k 同步")
            return
        
        # 检查是否为交易日
        if not force and not await self.is_trading_day(trade_date):
            logger.info(f"⏭️  {trade_date} 不是交易日,跳过同步")
            return
        
        logger.info(f"🔄 开始同步 {trade_date} 的行情数据...")
        
        success = await self._sync_with_tushare_rtk(trade_date)
        if success:
            logger.info("✅ 使用 tushare 完成同步")
            return

        logger.error("❌ tushare rt_k 主链同步失败")
    
    async def _sync_with_tushare_rtk(self, trade_date: str) -> bool:
        """使用Tushare rt_k接口同步"""
        try:
            # 确保已连接（每次调用前重新检查，避免单例状态过期）
            if not self.tushare_provider.is_available():
                logger.info("🔄 Tushare 未连接，尝试建立连接...")
                connected = await self.tushare_provider.connect()
                if not connected:
                    logger.error("❌ Tushare 连接失败，跳过 rt_k 同步")
                    return False

            # 调用rt_k接口获取全市场数据
            quotes_dict = await self.tushare_provider.get_realtime_quotes_batch()
            
            if not quotes_dict:
                return False
            
            db = get_database()
            collection = db.stock_daily_quotes
            
            success_count = 0
            
            for symbol, quote_data in quotes_dict.items():
                try:
                    # 标准化数据
                    standardized = self.standardizer.standardize_tushare_rtk(
                        quote_data,
                        trade_date
                    )
                    
                    # 验证数据
                    if not self.validator.validate_quote(standardized):
                        continue
                    
                    # 写入数据库
                    await collection.update_one(
                        {
                            'symbol': standardized['symbol'],
                            'trade_date': standardized['trade_date'],
                            'period': standardized['period']
                        },
                        {'$set': standardized},
                        upsert=True
                    )
                    
                    success_count += 1
                    
                except Exception as e:
                    logger.warning(f"⚠️ {symbol} 处理失败: {e}")
                    continue
            
            logger.info(f"✅ Tushare rt_k同步完成: {success_count}/{len(quotes_dict)} 只股票")
            
            # 记录同步状态
            await self._record_sync_status(trade_date, 'tushare_rtk', success_count, len(quotes_dict))
            
            return success_count > 0
            
        except Exception as e:
            logger.error(f"❌ Tushare rt_k同步失败: {e}")
            return False
    
    async def is_trading_day(self, date_str: str) -> bool:
        """
        检查是否为交易日
        
        简单实现:周一到周五
        TODO: 可以接入交易日历API进行更精确的判断
        """
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return date_obj.weekday() < 5

    def _is_trading_time(self) -> bool:
        """判断当前是否位于A股连续竞价交易时段。"""
        cn_tz = timezone(timedelta(hours=8))
        now_cn = datetime.now(cn_tz)
        if now_cn.weekday() >= 5:
            return False

        current = now_cn.time()
        morning_start = datetime.strptime("09:30", "%H:%M").time()
        morning_end = datetime.strptime("11:30", "%H:%M").time()
        afternoon_start = datetime.strptime("13:00", "%H:%M").time()
        afternoon_end = datetime.strptime("15:00", "%H:%M").time()
        return (morning_start <= current <= morning_end) or (afternoon_start <= current <= afternoon_end)
    
    async def _record_sync_status(self, trade_date: str, source: str, success: int, total: int):
        """记录同步状态"""
        try:
            db = get_database()
            await db.sync_status.update_one(
                {'job': f'daily_quotes_{trade_date}'},
                {
                    '$set': {
                        'trade_date': trade_date,
                        'data_source': source,
                        'success_count': success,
                        'total_count': total,
                        'success_rate': success / total if total > 0 else 0,
                        'sync_time': now_utc_naive(),
                        'status': 'completed'
                    }
                },
                upsert=True
            )
            await db.sync_status.update_one(
                {'job': JOB_KEY},
                {
                    '$set': {
                        'trade_date': trade_date,
                        'data_source': source,
                        'success_count': success,
                        'total_count': total,
                        'success_rate': success / total if total > 0 else 0,
                        'sync_time': now_utc_naive(),
                        'status': 'completed'
                    }
                },
                upsert=True
            )
        except Exception as e:
            logger.error(f"❌ 记录同步状态失败: {e}")


# 全局实例
_daily_sync_service = None


def get_daily_sync_service() -> DailyRtkSyncService:
    """获取每日同步服务实例"""
    global _daily_sync_service
    if _daily_sync_service is None:
        _daily_sync_service = DailyRtkSyncService()
    return _daily_sync_service
