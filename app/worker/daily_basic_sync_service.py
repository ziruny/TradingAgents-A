"""
每日指标同步服务（daily_basic 接口）

功能:
- 工作日 9:30-23:30 每个半点执行一次
- 使用 Tushare daily_basic 接口获取市值、PE、PB等指标数据
- 只更新市值相关字段（total_mv/circ_mv/pe/pb/turnover_rate等）
- 不覆盖价格字段（由 daily 和 rt_k 主链同步任务负责）
- 全天执行，确保舆情监控能实时获取市值数据
"""
import asyncio
import logging
from typing import Optional, List
from datetime import datetime, timedelta
import math
import pandas as pd
from app.utils.timezone import now_tz, now_utc_naive

from app.core.database import get_database
from app.services.data.stock.stock_data_standardizer import StockDataStandardizer
from app.services.engine.cache_invalidation import invalidate_quick_scan_cache

logger = logging.getLogger(__name__)


DAILY_BASIC_OPTIONAL_FIELDS = [
    'total_mv',
    'circ_mv',
    'pe',
    'pe_ttm',
    'pb',
    'pb_mrq',
    'ps',
    'ps_ttm',
    'dv_ratio',
    'dv_ttm',
    'turnover_rate',
    'turnover_rate_f',
    'volume_ratio',
    'total_share',
    'float_share',
    'free_share',
]

DAILY_BASIC_FULL_REFRESH_FIELDS = (
    "ts_code,trade_date,total_mv,circ_mv,pe,pe_ttm,pb,pb_mrq,ps,ps_ttm,"
    "dv_ratio,dv_ttm,turnover_rate,turnover_rate_f,volume_ratio,"
    "total_share,float_share,free_share"
)

DAILY_BASIC_FULL_REFRESH_READY_HOUR = 17
DAILY_BASIC_FULL_REFRESH_READY_MINUTE = 5


def _is_valid_sync_value(value) -> bool:
    if value is None:
        return False
    try:
        if pd.isna(value):
            return False
    except Exception:
        pass
    if isinstance(value, (float, int)) and not math.isfinite(float(value)):
        return False
    return True


def _build_daily_basic_set_fields(row_dict: dict) -> dict:
    update_fields = {}
    for field in DAILY_BASIC_OPTIONAL_FIELDS:
        if field not in row_dict:
            continue
        value = row_dict.get(field)
        if not _is_valid_sync_value(value):
            continue
        update_fields[field] = value
    update_fields['updated_at'] = now_utc_naive()
    return update_fields


