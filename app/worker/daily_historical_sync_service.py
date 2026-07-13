"""
历史日线同步服务（daily 接口）

功能:
- 工作日 17:30 和 03:30 各执行一次（由 historical_quotes_sync 主链统一调度）
- 使用 Tushare daily 接口的全市场批量模式（trade_date 参数），一次获取当天所有股票
- 只更新价格相关字段（open/high/low/close/volume/amount）
- 不覆盖市值字段（由 daily_basic 同步任务负责）
- 支持日期范围回补（backfill_date_range）

关键设计：
- 使用 api.daily(trade_date='YYYYMMDD') 全市场批量拉取，而非逐只股票调用
- 一次 API 调用获取全市场 ~5000 只股票，效率远高于逐只调用
- 回补时按日期顺序逐天执行，每天一次 API 调用
"""
import asyncio
import logging
import math
from typing import Optional, List
from datetime import datetime, timedelta
import pandas as pd
from app.utils.timezone import now_tz, now_utc_naive

from app.core.database import get_database
from app.core.rate_limiter import RateLimiter
from app.services.data.stock.stock_data_standardizer import StockDataStandardizer, StockDataValidator
from app.services.engine.cache_invalidation import invalidate_quick_scan_cache

logger = logging.getLogger(__name__)


DAILY_PRICE_FIELDS = [
    'open',
    'high',
    'low',
    'close',
    'volume',
    'amount',
    'pct_chg',
    'change',
    'pre_close',
]

DAILY_FULL_REFRESH_MAX_CALLS_PER_MINUTE = 480
DAILY_FULL_REFRESH_WINDOW_SECONDS = 60
DAILY_FULL_REFRESH_READY_HOUR = 16
DAILY_FULL_REFRESH_READY_MINUTE = 5


def _is_valid_update_value(value) -> bool:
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


