"""
最新估值指标读取模块

时间敏感估值指标只认 stock_daily_quotes 最新 trade_date 记录。
不读取 stock_basic_info 的 PE/PB/市值/换手率，也不做任何回填。
"""
import logging
from typing import Optional, Dict, Any

from tradingagents.utils.market_cap_utils import (
    build_daily_price_filter,
    build_daily_basic_metric_filter,
    extract_latest_market_caps_from_daily_quote,
    extract_latest_quote_metrics,
    merge_latest_quote_with_metrics,
    wan_to_yi,
)

logger = logging.getLogger(__name__)


def _get_sync_db(db_client=None):
    if db_client is None:
        from tradingagents.config.database_manager import get_database_manager

        db_manager = get_database_manager()
        if not db_manager.is_mongodb_available():
            return None
        db_client = db_manager.get_mongodb_client()

    client_type = type(db_client).__name__
    if "AsyncIOMotorClient" in client_type or "Motor" in client_type:
        from app.core.database import get_mongo_db_sync

        return get_mongo_db_sync()
    return db_client


def _load_latest_daily_quote(symbol: str, db_client=None) -> Optional[Dict[str, Any]]:
    client = _get_sync_db(db_client)
    if client is None:
        logger.error("MongoDB不可用，无法读取 stock_daily_quotes")
        return None

    db = client["tradingagents"]
    code6 = str(symbol).zfill(6)
    latest_quote = db.stock_daily_quotes.find_one(
        {"symbol": code6, **build_daily_price_filter()},
        sort=[("trade_date", -1)],
        projection={"_id": 0},
    )
    if not latest_quote:
        logger.warning(f"stock_daily_quotes 中未找到股票 {code6} 的最新记录")
        return None
    latest_metrics_doc = db.stock_daily_quotes.find_one(
        {
            "symbol": code6,
            **build_daily_basic_metric_filter(),
        },
        sort=[("trade_date", -1)],
        projection={"_id": 0},
    )
    return merge_latest_quote_with_metrics(latest_quote, latest_metrics_doc)


def calculate_realtime_pe_pb(
    symbol: str,
    db_client=None
) -> Optional[Dict[str, Any]]:
    """
    返回最新价格文档，并为 daily_basic 指标回退到最近一个有值的交易日。
    """
    latest_quote = _load_latest_daily_quote(symbol, db_client)
    if not latest_quote:
        return None

    market_caps = extract_latest_market_caps_from_daily_quote(latest_quote)
    latest_metrics = extract_latest_quote_metrics(latest_quote)
    result = {
        "pe": latest_metrics.get("pe"),
        "pb": latest_metrics.get("pb"),
        "pe_ttm": latest_metrics.get("pe_ttm"),
        "pb_mrq": latest_metrics.get("pb_mrq"),
        "price": latest_metrics.get("close"),
        "market_cap": wan_to_yi(market_caps.get("total_mv_wan")),
        "updated_at": latest_quote.get("updated_at"),
        "trade_date": latest_metrics.get("trade_date"),
        "source": "stock_daily_quotes_latest_with_metric_fallback",
        "is_realtime": False,
        "note": "价格取最新日线，估值指标在 stock_daily_quotes 中回退到最近一个有值的交易日",
    }
    logger.info(
        f"✅ [最新估值指标] {str(symbol).zfill(6)} "
        f"trade_date={result['trade_date']} PE={result['pe']} PE_TTM={result['pe_ttm']} PB={result['pb']}"
    )
    return result


def validate_pe_pb(pe: Optional[float], pb: Optional[float]) -> bool:
    if pe is not None and (pe < -100 or pe > 1000):
        logger.warning(f"PE异常: {pe}")
        return False
    if pb is not None and (pb < 0.1 or pb > 100):
        logger.warning(f"PB异常: {pb}")
        return False
    return True


def get_latest_pe_pb(
    symbol: str,
    db_client=None
) -> Dict[str, Any]:
    """
    读取 stock_daily_quotes 最新估值指标。
    """
    logger.info(f"🔄 [估值指标读取] 读取股票 {symbol} 的最新日度估值指标")
    metrics = calculate_realtime_pe_pb(symbol, db_client)
    if not metrics:
        logger.warning(f"⚠️ [估值指标读取] stock_daily_quotes 无可用记录: {symbol}")
        return {}

    pe = metrics.get("pe_ttm") if metrics.get("pe_ttm") is not None else metrics.get("pe")
    pb = metrics.get("pb")
    if not validate_pe_pb(pe, pb):
        logger.warning(f"⚠️ [估值指标读取] 指标超出合理范围，但仍保持原值返回: {symbol}")
    return metrics


def get_pe_pb_with_fallback(
    symbol: str,
    db_client=None
) -> Dict[str, Any]:
    """兼容旧调用名；内部不再做 fallback。"""
    return get_latest_pe_pb(symbol, db_client)
