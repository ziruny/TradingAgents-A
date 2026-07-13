"""
历史行情主链服务

职责：
- 作为历史行情生产写入的单一编排入口
- 顺序执行 `daily` 价格阶段与 `daily_basic` 指标阶段
- 为定时任务、手动回补、单股刷新、全量刷新提供统一调用面
"""
import logging
from datetime import datetime, timedelta
from typing import Optional
from uuid import uuid4

from app.core.database import get_database
from app.utils.timezone import now_utc_naive
from app.worker.daily_basic_sync_service import get_daily_basic_sync_service_async
from app.worker.daily_historical_sync_service import get_daily_historical_sync_service
from app.worker.adjusted_sync_service import get_adjusted_sync_service_async

logger = logging.getLogger(__name__)


class HistoricalQuotesSyncService:
    """历史行情主链编排服务。"""

    async def sync_latest(self, force: bool = False) -> dict:
        """同步最新交易日历史真源，并自动回补缺失日期。"""
        daily_service = await get_daily_historical_sync_service()
        daily_basic_service = await get_daily_basic_sync_service_async()
        adjusted_service = await get_adjusted_sync_service_async()
        trade_date = await self._get_latest_trade_date()
        run_id = self._new_run_id("hist")
        started_at = now_utc_naive()
        daily_missing_dates = await daily_service._get_missing_trade_dates(trade_date) if trade_date else []
        daily_basic_missing_dates = await daily_basic_service._get_missing_trade_dates(trade_date) if trade_date else []
        stage_results = {"daily": "pending", "daily_basic": "pending", "adjusted": "pending"}
        try:
            await daily_service.sync_daily_quotes(force=force, backfill=True)
            stage_results["daily"] = "completed"
            await self._stamp_lineage_for_trade_dates(
                trade_dates=daily_missing_dates + ([trade_date] if trade_date else []),
                lineage_key="price",
                source="tushare",
                interface="daily",
                writer_job="historical_quotes_sync",
                writer_mode="incremental",
                run_id=run_id,
            )
            await daily_basic_service.sync_daily_basic(force=force, backfill=True)
            stage_results["daily_basic"] = "completed"
            await self._stamp_lineage_for_trade_dates(
                trade_dates=daily_basic_missing_dates + ([trade_date] if trade_date else []),
                lineage_key="metrics",
                source="tushare",
                interface="daily_basic",
                writer_job="historical_quotes_sync",
                writer_mode="incremental",
                run_id=run_id,
            )
            await adjusted_service.sync_adjusted(trade_date=trade_date)
            stage_results["adjusted"] = "completed"
            await self._stamp_lineage_for_trade_dates(
                trade_dates=[trade_date] if trade_date else [],
                lineage_key="adjusted",
                source="tushare",
                interface="adj_factor",
                writer_job="historical_quotes_sync",
                writer_mode="incremental",
                run_id=run_id,
            )
            status = "completed"
        except Exception as exc:
            status = "partial_success" if stage_results["daily"] == "completed" else "failed"
            await self._record_chain_status(
                job="historical_quotes_sync",
                mode="incremental",
                trade_date=trade_date,
                status=status,
                details={
                    "stages": stage_results,
                    "force": force,
                    "run_id": run_id,
                    "error": str(exc),
                },
            )
            await self._record_run_audit(
                run_id=run_id,
                job="historical_quotes_sync",
                mode="incremental",
                status=status,
                started_at=started_at,
                finished_at=now_utc_naive(),
                scope={"trade_dates": daily_missing_dates + ([trade_date] if trade_date else []), "symbols": None},
                stages=stage_results,
                error=str(exc),
            )
            raise

        await self._record_chain_status(
            job="historical_quotes_sync",
            mode="incremental",
            trade_date=trade_date,
            status=status,
            details={
                "stages": stage_results,
                "force": force,
                "run_id": run_id,
            },
        )
        await self._record_run_audit(
            run_id=run_id,
            job="historical_quotes_sync",
            mode="incremental",
            status=status,
            started_at=started_at,
            finished_at=now_utc_naive(),
            scope={"trade_dates": daily_missing_dates + daily_basic_missing_dates + ([trade_date] if trade_date else []), "symbols": None},
            stages=stage_results,
        )
        return {
            "job": "historical_quotes_sync",
            "mode": "incremental",
            "trade_date": trade_date,
            "run_id": run_id,
            "stages": stage_results,
        }

    async def backfill_range(self, start_date: str, end_date: str) -> dict:
        """按日期范围回补历史主链。"""
        daily_service = await get_daily_historical_sync_service()
        daily_basic_service = await get_daily_basic_sync_service_async()
        adjusted_service = await get_adjusted_sync_service_async()
        run_id = self._new_run_id("hist")
        started_at = now_utc_naive()
        trade_dates = self._get_trading_days_in_range(start_date, end_date)
        stage_results = {"daily": "pending", "daily_basic": "pending", "adjusted": "pending"}
        try:
            await daily_service.backfill_date_range(start_date, end_date)
            stage_results["daily"] = "completed"
            await self._stamp_lineage_for_trade_dates(
                trade_dates=trade_dates,
                lineage_key="price",
                source="tushare",
                interface="daily",
                writer_job="historical_quotes_sync",
                writer_mode="backfill_range",
                run_id=run_id,
            )
            for trade_date in trade_dates:
                await daily_basic_service.sync_daily_basic(
                    trade_date=trade_date,
                    backfill=False,
                    force=True,
                )
            stage_results["daily_basic"] = "completed"
            await self._stamp_lineage_for_trade_dates(
                trade_dates=trade_dates,
                lineage_key="metrics",
                source="tushare",
                interface="daily_basic",
                writer_job="historical_quotes_sync",
                writer_mode="backfill_range",
                run_id=run_id,
            )
            for td in trade_dates:
                await adjusted_service.sync_adjusted(trade_date=td)
            stage_results["adjusted"] = "completed"
            await self._stamp_lineage_for_trade_dates(
                trade_dates=trade_dates,
                lineage_key="adjusted",
                source="tushare",
                interface="adj_factor",
                writer_job="historical_quotes_sync",
                writer_mode="backfill_range",
                run_id=run_id,
            )
            status = "completed"
        except Exception as exc:
            status = "partial_success" if stage_results["daily"] == "completed" else "failed"
            await self._record_chain_status(
                job="historical_quotes_sync",
                mode="backfill_range",
                trade_date=end_date,
                status=status,
                details={
                    "start_date": start_date,
                    "end_date": end_date,
                    "trade_dates": trade_dates,
                    "stages": stage_results,
                    "run_id": run_id,
                    "error": str(exc),
                },
            )
            await self._record_run_audit(
                run_id=run_id,
                job="historical_quotes_sync",
                mode="backfill_range",
                status=status,
                started_at=started_at,
                finished_at=now_utc_naive(),
                scope={"trade_dates": trade_dates, "symbols": None},
                stages=stage_results,
                error=str(exc),
            )
            raise

        await self._record_chain_status(
            job="historical_quotes_sync",
            mode="backfill_range",
            trade_date=end_date,
            status=status,
            details={
                "start_date": start_date,
                "end_date": end_date,
                "trade_dates": trade_dates,
                "stages": stage_results,
                "run_id": run_id,
            },
        )
        await self._record_run_audit(
            run_id=run_id,
            job="historical_quotes_sync",
            mode="backfill_range",
            status=status,
            started_at=started_at,
            finished_at=now_utc_naive(),
            scope={"trade_dates": trade_dates, "symbols": None},
            stages=stage_results,
        )
        return {
            "job": "historical_quotes_sync",
            "mode": "backfill_range",
            "start_date": start_date,
            "end_date": end_date,
            "run_id": run_id,
            "trade_dates": trade_dates,
            "stages": stage_results,
        }

    async def full_refresh_all_history(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        """全市场全覆盖刷新历史主链。"""
        daily_service = await get_daily_historical_sync_service()
        daily_basic_service = await get_daily_basic_sync_service_async()
        run_id = self._new_run_id("hist-full")
        started_at = now_utc_naive()

        try:
            daily_result = await daily_service.full_refresh_all_history(
                start_date=start_date,
                end_date=end_date,
            )
            await self._stamp_lineage_for_trade_dates(
                trade_dates=self._get_trading_days_in_range(daily_result["start_date"], daily_result["end_date"]),
                lineage_key="price",
                source="tushare",
                interface="daily",
                writer_job="historical_quotes_full_refresh",
                writer_mode="full_refresh_all",
                run_id=run_id,
            )
            daily_basic_result = await daily_basic_service.full_refresh_all_history(
                start_date=daily_result["start_date"],
                end_date=daily_result["end_date"],
            )
            await self._stamp_lineage_for_trade_dates(
                trade_dates=self._get_trading_days_in_range(daily_result["start_date"], daily_result["end_date"]),
                lineage_key="metrics",
                source="tushare",
                interface="daily_basic",
                writer_job="historical_quotes_full_refresh",
                writer_mode="full_refresh_all",
                run_id=run_id,
            )
            status = "completed"
        except Exception as exc:
            await self._record_chain_status(
                job="historical_quotes_full_refresh",
                mode="full_refresh_all",
                trade_date=end_date,
                status="failed",
                details={
                    "start_date": start_date,
                    "end_date": end_date,
                    "run_id": run_id,
                    "error": str(exc),
                },
            )
            await self._record_run_audit(
                run_id=run_id,
                job="historical_quotes_full_refresh",
                mode="full_refresh_all",
                status="failed",
                started_at=started_at,
                finished_at=now_utc_naive(),
                scope={"trade_dates": None, "symbols": None},
                stages={"daily": "failed", "daily_basic": "pending"},
                error=str(exc),
            )
            raise

        await self._record_chain_status(
            job="historical_quotes_full_refresh",
            mode="full_refresh_all",
            trade_date=daily_result["end_date"],
            status=status,
            details={
                "start_date": daily_result["start_date"],
                "end_date": daily_result["end_date"],
                "run_id": run_id,
                "daily": daily_result,
                "daily_basic": daily_basic_result,
            },
        )
        await self._record_run_audit(
            run_id=run_id,
            job="historical_quotes_full_refresh",
            mode="full_refresh_all",
            status=status,
            started_at=started_at,
            finished_at=now_utc_naive(),
            scope={
                "trade_dates": self._get_trading_days_in_range(daily_result["start_date"], daily_result["end_date"]),
                "symbols": None,
            },
            stages={"daily": "completed", "daily_basic": "completed"},
        )
        return {
            "job": "historical_quotes_full_refresh",
            "mode": "full_refresh_all",
            "run_id": run_id,
            "daily": daily_result,
            "daily_basic": daily_basic_result,
        }

    async def full_refresh_symbol(
        self,
        symbol: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
    ) -> dict:
        """单股全覆盖刷新历史主链。"""
        daily_service = await get_daily_historical_sync_service()
        daily_basic_service = await get_daily_basic_sync_service_async()
        run_id = self._new_run_id("hist-symbol")
        started_at = now_utc_naive()

        try:
            daily_result = await daily_service.full_refresh_symbol(
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
            )
            await self._stamp_lineage_for_symbol_range(
                symbol=symbol,
                start_date=daily_result["start_date"],
                end_date=daily_result["end_date"],
                lineage_key="price",
                source="tushare",
                interface="daily",
                writer_job="historical_quotes_sync",
                writer_mode="full_refresh_symbol",
                run_id=run_id,
            )
            daily_basic_result = await daily_basic_service.full_refresh_symbol(
                symbol=symbol,
                start_date=daily_result["start_date"],
                end_date=daily_result["end_date"],
            )
            await self._stamp_lineage_for_symbol_range(
                symbol=symbol,
                start_date=daily_result["start_date"],
                end_date=daily_result["end_date"],
                lineage_key="metrics",
                source="tushare",
                interface="daily_basic",
                writer_job="historical_quotes_sync",
                writer_mode="full_refresh_symbol",
                run_id=run_id,
            )
            status = "completed"
        except Exception as exc:
            await self._record_chain_status(
                job="historical_quotes_sync",
                mode="full_refresh_symbol",
                trade_date=end_date,
                status="failed",
                details={
                    "symbol": symbol,
                    "start_date": start_date,
                    "end_date": end_date,
                    "run_id": run_id,
                    "error": str(exc),
                },
            )
            await self._record_run_audit(
                run_id=run_id,
                job="historical_quotes_sync",
                mode="full_refresh_symbol",
                status="failed",
                started_at=started_at,
                finished_at=now_utc_naive(),
                scope={"trade_dates": None, "symbols": [str(symbol).zfill(6)]},
                stages={"daily": "failed", "daily_basic": "pending"},
                error=str(exc),
            )
            raise

        await self._record_chain_status(
            job="historical_quotes_sync",
            mode="full_refresh_symbol",
            trade_date=daily_result["end_date"],
            status=status,
            details={
                "symbol": symbol,
                "start_date": daily_result["start_date"],
                "end_date": daily_result["end_date"],
                "run_id": run_id,
                "daily": daily_result,
                "daily_basic": daily_basic_result,
            },
        )
        await self._record_run_audit(
            run_id=run_id,
            job="historical_quotes_sync",
            mode="full_refresh_symbol",
            status=status,
            started_at=started_at,
            finished_at=now_utc_naive(),
            scope={
                "trade_dates": self._get_trading_days_in_range(daily_result["start_date"], daily_result["end_date"]),
                "symbols": [str(symbol).zfill(6)],
            },
            stages={"daily": "completed", "daily_basic": "completed"},
        )
        return {
            "job": "historical_quotes_sync",
            "mode": "full_refresh_symbol",
            "symbol": symbol,
            "run_id": run_id,
            "daily": daily_result,
            "daily_basic": daily_basic_result,
        }

    def _new_run_id(self, prefix: str) -> str:
        return f"{prefix}-{now_utc_naive().strftime('%Y%m%d-%H%M%S')}-{uuid4().hex[:8]}"

    async def _get_latest_trade_date(self) -> Optional[str]:
        from tradingagents.dataflows.data_source_manager import find_latest_trade_date_unified_async

        return await find_latest_trade_date_unified_async()

    def _get_trading_days_in_range(self, start_date: str, end_date: str) -> list[str]:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d")
        end_dt = datetime.strptime(end_date, "%Y-%m-%d")
        dates: list[str] = []
        current = start_dt
        while current <= end_dt:
            if current.weekday() < 5:
                dates.append(current.strftime("%Y-%m-%d"))
            current += timedelta(days=1)
        return dates

    async def _record_chain_status(
        self,
        *,
        job: str,
        mode: str,
        trade_date: Optional[str],
        status: str,
        details: dict,
    ) -> None:
        """记录主链级状态快照。"""
        try:
            db = get_database()
            doc = {
                "job": job,
                "mode": mode,
                "status": status,
                "sync_time": now_utc_naive(),
                "trade_date": trade_date,
                "details": details,
            }
            await db.sync_status.update_one(
                {"job": job},
                {"$set": doc},
                upsert=True,
            )
            if trade_date:
                await db.sync_status.update_one(
                    {"job": f"{job}:{trade_date}"},
                    {"$set": doc | {"job": f"{job}:{trade_date}"}},
                    upsert=True,
                )
        except Exception as exc:
            logger.error(f"❌ 记录历史主链状态失败: {exc}")

    async def _stamp_lineage_for_trade_dates(
        self,
        *,
        trade_dates: list[str],
        lineage_key: str,
        source: str,
        interface: str,
        writer_job: str,
        writer_mode: str,
        run_id: str,
    ) -> None:
        unique_dates = sorted({d for d in trade_dates if d})
        if not unique_dates:
            return

        db = get_database()
        stamp_time = now_utc_naive()
        # 分批写入，每批最多 100 个日期，避免 $in 数组过大导致 MongoDB 超时
        BATCH = 100
        for i in range(0, len(unique_dates), BATCH):
            batch = unique_dates[i:i + BATCH]
            await db.stock_daily_quotes.update_many(
                {"trade_date": {"$in": batch}, "period": "daily"},
            {
                "$set": {
                    f"lineage.{lineage_key}.source": source,
                    f"lineage.{lineage_key}.interface": interface,
                    f"lineage.{lineage_key}.writer_job": writer_job,
                    f"lineage.{lineage_key}.writer_mode": writer_mode,
                    f"lineage.{lineage_key}.run_id": run_id,
                    f"lineage.{lineage_key}.updated_at": stamp_time,
                    "writer_job": writer_job,
                    "last_run_id": run_id,
                    "updated_at": stamp_time,
                }
            },
        )

    async def _stamp_lineage_for_symbol_range(
        self,
        *,
        symbol: str,
        start_date: str,
        end_date: str,
        lineage_key: str,
        source: str,
        interface: str,
        writer_job: str,
        writer_mode: str,
        run_id: str,
    ) -> None:
        if not start_date or not end_date:
            return

        db = get_database()
        stamp_time = now_utc_naive()
        await db.stock_daily_quotes.update_many(
            {
                "symbol": str(symbol).zfill(6),
                "trade_date": {"$gte": start_date, "$lte": end_date},
                "period": "daily",
            },
            {
                "$set": {
                    f"lineage.{lineage_key}.source": source,
                    f"lineage.{lineage_key}.interface": interface,
                    f"lineage.{lineage_key}.writer_job": writer_job,
                    f"lineage.{lineage_key}.writer_mode": writer_mode,
                    f"lineage.{lineage_key}.run_id": run_id,
                    f"lineage.{lineage_key}.updated_at": stamp_time,
                    "writer_job": writer_job,
                    "last_run_id": run_id,
                    "updated_at": stamp_time,
                }
            },
        )

    async def _record_run_audit(
        self,
        *,
        run_id: str,
        job: str,
        mode: str,
        status: str,
        started_at,
        finished_at,
        scope: dict,
        stages: dict,
        error: Optional[str] = None,
    ) -> None:
        """写入历史主链执行审计。"""
        try:
            db = get_database()
            doc = {
                "run_id": run_id,
                "job": job,
                "mode": mode,
                "status": status,
                "started_at": started_at,
                "finished_at": finished_at,
                "scope": scope,
                "stages": stages,
                "error": error,
                "updated_at": now_utc_naive(),
            }
            await db.data_sync_runs.update_one(
                {"run_id": run_id},
                {"$set": doc},
                upsert=True,
            )
        except Exception as exc:
            logger.error(f"❌ 记录历史主链执行审计失败: {exc}")


_historical_quotes_sync_service: Optional[HistoricalQuotesSyncService] = None


async def get_historical_quotes_sync_service() -> HistoricalQuotesSyncService:
    global _historical_quotes_sync_service
    if _historical_quotes_sync_service is None:
        _historical_quotes_sync_service = HistoricalQuotesSyncService()
    return _historical_quotes_sync_service