class DailyHistoricalSyncService:
    """历史日线同步服务（daily 接口，全市场批量模式）"""

    def __init__(self):
        self.standardizer = StockDataStandardizer()
        self.validator = StockDataValidator()
        self._provider = None  # 延迟初始化，避免启动时连接
        self._full_refresh_rate_limiter = RateLimiter(
            max_calls=DAILY_FULL_REFRESH_MAX_CALLS_PER_MINUTE,
            time_window=DAILY_FULL_REFRESH_WINDOW_SECONDS,
            name="DailyFullRefreshRateLimiter"
        )

    async def _get_provider(self):
        """获取已连接的 Tushare Provider（懒加载，连接失败则重试）"""
        from tradingagents.dataflows.providers.china.tushare import TushareProvider
        if self._provider is None or not self._provider.is_available():
            provider = TushareProvider()
            connected = await provider.connect()
            if not connected:
                raise RuntimeError("Tushare Provider 连接失败，请检查 Token 配置")
            self._provider = provider
        return self._provider

    # ==================== 公开接口 ====================

    async def sync_daily_quotes(
        self,
        trade_date: Optional[str] = None,
        force: bool = False,
        backfill: bool = True,
        skip_existing: bool = True
    ):
        """
        同步单个交易日的历史日线数据，并自动回补缺失日期。

        Args:
            trade_date: 目标交易日（YYYY-MM-DD），None 表示最新交易日
            force: 强制执行，跳过"数据已存在"检查
            backfill: 是否自动回补 sync_status 中记录的最后同步日到 trade_date 之间的缺失日期
            skip_existing: 当天数据已完整时跳过（force=True 时忽略）
        """
        try:
            # 1. 确定目标交易日
            if trade_date is None:
                from tradingagents.dataflows.data_source_manager import find_latest_trade_date_unified_async
                trade_date = await find_latest_trade_date_unified_async()
                if not trade_date:
                    logger.error("无法获取最新交易日期")
                    return

            # 2. 自动回补缺失日期（在同步当天之前先补历史）
            if backfill:
                missing_dates = await self._get_missing_trade_dates(trade_date)
                if missing_dates:
                    logger.info(f"🔍 发现 {len(missing_dates)} 个缺失的历史日线交易日: {missing_dates}")
                    for m_date in missing_dates:
                        logger.info(f"⏳ 正在回补: {m_date}")
                        try:
                            await self._sync_one_day(
                                m_date,
                                force=True,
                                skip_existing=False,
                                clear_cache=False,
                                record_status=True,
                            )
                        except Exception as e:
                            logger.error(f"❌ 回补 {m_date} 失败: {e}")

            # 3. 同步目标日期
            if not force and not await self.is_trading_day(trade_date):
                logger.info(f"⏭️  {trade_date} 不是交易日，跳过")
                return

            await self._sync_one_day(
                trade_date,
                force=force,
                skip_existing=skip_existing,
                clear_cache=True,
                record_status=True,
            )

        except Exception as e:
            logger.error(f"❌ 历史日线同步失败: {e}", exc_info=True)
            raise

    async def backfill_date_range(self, start_date: str, end_date: str):
        """
        回补指定日期范围内所有交易日的数据。

        适用场景：数据断档后手动触发，例如数据只到 4.13，需要补到今天。

        Args:
            start_date: 起始日期（YYYY-MM-DD，含）
            end_date:   结束日期（YYYY-MM-DD，含）
        """
        dates = self._get_trading_days_in_range(start_date, end_date)
        if not dates:
            logger.info(f"ℹ️ {start_date} ~ {end_date} 范围内没有交易日")
            return

        logger.info(f"🔄 开始回补 {start_date} ~ {end_date}，共 {len(dates)} 个交易日")
        for date in dates:
            logger.info(f"⏳ 回补: {date}")
            try:
                await self._sync_one_day(
                    date,
                    force=True,
                    skip_existing=False,
                    clear_cache=False,
                    record_status=True,
                )
            except Exception as e:
                logger.error(f"❌ 回补 {date} 失败，继续下一天: {e}")

        await self._clear_ta_cache()
        logger.info(f"✅ 日期范围回补完成: {start_date} ~ {end_date}")

    async def full_refresh_symbol(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> dict:
        """
        全覆盖刷新单只股票的历史日线数据。

        使用 Tushare daily 接口按股票拉取完整区间数据，并覆盖写入价格字段。
        市值/估值字段保持不动，后续仍由 daily_basic 任务补充。
        """
        symbol = str(symbol).zfill(6)
        db = get_database()

        if end_date is None:
            end_date = await self._get_latest_daily_available_trade_date()
        if not end_date:
            raise RuntimeError("无法获取最新交易日期")

        if start_date is None:
            stock_info = await db.stock_basic_info.find_one(
                {"code": symbol},
                {"list_date": 1}
            )
            list_date = (stock_info or {}).get("list_date")
            start_date = self._normalize_list_date(list_date) or "1990-01-01"

        logger.info(f"🔄 开始全覆盖刷新单股历史日线: {symbol}, {start_date} ~ {end_date}")

        try:
            provider = await self._get_provider()
        except RuntimeError as e:
            logger.error(f"❌ {e}")
            raise

        ts_code = self.standardizer.get_full_symbol(symbol)
        df = await asyncio.to_thread(
            provider.api.daily,
            ts_code=ts_code,
            start_date=start_date.replace("-", ""),
            end_date=end_date.replace("-", "")
        )

        if df is None or df.empty:
            logger.warning(f"⚠️ {symbol} 在 {start_date} ~ {end_date} 无历史日线数据")
            return {
                "symbol": symbol,
                "start_date": start_date,
                "end_date": end_date,
                "records": 0
            }

        saved_count = await self._bulk_upsert_rows(df, source_label='tushare_daily')
        logger.info(f"✅ 单股历史日线全覆盖刷新完成: {symbol}, 写入 {saved_count} 条")

        await self._clear_ta_cache()

        return {
            "symbol": symbol,
            "start_date": start_date,
            "end_date": end_date,
            "records": saved_count
        }

    async def full_refresh_all_history(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
    ) -> dict:
        """
        全覆盖刷新全部股票历史日线数据。

        采用按交易日全市场批量拉取的方式，覆盖现有价格字段。
        这是一个高耗时、高配额任务，仅适合管理员手动触发。
        """
        if end_date is None:
            end_date = await self._get_latest_daily_available_trade_date()
        if not end_date:
            raise RuntimeError("无法获取最新交易日期")

        if start_date is None:
            start_date = await self._get_full_refresh_start_date()

        start_date = start_date[:10]
        end_date = end_date[:10]

        trade_dates = self._get_trading_days_in_range(start_date, end_date)
        logger.info(
            f"🔄 开始全市场历史日线全覆盖刷新: {start_date} ~ {end_date}, "
            f"共 {len(trade_dates)} 个交易日；"
            f"接口=daily；限流={DAILY_FULL_REFRESH_MAX_CALLS_PER_MINUTE}次/分钟；"
            f"仅更新价格字段"
        )

        success_days = 0
        failed_days = 0
        empty_days = 0
        total_records = 0

        for index, trade_date in enumerate(trade_dates, start=1):
            try:
                result = await self._sync_one_day(
                    trade_date,
                    force=True,
                    skip_existing=False,
                    clear_cache=False,
                    record_status=False,
                    rate_limit=True,
                )
                if result.get("empty"):
                    empty_days += 1
                    continue
                success_days += 1
                total_records += result.get("success_count", 0)
                if index % 50 == 0 or index == len(trade_dates):
                    logger.info(
                        f"📈 全覆盖进度: {index}/{len(trade_dates)} "
                        f"(成功天数 {success_days}, 空结果 {empty_days}, 失败天数 {failed_days})"
                    )
            except Exception as e:
                failed_days += 1
                logger.error(f"❌ 全覆盖刷新 {trade_date} 失败: {e}", exc_info=True)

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
            "interface": "daily",
            "updated_fields": DAILY_PRICE_FIELDS,
        }

    # ==================== 核心同步逻辑 ====================

    async def _sync_one_day(
        self,
        trade_date: str,
        force: bool = False,
        skip_existing: bool = True,
        clear_cache: bool = True,
        record_status: bool = True,
        rate_limit: bool = False,
    ) -> dict:
        """
        同步单个交易日的全市场数据（全市场批量模式）。

        使用 api.daily(trade_date='YYYYMMDD') 一次获取当天所有股票，
        而非逐只股票调用，效率提升约 100 倍。
        """
        # 检查数据是否已完整（非强制模式）
        if not force and skip_existing:
            db = get_database()
            existing_count = await db.stock_daily_quotes.count_documents({
                "trade_date": trade_date,
                "data_source": "tushare_daily",
                "close": {"$ne": None, "$exists": True}
            })
            if existing_count >= 4000:
                logger.info(f"✅ {trade_date} 数据已完整 ({existing_count} 只)，跳过")
                return {
                    "trade_date": trade_date,
                    "success_count": existing_count,
                    "total_count": existing_count,
                    "skipped": True,
                }
            elif existing_count > 0:
                logger.info(f"⚠️ {trade_date} 数据不完整 ({existing_count} 只)，继续补全")

        logger.info(f"🔄 同步 {trade_date} 全市场日线数据（批量模式）...")

        # 获取 Provider
        try:
            provider = await self._get_provider()
        except RuntimeError as e:
            logger.error(f"❌ {e}")
            raise

        trade_date_yyyymmdd = trade_date.replace('-', '')

        # 一次性拉取当天全市场数据
        try:
            if rate_limit:
                await self._full_refresh_rate_limiter.acquire()
            df = await asyncio.to_thread(
                provider.api.daily,
                trade_date=trade_date_yyyymmdd
            )
        except Exception as e:
            logger.error(f"❌ Tushare daily 接口调用失败 ({trade_date}): {e}")
            raise

        if df is None or df.empty:
            logger.warning(f"⚠️ {trade_date} 无数据（可能是非交易日或接口延迟）")
            return {
                "trade_date": trade_date,
                "success_count": 0,
                "failed_count": 0,
                "total_count": 0,
                "empty": True,
            }

        logger.info(f"✅ 获取到 {len(df)} 条记录，开始写入数据库...")

        success_count = await self._bulk_upsert_rows(df, source_label='tushare_daily')
        failed_count = max(len(df) - success_count, 0)

        logger.info(f"✅ {trade_date} 同步完成: 成功 {success_count}, 失败 {failed_count}")

        if clear_cache:
            await self._clear_ta_cache()
            await invalidate_quick_scan_cache()

        if record_status:
            await self._record_sync_status(trade_date, 'tushare_daily', success_count, len(df))

        return {
            "trade_date": trade_date,
            "success_count": success_count,
            "failed_count": failed_count,
            "total_count": len(df),
            "source": "tushare_daily",
        }

    async def _bulk_upsert_rows(self, df, source_label: str) -> int:
        """将 Tushare daily DataFrame 批量写入 stock_daily_quotes。"""
        db = get_database()
        collection = db.stock_daily_quotes

        from pymongo import UpdateOne

        bulk_ops = []
        for _, row in df.iterrows():
            ts_code = row.get('ts_code')
            if not ts_code or '.' not in ts_code:
                continue

            symbol = ts_code.split('.')[0]

            try:
                row_data = row.to_dict()
                standardized = self.standardizer.standardize_tushare_daily(
                    row_data,
                    daily_basic_data=None
                )

                if not self.validator.validate_quote(standardized):
                    continue

                bulk_ops.append(self._build_update_operation(UpdateOne, standardized, source_label))
            except Exception as e:
                logger.warning(f"⚠️ {symbol} 构建写入操作失败: {e}")
                continue

        batch_size = 500
        success_count = 0

        for i in range(0, len(bulk_ops), batch_size):
            batch = bulk_ops[i:i + batch_size]
            try:
                result = await collection.bulk_write(batch, ordered=False)
                success_count += result.upserted_count + result.modified_count
                logger.info(f"进度: {min(i + batch_size, len(bulk_ops))}/{len(bulk_ops)}")
            except Exception as e:
                logger.warning(f"⚠️ 批次 {i // batch_size + 1} 写入失败: {e}")

        return success_count

    def _build_update_operation(self, update_one_cls, standardized: dict, source_label: str):
        """构建历史日线价格字段的 upsert 操作。"""
        update_fields = {
            'symbol': standardized['symbol'],
            'code': standardized['code'],
            'full_symbol': standardized['full_symbol'],
            'market': standardized['market'],
            'trade_date': standardized['trade_date'],
            'period': standardized['period'],
            'data_source': source_label,
            'updated_at': now_utc_naive(),
            'version': standardized.get('version', 1)
        }

        for field in DAILY_PRICE_FIELDS:
            value = standardized.get(field)
            if _is_valid_update_value(value):
                update_fields[field] = value

        return update_one_cls(
            {
                'symbol': standardized['symbol'],
                'trade_date': standardized['trade_date'],
                'period': standardized['period']
            },
            {
                '$set': update_fields,
                '$setOnInsert': {
                    'created_at': standardized.get('created_at', now_utc_naive())
                }
            },
            upsert=True
        )

    # ==================== 辅助方法 ====================

    async def is_trading_day(self, date_str: str) -> bool:
        """简单判断是否为交易日（周一到周五）"""
        date_obj = datetime.strptime(date_str, "%Y-%m-%d")
        return date_obj.weekday() < 5

    async def _get_latest_daily_available_trade_date(self) -> Optional[str]:
        """获取 daily 接口当前可安全重建的最新交易日。"""
        from tradingagents.dataflows.data_source_manager import find_latest_trade_date_unified_async

        latest_trade_date = await find_latest_trade_date_unified_async()
        if not latest_trade_date:
            return None

        now = now_tz()
        today_str = now.strftime("%Y-%m-%d")
        ready_cutoff = now.replace(
            hour=DAILY_FULL_REFRESH_READY_HOUR,
            minute=DAILY_FULL_REFRESH_READY_MINUTE,
            second=0,
            microsecond=0,
        )

        if latest_trade_date == today_str and await self.is_trading_day(today_str) and now < ready_cutoff:
            fallback_date = await self._get_previous_trading_day(today_str)
            logger.info(
                f"🕒 当前时间 {now.strftime('%Y-%m-%d %H:%M:%S')} 早于 daily 接口稳定窗口 "
                f"{DAILY_FULL_REFRESH_READY_HOUR:02d}:{DAILY_FULL_REFRESH_READY_MINUTE:02d}，"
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
        """返回 [start_date, end_date] 范围内所有工作日（周一到周五）"""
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
        """获取全覆盖刷新默认起始日期，优先使用现有数据最早日期。"""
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
        """将上市日期统一成 YYYY-MM-DD。"""
        if not list_date:
            return None

        text = str(list_date).strip()
        if len(text) == 8 and text.isdigit():
            return f"{text[:4]}-{text[4:6]}-{text[6:]}"
        if len(text) >= 10 and text[4] == "-" and text[7] == "-":
            return text[:10]
        return None

    async def _get_missing_trade_dates(self, target_date: str) -> List[str]:
        """
        计算从上次成功同步日期到 target_date（不含）之间缺失的交易日。

        兜底逻辑：
        1. 优先从 sync_status 集合查最后一次成功记录
        2. 如果没有记录，从 stock_daily_quotes 实际数据推断最后同步日期
        3. 如果都没有，不触发回补（避免全量重跑）
        """
        try:
            db = get_database()

            # 优先查 sync_status
            last_sync = await db.sync_status.find_one(
                {'job': {'$regex': '^daily_historical_'}, 'status': 'completed'},
                sort=[('trade_date', -1)]
            )

            if last_sync:
                last_date_str = last_sync['trade_date']
            else:
                # 兜底：从实际数据推断（不限 data_source，取最新的 trade_date）
                logger.info("ℹ️ sync_status 无历史记录，从实际数据推断最后同步日期...")
                pipeline = [
                    {"$match": {"close": {"$ne": None, "$exists": True}}},
                    {"$group": {"_id": None, "max_date": {"$max": "$trade_date"}}}
                ]
                result = await db.stock_daily_quotes.aggregate(pipeline).to_list(length=1)
                if result and result[0].get("max_date"):
                    last_date_str = result[0]["max_date"]
                    logger.info(f"ℹ️ 从实际数据推断最后同步日期: {last_date_str}")
                else:
                    logger.info("ℹ️ 数据库无历史数据，跳过自动回补")
                    return []

            if last_date_str >= target_date:
                return []

            return self._get_trading_days_in_range(
                (datetime.strptime(last_date_str, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d"),
                (datetime.strptime(target_date, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
            )

        except Exception as e:
            logger.error(f"❌ 获取缺失交易日期失败: {e}")
            return []

    async def _clear_ta_cache(self):
        """清除技术分析 Redis 缓存"""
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

    async def _record_sync_status(self, trade_date: str, source: str, success: int, total: int):
        """记录同步状态到 sync_status 集合"""
        try:
            db = get_database()
            await db.sync_status.update_one(
                {'job': f'daily_historical_{trade_date}'},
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
        """记录历史日线全覆盖刷新任务状态。"""
        try:
            db = get_database()
            await db.sync_status.update_one(
                {'job': 'daily_historical_full_refresh'},
                {
                    '$set': {
                        'job': 'daily_historical_full_refresh',
                        'data_source': 'tushare_daily',
                        'interface': 'daily',
                        'start_date': start_date,
                        'end_date': end_date,
                        'success_days': success_days,
                        'empty_days': empty_days,
                        'failed_days': failed_days,
                        'total_trade_dates': total_trade_dates,
                        'total_records': total_records,
                        'updated_fields': DAILY_PRICE_FIELDS,
                        'sync_time': now_utc_naive(),
                        'status': 'completed' if failed_days == 0 else 'partial_success'
                    }
                },
                upsert=True
            )
        except Exception as e:
            logger.error(f"❌ 记录全覆盖刷新状态失败: {e}")


# ==================== 全局实例 ====================

_historical_sync_service = None


def get_historical_sync_service() -> DailyHistoricalSyncService:
    """获取历史日线同步服务实例（单例）"""
    global _historical_sync_service
    if _historical_sync_service is None:
        _historical_sync_service = DailyHistoricalSyncService()
    return _historical_sync_service


async def get_daily_historical_sync_service() -> DailyHistoricalSyncService:
    """获取历史日线同步服务实例（异步版本，供调度器调用）"""
    return get_historical_sync_service()
