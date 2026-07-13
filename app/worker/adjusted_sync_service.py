"""
复权因子同步服务（adjusted 阶段）

增量同步：sync_adjusted(trade_date)，1 次 api.adj_factor(trade_date) 拿全市场因子
全覆盖：sync_adjusted_full()，逐只 api.adj_factor(ts_code=XX) 拿全量因子
"""
import asyncio
import logging
import time
from datetime import datetime

from app.core.database import get_database
from app.services.data.stock.stock_data_standardizer import StockDataStandardizer

logger = logging.getLogger(__name__)


class AdjustedSyncService:
    """复权因子同步服务。"""

    def __init__(self):
        self.standardizer = StockDataStandardizer()
        self._provider = None
        self._calls = 0
        self._window_start = 0.0

    async def _rate_limit(self):
        """计数器限频：每 60 秒最多 180 次调用。"""
        now = time.monotonic()
        if now - self._window_start >= 60:
            self._calls = 0
            self._window_start = now
        self._calls += 1
        if self._calls > 180:
            wait = self._window_start + 60 - now
            if wait > 0:
                logger.info(f"⏳ 限频等待 {wait:.0f}s")
                await asyncio.sleep(wait)
            self._calls = 1
            self._window_start = time.monotonic()

    async def _get_provider(self):
        from tradingagents.dataflows.providers.china.tushare import TushareProvider
        if self._provider is None or not self._provider.is_available():
            provider = TushareProvider()
            connected = await provider.connect()
            if not connected:
                raise RuntimeError("Tushare Provider 连接失败")
            self._provider = provider
        return self._provider

    async def sync_adjusted(self, trade_date: str) -> int:
        """
        增量同步复权因子。

        1 次 API 调用 api.adj_factor(trade_date) 获取全市场复权因子，
        批量写入 stock_daily_quotes 当天记录的 adj_factor 字段。
        K 线接口通过公式实时计算复权价格。

        Args:
            trade_date: 交易日期（YYYY-MM-DD）

        Returns:
            成功写入的记录数
        """
        logger.info(f"🔄 同步 {trade_date} 复权因子...")

        provider = await self._get_provider()
        import asyncio
        from pymongo import UpdateOne

        yyyymmdd = trade_date.replace("-", "")

        # 限频 ≤ 180次/分钟
        await self._rate_limit()

        # 1 次 API 调用获取全市场复权因子
        df = await asyncio.to_thread(
            provider.api.adj_factor,
            trade_date=yyyymmdd,
        )

        if df is None or df.empty:
            logger.info(f"ℹ️ {trade_date} adj_factor 无数据")
            return 0

        logger.info(f"📊 获取到 {len(df)} 条复权因子")

        # 构建 symbol -> adj_factor 映射
        adj_map = {}
        for _, row in df.iterrows():
            ts_code = str(row.get("ts_code", "")).strip()
            af = row.get("adj_factor")
            if not ts_code or af is None:
                continue
            try:
                af = float(af)
            except (ValueError, TypeError):
                continue
            symbol = ts_code.split(".")[0][:6] if "." in ts_code else ts_code[:6]
            adj_map[symbol] = af

        if not adj_map:
            logger.warning(f"⚠️ {trade_date} adj_factor 数据解析失败")
            return 0

        # 批量写入 adj_factor
        db = get_database()
        stamp = datetime.utcnow()
        bulk_ops = []
        for symbol, af in adj_map.items():
            bulk_ops.append(UpdateOne(
                {"symbol": symbol, "trade_date": trade_date, "period": "daily"},
                {"$set": {
                    "adj_factor": af,
                    "adj_updated_at": stamp,
                }},
                upsert=False,
            ))

        total = 0
        for i in range(0, len(bulk_ops), 500):
            try:
                r = await db.stock_daily_quotes.bulk_write(bulk_ops[i:i+500], ordered=False)
                total += r.modified_count
            except Exception as e:
                logger.warning(f"⚠️ 写入批次 {i//500+1} 失败: {e}")

        logger.info(f"✅ {trade_date} 复权因子同步完成: 写入 {total}/{len(adj_map)} 条")
        return total

    async def sync_adjusted_full(self) -> int:
        """
        全覆盖复权因子同步。

        逐只股票调 api.adj_factor(ts_code=XXX) 一次获取全量历史因子，
        写入 stock_daily_quotes 对应日期的 adj_factor 字段。
        限频 180/min，约 28 分钟。
        """
        logger.info("🔄 开始全覆盖复权因子同步...")

        provider = await self._get_provider()
        from pymongo import UpdateOne

        db = get_database()

        # 获取所有有日线记录的股票
        pipeline = [
            {"$match": {"period": "daily"}},
            {"$group": {"_id": "$symbol"}},
            {"$sort": {"_id": 1}},
        ]
        cursor = db.stock_daily_quotes.aggregate(pipeline)
        symbols = [doc["_id"] async for doc in cursor]

        if not symbols:
            logger.info("ℹ️ 无日线记录")
            return 0

        logger.info(f"📊 全覆盖共 {len(symbols)} 只股票，限频 180/min")

        total = 0
        for idx, symbol in enumerate(symbols):
            await self._rate_limit()

            ts_code = self.standardizer.get_full_symbol(symbol)
            try:
                df = await asyncio.to_thread(
                    provider.api.adj_factor,
                    ts_code=ts_code,
                )
            except Exception as e:
                logger.warning(f"⚠️ {symbol} adj_factor 失败: {e}")
                continue

            if df is None or df.empty:
                continue

            bulk_ops = []
            stamp = datetime.utcnow()
            for _, row in df.iterrows():
                td = str(row.get("trade_date", ""))
                if len(td) == 8:
                    td = f"{td[:4]}-{td[4:6]}-{td[6:]}"
                af = row.get("adj_factor")
                if af is None:
                    continue
                try:
                    af = float(af)
                except (ValueError, TypeError):
                    continue
                bulk_ops.append(UpdateOne(
                    {"symbol": symbol, "trade_date": td, "period": "daily"},
                    {"$set": {"adj_factor": af, "adj_updated_at": stamp}},
                    upsert=False,
                ))

            if not bulk_ops:
                continue

            for i in range(0, len(bulk_ops), 500):
                try:
                    r = await db.stock_daily_quotes.bulk_write(bulk_ops[i:i+500], ordered=False)
                    total += r.modified_count
                except Exception as e:
                    logger.warning(f"⚠️ {symbol} 写入失败: {e}")

            if (idx + 1) % 200 == 0:
                logger.info(f"📈 全覆盖进度: {idx+1}/{len(symbols)} 只, 写入 {total} 条")

        logger.info(f"✅ 全覆盖复权因子同步完成: {len(symbols)} 只, 写入 {total} 条")
        return total


_adjusted_sync_service = None


def get_adjusted_sync_service() -> AdjustedSyncService:
    global _adjusted_sync_service
    if _adjusted_sync_service is None:
        _adjusted_sync_service = AdjustedSyncService()
    return _adjusted_sync_service


async def get_adjusted_sync_service_async() -> AdjustedSyncService:
    return get_adjusted_sync_service()
