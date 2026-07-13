from __future__ import annotations

import math
from typing import Any, Dict, Optional


DAILY_BASIC_METRIC_FIELDS = (
    "total_mv",
    "circ_mv",
    "pe",
    "pe_ttm",
    "pb",
    "pb_mrq",
    "turnover_rate",
    "volume_ratio",
    "ps",
    "ps_ttm",
)


def _to_float(value: Any) -> Optional[float]:
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or math.isinf(number):
        return None
    return number


def build_daily_price_filter() -> Dict[str, Any]:
    return {
        "period": "daily",
        "close": {"$exists": True, "$ne": None},
    }


def extract_latest_market_caps_from_daily_quote(latest_quote: Optional[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    """从 stock_daily_quotes 最新记录提取市值。

    约定：
    - 唯一“最新市值”真源是 stock_daily_quotes 最新 trade_date 的 total_mv/circ_mv
    - 单位固定为“万元”
    - 不在这里回退到 stock_basic_info，避免把静态字段误当作最新值
    """
    latest_quote = latest_quote or {}
    return {
        "total_mv_wan": _to_float(latest_quote.get("total_mv")),
        "circ_mv_wan": _to_float(latest_quote.get("circ_mv")),
        "trade_date": latest_quote.get("trade_date"),
        "source": "stock_daily_quotes_latest",
    }


def wan_to_yi(value_wan: Any) -> Optional[float]:
    number = _to_float(value_wan)
    if number is None:
        return None
    return number / 10000.0


def extract_latest_quote_metrics(latest_quote: Optional[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    """从 stock_daily_quotes 最新记录提取时间敏感指标。"""
    latest_quote = latest_quote or {}
    pb_mrq = _to_float(latest_quote.get("pb_mrq"))
    pb = _to_float(latest_quote.get("pb"))
    return {
        "pe": _to_float(latest_quote.get("pe")),
        "pe_ttm": _to_float(latest_quote.get("pe_ttm")),
        "pb": pb_mrq if pb_mrq is not None else pb,
        "pb_mrq": pb_mrq,
        "turnover_rate": _to_float(latest_quote.get("turnover_rate")),
        "volume_ratio": _to_float(latest_quote.get("volume_ratio")),
        "ps": _to_float(latest_quote.get("ps")),
        "ps_ttm": _to_float(latest_quote.get("ps_ttm")),
        "close": _to_float(latest_quote.get("close")),
        "pct_chg": _to_float(latest_quote.get("pct_chg")),
        "trade_date": latest_quote.get("trade_date"),
    }


def build_daily_basic_metric_filter() -> Dict[str, Any]:
    return {
        "period": "daily",
        "$or": [
            {field: {"$exists": True, "$ne": None}}
            for field in DAILY_BASIC_METRIC_FIELDS
        ]
    }


def merge_latest_quote_with_metrics(
    latest_quote: Optional[Dict[str, Any]],
    metrics_quote: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    merged = dict(latest_quote or {})
    metrics_quote = metrics_quote or {}
    for field in DAILY_BASIC_METRIC_FIELDS:
        value = metrics_quote.get(field)
        if value is not None:
            merged[field] = value
    if metrics_quote.get("trade_date") is not None:
        merged["metrics_trade_date"] = metrics_quote.get("trade_date")
    return merged