class DailyBasicSyncService:
    """每日指标同步服务（daily_basic 接口）"""
    
    def __init__(self):
        self.standardizer = StockDataStandardizer()
        self._provider = None

    async def _get_provider(self):
        """获取已连接的 Tushare Provider（懒加载）"""
        from tradingagents.dataflows.providers.china.tushare import TushareProvider
        if self._provider is None or not self._provider.is_available():
            provider = TushareProvider()
            connected = await provider.connect()
            if not connected:
                raise RuntimeError("Tushare Provider 连接失败，请检查 Token 配置")
            self._provider = provider
        return self._provider
    
    async def sync_daily_basic(self, trade_date: Optional[str] = None, backfill: bool = True, force: bool = False):
        """
        同步每日指标数据（daily_basic 接口）
        
        策略：
        1. 使用数据源管理器的 get_china_daily_basic_unified_async() 获取数据
        2. 支持优先级降级（Tushare）
        3. 只更新市值相关字段（total_mv/circ_mv/pe/pb/turnover_rate等）
        4. 不覆盖价格字段
        5. 确保当天只有一条记录
        6. 自动补全缺失的交易日数据
        
        Args:
            trade_date: 交易日期（YYYY-MM-DD），None表示最新交易日
            backfill: 是否自动补全缺失日期
            force: 是否强制执行（跳过数据存在检查）
        """
        try:
            # 1. 确定交易日期
            if trade_date is None:
                from tradingagents.dataflows.data_source_manager import find_latest_trade_date_unified_async
                trade_date_str = await find_latest_trade_date_unified_async()
                if not trade_date_str:
                    logger.error("无法获取最新交易日期")
                    return
                
                # 已经是 YYYY-MM-DD 格式 (find_latest_trade_date_unified_async 保证了这一点)
                trade_date = trade_date_str
            
            # 🔥 自动补全逻辑（无论 trade_date 是否由外部传入都执行）
            if backfill:
                missing_dates = await self._get_missing_trade_dates(trade_date)
                if missing_dates:
                    logger.info(f"🔍 发现 {len(missing_dates)} 个缺失的每日指标交易日: {missing_dates}")
                    for m_date in missing_dates:
                        logger.info(f"⏳ 正在补全每日指标缺失日期: {m_date}")
                        try:
                            # 递归调用，但关闭 backfill 避免无限循环
                            await self.sync_daily_basic(trade_date=m_date, backfill=False, force=False)
                        except Exception as e:
                            logger.error(f"❌ 补全日期 {m_date} 失败: {e}")
            
            # 检查当天市值数据是否已存在（如果不是强制执行）
            if not force:
                db = get_database()
                existing_count = await db.stock_daily_quotes.count_documents({
                    "trade_date": trade_date,
                    "total_mv": {"$ne": None, "$exists": True}
                })
                
                # 只有当已同步数量超过 4000 只时才认为数据完整，避免部分同步后永久跳过
                if existing_count >= 4000:
                    logger.info(f"✅ {trade_date} 的市值数据已存在 ({existing_count} 只股票)，跳过同步")
                    return
                elif existing_count > 0:
                    logger.info(f"⚠️ {trade_date} 的市值数据不完整 ({existing_count} 只股票)，继续补全同步")
            
            logger.info(f"🔄 开始同步 {trade_date} 的每日指标数据（daily_basic 接口）...")
            
            # 2. 获取每日指标数据（使用数据源管理器，支持优先级降级）
            from tradingagents.dataflows.data_source_manager import get_china_daily_basic_unified_async
            from datetime import datetime, timedelta
            
            # 转换日期格式为 YYYYMMDD（daily_basic 接口需要）
            trade_date_yyyymmdd = trade_date.replace('-', '')
            
            logger.info(f"🔄 调用数据源管理器获取每日指标...")
            df = await get_china_daily_basic_unified_async(trade_date=trade_date)
            
            # 🔥 日期降级策略：如果当天数据缺失，尝试获取前一个交易日的数据（最多回溯3天）
            if df is None or df.empty:
                logger.warning(f"⚠️ {trade_date} 的每日指标数据缺失，尝试日期降级...")
                
                current_date = datetime.strptime(trade_date, "%Y-%m-%d")
                max_retries = 3
                
                for i in range(1, max_retries + 1):
                    fallback_date = current_date - timedelta(days=i)
                    fallback_date_str = fallback_date.strftime("%Y-%m-%d")
                    
                    # 跳过周末
                    if not await self.is_trading_day(fallback_date_str):
                        continue
                    
                    logger.info(f"🔄 尝试获取 {fallback_date_str} 的数据（回溯 {i} 天）...")
                    df = await get_china_daily_basic_unified_async(trade_date=fallback_date_str)
                    
                    if df is not None and not df.empty:
                        logger.info(f"✅ 日期降级成功：使用 {fallback_date_str} 的数据（回溯 {i} 天）")
                        # 🔥 注意：仍然写入原始的 trade_date，而不是 fallback_date_str
                        # 这样可以确保数据写入到正确的日期
                        break
                else:
                    logger.error(f"❌ 无法获取 {trade_date} 的每日指标数据（已回溯 {max_retries} 个交易日）")
                    return
            
            if df is None or df.empty:
                logger.error(f"❌ 无法获取 {trade_date} 的每日指标数据")
                return
            
            logger.info(f"✅ 获取到 {len(df)} 只股票的每日指标")
            
            # 3. 批量写入数据库（bulk_write 替代逐条 update_one，性能提升约 10 倍）
            db = get_database()
            collection = db.stock_daily_quotes
            
            from pymongo import UpdateOne
            
            bulk_ops = []
            for _, row in df.iterrows():
                ts_code = row.get('ts_code')
                if not ts_code:
                    continue
                symbol = ts_code.split('.')[0] if '.' in ts_code else ts_code[:6]
                row_dict = row.to_dict()
                update_fields = _build_daily_basic_set_fields(row_dict)
                
                bulk_ops.append(UpdateOne(
                    {
                        'symbol': symbol,
                        'trade_date': trade_date,
                        'period': 'daily'
                    },
                    {'$set': update_fields},
                    upsert=False
                ))
            
            # 分批执行，每批 500 条，避免单次请求过大
            BATCH_SIZE = 500
            success_count = 0
            failed_count = 0
            matched_count = 0

            for i in range(0, len(bulk_ops), BATCH_SIZE):
                batch = bulk_ops[i:i + BATCH_SIZE]
                try:
                    result = await collection.bulk_write(batch, ordered=False)
                    success_count += result.modified_count
                    matched_count += result.matched_count
                    logger.info(f"进度: {min(i + BATCH_SIZE, len(bulk_ops))}/{len(bulk_ops)}")
                except Exception as e:
                    logger.warning(f"⚠️ 批次 {i//BATCH_SIZE + 1} 写入失败: {e}")
                    failed_count += len(batch)

            skipped_count = max(len(bulk_ops) - matched_count, 0)
            logger.info(
                f"✅ 每日指标同步完成: 实际更新 {success_count}, "
                f"匹配现有记录 {matched_count}, 跳过缺失日线 {skipped_count}, 失败 {failed_count}"
            )
            
            # 🔥 清除所有技术分析缓存（数据更新后缓存失效）
            try:
                from app.core.redis_client import get_redis_service
                redis_service = get_redis_service()
                if redis_service:
                    redis = redis_service.redis
                    # 删除所有技术分析缓存
                    cursor = 0
                    deleted_count = 0
                    while True:
                        cursor, keys = await redis.scan(cursor, match="ta:*", count=100)
                        if keys:
                            await redis.delete(*keys)
                            deleted_count += len(keys)
                        if cursor == 0:
                            break
                    if deleted_count > 0:
                        logger.info(f"✅ 清除技术分析缓存: {deleted_count} 个")
                await invalidate_quick_scan_cache()
            except Exception as e:
                logger.warning(f"⚠️ 清除缓存失败: {e}")
            
            # 记录同步状态
            await self._record_sync_status(trade_date, success_count, len(df))
            
        except Exception as e:
            logger.error(f"❌ 每日指标同步失败: {e}", exc_info=True)
            raise

    async def full_refresh_symbol(
        self,
        symbol: str,
        start_date: str,
        end_date: str
    ) -> dict:
        """
        全覆盖刷新单只股票的 daily_basic 历史指标。

        使用 Tushare daily_basic 接口按股票+日期范围拉取，
        只更新 daily_basic 自己负责的字段，不覆盖价格字段。
        """
        symbol = str(symbol).zfill(6)
        ts_code = self.standardizer.get_full_symbol(symbol)

        provider = await self._get_provider()

        logger.info(
            f"🔄 开始全覆盖刷新单股 daily_basic: {symbol}, {start_date} ~ {end_date}"
        )

        df = await asyncio.to_thread(
            provider.api.daily_basic,
            ts_code=ts_code,
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", ""),
            fields=DAILY_BASIC_FULL_REFRESH_FIELDS
        )

        if df is None or df.empty:
            logger.warning(f"⚠️ {symbol} 在 {start_date} ~ {end_date} 无 daily_basic 数据")
            return {
                "symbol": symbol,
                "start_date": start_date,
                "end_date": end_date,
                "records": 0
            }

        db = get_database()
        collection = db.stock_daily_quotes

        from pymongo import UpdateOne

        bulk_ops = []
        for _, row in df.iterrows():
            row_dict = row.to_dict()
            trade_date = StockDataStandardizer.format_date(row_dict.get("trade_date"))
            if not trade_date:
                continue

            update_fields = _build_daily_basic_set_fields(row_dict)
            if len(update_fields) == 1 and "updated_at" in update_fields:
                continue

            bulk_ops.append(UpdateOne(
                {
                    "symbol": symbol,
                    "trade_date": trade_date,
                    "period": "daily"
                },
                {
                    "$set": update_fields
                },
                upsert=False
            ))

        if not bulk_ops:
            logger.warning(f"⚠️ {symbol} 的 daily_basic 数据没有可写入字段")
            return {
                "symbol": symbol,
                "start_date": start_date,
                "end_date": end_date,
                "records": 0
            }

        BATCH_SIZE = 500
        success_count = 0
        matched_count = 0

        for i in range(0, len(bulk_ops), BATCH_SIZE):
            batch = bulk_ops[i:i + BATCH_SIZE]
            result = await collection.bulk_write(batch, ordered=False)
            success_count += result.modified_count
            matched_count += result.matched_count

        skipped_count = max(len(bulk_ops) - matched_count, 0)
        logger.info(
            f"✅ 单股 daily_basic 全覆盖刷新完成: {symbol}, "
            f"实际更新 {success_count} 条, 匹配现有记录 {matched_count} 条, 跳过 {skipped_count} 条"
        )

        return {
            "symbol": symbol,
            "start_date": start_date,
            "end_date": end_date,
            "records": success_count
        }

    async def full_refresh_all_history(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> dict:
        """
        全覆盖刷新全部股票的 daily_basic 历史指标。

        使用 Tushare daily_basic 接口按交易日全市场拉取，
        只更新 daily_basic 自己负责的字段，不覆盖 daily 价格字段。
        """
        if end_date is None:
            end_date = await self._get_latest_daily_basic_available_trade_date()
        if not end_date:
            raise RuntimeError("无法获取 latest daily_basic 可用交易日")

        if start_date is None:
            start_date = await self._get_full_refresh_start_date()

        start_date = start_date[:10]
        end_date = end_date[:10]
        trade_dates = self._get_trading_days_in_range(start_date, end_date)

        logger.info(
            f"🔄 开始全市场 daily_basic 全覆盖刷新: {start_date} ~ {end_date}, "
            f"共 {len(trade_dates)} 个交易日；接口=daily_basic；仅更新估值/市值字段"
        )

        success_days = 0
        failed_days = 0
        empty_days = 0
        total_records = 0

        for index, trade_date in enumerate(trade_dates, start=1):
            try:
                result = await self._sync_one_day_daily_basic(
                    trade_date,
                    force=True,
                    clear_cache=False,
                    record_status=False,
                )
                if result.get("empty"):
                    empty_days += 1
                else:
                    success_days += 1
                    total_records += result.get("success_count", 0)

                if index % 50 == 0 or index == len(trade_dates):
                    logger.info(
                        f"📈 daily_basic 全覆盖进度: {index}/{len(trade_dates)} "
                        f"(成功天数 {success_days}, 空结果 {empty_days}, 失败天数 {failed_days})"
                    )
            except Exception as e:
                failed_days += 1
                logger.error(f"❌ daily_basic 全覆盖刷新 {trade_date} 失败: {e}", exc_info=True)

        await self._clear_ta_cache()
        await self._record_full_refresh_status(
            start_date=start_date,
            end_date=end_date,
            success_days=success_days,
            failed_days=failed_days,
            total_trade_dates=len(trade_dates),
            total_records=total_records,
            empty_days=empty_days,
        )

        return {
            "start_date": start_date,
            "end_date": end_date,
            "total_trade_dates": len(trade_dates),
            "success_days": success_days,
            "empty_days": empty_days,
            "failed_days": failed_days,
            "total_records": total_records,
            "interface": "daily_basic",
            "updated_fields": DAILY_BASIC_OPTIONAL_FIELDS,
        }
    
    async def is_trading_day(self, date_str: str) -> bool:
        """
        检查是否为交易日
        
        简单实现:周一到周五
        TODO: 可以接入交易日历API进行更精确的判断
        """
        from datetime import datetime
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return date_obj.weekday() < 5

    async def _sync_one_day_daily_basic(
        self,
        trade_date: str,
        force: bool = False,
        clear_cache: bool = True,
        record_status: bool = True,
    ) -> dict:
        if not force:
            db = get_database()
            existing_count = await db.stock_daily_quotes.count_documents({
                "trade_date": trade_date,
                "total_mv": {"$ne": None, "$exists": True}
            })
            if existing_count >= 4000:
                logger.info(f"✅ {trade_date} 的 daily_basic 数据已完整 ({existing_count} 只)，跳过")
                return {
                    "trade_date": trade_date,
                    "success_count": existing_count,
                    "total_count": existing_count,
                    "skipped": True,
                }

        logger.info(f"🔄 同步 {trade_date} 全市场 daily_basic 数据...")

        provider = await self._get_provider()
        df = await asyncio.to_thread(
            provider.api.daily_basic,
            trade_date=trade_date.replace("-", ""),
            fields=DAILY_BASIC_FULL_REFRESH_FIELDS
        )

        if df is None or df.empty:
            logger.warning(f"⚠️ {trade_date} 无 daily_basic 数据（可能是非交易日或接口延迟）")
            return {
                "trade_date": trade_date,
                "success_count": 0,
                "failed_count": 0,
                "total_count": 0,
                "empty": True,
            }

        db = get_database()
        collection = db.stock_daily_quotes

        from pymongo import UpdateOne

        bulk_ops = []
        for _, row in df.iterrows():
            row_dict = row.to_dict()
            ts_code = row_dict.get("ts_code")
            if not ts_code:
                continue
            symbol = ts_code.split(".")[0] if "." in ts_code else str(ts_code)[:6]
            normalized_trade_date = StockDataStandardizer.format_date(row_dict.get("trade_date")) or trade_date
            update_fields = _build_daily_basic_set_fields(row_dict)
            if len(update_fields) == 1 and "updated_at" in update_fields:
                continue

            bulk_ops.append(UpdateOne(
                {
                    "symbol": symbol,
                    "trade_date": normalized_trade_date,
                    "period": "daily"
                },
                {
                    "$set": update_fields
                },
                upsert=False
            ))

        if not bulk_ops:
            logger.warning(f"⚠️ {trade_date} 的 daily_basic 数据没有可写入字段")
            return {
                "trade_date": trade_date,
                "success_count": 0,
                "failed_count": 0,
                "total_count": len(df),
                "empty": True,
            }

        batch_size = 500
        success_count = 0
        matched_count = 0
        failed_count = 0
        for i in range(0, len(bulk_ops), batch_size):
            batch = bulk_ops[i:i + batch_size]
            try:
                result = await collection.bulk_write(batch, ordered=False)
                success_count += result.modified_count
                matched_count += result.matched_count
            except Exception as e:
                failed_count += len(batch)
                logger.warning(f"⚠️ daily_basic 批次 {i // batch_size + 1} 写入失败: {e}")

        skipped_count = max(len(bulk_ops) - matched_count, 0)
        logger.info(
            f"✅ {trade_date} daily_basic 更新完成: 实际更新 {success_count}, "
            f"匹配现有记录 {matched_count}, 跳过缺失日线 {skipped_count}, 失败 {failed_count}"
        )

        if clear_cache:
            await self._clear_ta_cache()
            await invalidate_quick_scan_cache()

        if record_status:
            await self._record_sync_status(trade_date, success_count, len(df))

        return {
            "trade_date": trade_date,
            "success_count": success_count,
            "failed_count": failed_count,
            "total_count": len(df),
            "source": "daily_basic",
        }

    async def _get_missing_trade_dates(self, target_date: str) -> List[str]:
        """获取缺失的每日指标交易日期"""
        from typing import List
        from datetime import datetime, timedelta
        try:
            from app.core.database import get_database
            db = get_database()
            # 查找最近一次成功的每日指标同步记录
            # job ID 格式: daily_basic_YYYY-MM-DD
            last_sync = await db.sync_status.find_one(
                {'job': {'$regex': '^daily_basic_'}, 'status': 'completed'},
                sort=[('trade_date', -1)]
            )
            
            if not last_sync:
                logger.info("ℹ️ 未找到每日指标同步记录，跳过自动补全")
                return []
            
            last_date_str = last_sync['trade_date']
            if last_date_str >= target_date:
                return []
            
            # 计算日期范围
            start_dt = datetime.strptime(last_date_str, "%Y-%m-%d") + timedelta(days=1)
            end_dt = datetime.strptime(target_date, "%Y-%m-%d")
            
            missing_dates = []
            curr_dt = start_dt
            while curr_dt < end_dt:
                date_str = curr_dt.strftime("%Y-%m-%d")
                if await self.is_trading_day(date_str):
                    missing_dates.append(date_str)
                curr_dt += timedelta(days=1)
                
            return missing_dates
        except Exception as e:
            logger.error(f"❌ 获取每日指标缺失交易日期失败: {e}")
            return []

    async def _get_latest_daily_basic_available_trade_date(self) -> Optional[str]:
        from tradingagents.dataflows.data_source_manager import find_latest_trade_date_unified_async

        latest_trade_date = await find_latest_trade_date_unified_async()
        if not latest_trade_date:
            return None

        now = now_tz()
        today_str = now.strftime("%Y-%m-%d")
        ready_cutoff = now.replace(
            hour=DAILY_BASIC_FULL_REFRESH_READY_HOUR,
            minute=DAILY_BASIC_FULL_REFRESH_READY_MINUTE,
            second=0,
            microsecond=0,
        )

        if latest_trade_date == today_str and await self.is_trading_day(today_str) and now < ready_cutoff:
            fallback_date = await self._get_previous_trading_day(today_str)
            logger.info(
                f"🕒 当前时间 {now.strftime('%Y-%m-%d %H:%M:%S')} 早于 daily_basic 接口稳定窗口 "
                f"{DAILY_BASIC_FULL_REFRESH_READY_HOUR:02d}:{DAILY_BASIC_FULL_REFRESH_READY_MINUTE:02d}，"
                f"全覆盖结束日期从 {today_str} 回退到 {fallback_date}"
            )
            return fallback_date

        return latest_trade_date

    async def _get_previous_trading_day(self, date_str: str) -> str:
        current = datetime.strptime(date_str, "%Y-%m-%d") - timedelta(days=1)
        while current.weekday() >= 5:
            current -= timedelta(days=1)
        return current.strftime("%Y-%m-%d")

    def _get_trading_days_in_range(self, start_date: str, end_date: str) -> List[str]:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        dates = []
        curr = start_dt
        while curr <= end_dt:
            if curr.weekday() < 5:
                dates.append(curr.strftime("%Y-%m-%d"))
            curr += timedelta(days=1)
        return dates

    async def _get_full_refresh_start_date(self) -> str:
        db = get_database()

        pipeline = [
            {"$match": {"period": "daily"}},
            {"$group": {"_id": None, "min_trade_date": {"$min": "$trade_date"}}}
        ]
        result = await db.stock_daily_quotes.aggregate(pipeline).to_list(length=1)
        min_trade_date = result[0].get("min_trade_date") if result else None
        if min_trade_date:
            return min_trade_date

        stock_info = await db.stock_basic_info.find_one(
            {"list_date": {"$exists": True, "$ne": None}},
            sort=[("list_date", 1)],
            projection={"list_date": 1}
        )
        return self._normalize_list_date((stock_info or {}).get("list_date")) or "1990-01-01"

    def _normalize_list_date(self, list_date: Optional[object]) -> Optional[str]:
        if not list_date:
            return None

        text = str(list_date).strip()
        if len(text) == 8 and text.isdigit():
            return f"{text[:4]}-{text[4:6]}-{text[6:]}"
        if len(text) >= 10 and text[4] == "-" and text[7] == "-":
            return text[:10]
        return None

    async def _clear_ta_cache(self):
        try:
            from app.core.redis_client import get_redis_service
            redis_service = get_redis_service()
            if not redis_service:
                return
            redis = redis_service.redis
            cursor = 0
            deleted_count = 0
            while True:
                cursor, keys = await redis.scan(cursor, match="ta:*", count=100)
                if keys:
                    await redis.delete(*keys)
                    deleted_count += len(keys)
                if cursor == 0:
                    break
            if deleted_count > 0:
                logger.info(f"✅ 清除技术分析缓存: {deleted_count} 个")
        except Exception as e:
            logger.warning(f"⚠️ 清除缓存失败: {e}")

    async def _record_sync_status(self, trade_date: str, success: int, total: int):
        """记录同步状态"""
        try:
            db = get_database()
            await db.sync_status.update_one(
                {'job': f'daily_basic_{trade_date}'},
                {
                    '$set': {
                        'trade_date': trade_date,
                        'data_source': 'daily_basic',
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

    async def _record_full_refresh_status(
        self,
        *,
        start_date: str,
        end_date: str,
        success_days: int,
        failed_days: int,
        total_trade_dates: int,
        total_records: int,
        empty_days: int,
    ):
        try:
            db = get_database()
            await db.sync_status.update_one(
                {"job": "daily_basic_full_refresh"},
                {
                    "$set": {
                        "job": "daily_basic_full_refresh",
                        "data_source": "daily_basic",
                        "interface": "daily_basic",
                        "start_date": start_date,
                        "end_date": end_date,
                        "success_days": success_days,
                        "empty_days": empty_days,
                        "failed_days": failed_days,
                        "total_trade_dates": total_trade_dates,
                        "total_records": total_records,
                        "updated_fields": DAILY_BASIC_OPTIONAL_FIELDS,
                        "sync_time": now_utc_naive(),
                        "status": "completed" if failed_days == 0 else "partial_success"
                    }
                },
                upsert=True
            )
        except Exception as e:
            logger.error(f"❌ 记录 daily_basic 全覆盖刷新状态失败: {e}")


# 全局实例
_daily_basic_sync_service = None


def get_daily_basic_sync_service() -> DailyBasicSyncService:
    """获取每日指标同步服务实例"""
    global _daily_basic_sync_service
    if _daily_basic_sync_service is None:
        _daily_basic_sync_service = DailyBasicSyncService()
    return _daily_basic_sync_service


async def get_daily_basic_sync_service_async() -> DailyBasicSyncService:
    """
    获取每日指标同步服务实例（异步版本）
    
    用于调度器调用
    """
    return get_daily_basic_sync_service()
