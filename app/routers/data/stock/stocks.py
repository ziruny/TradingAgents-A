"""
股票详情相关API
- 统一响应包: {success, data, message, timestamp}
- 所有端点均需鉴权 (Bearer Token)
- 路径前缀在 main.py 中挂载为 /api，当前路由自身前缀为 /stocks
"""
from typing import Optional, Dict, Any, List, Tuple
from fastapi import APIRouter, Depends, HTTPException, status, Query
import logging
import re
import math
from datetime import datetime, timedelta

import requests

from app.routers.core.auth import get_current_user
from app.core.rbac import require_permissions, require_any_permission
from app.core.database import get_mongo_db
from app.core.response import ok
from app.services.data.stock.unified_stock_service import UnifiedStockService
from tradingagents.utils.market_cap_utils import (
    build_daily_price_filter,
    build_daily_basic_metric_filter,
    extract_latest_market_caps_from_daily_quote,
    extract_latest_quote_metrics,
    merge_latest_quote_with_metrics,
    wan_to_yi,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/stocks",
    tags=["stocks"],
    dependencies=[Depends(require_any_permission(["app.stocks.access", "app.research.access"]))],
)


def _clean_float(value: Any) -> Optional[float]:
    """
    清理浮点数值，将 nan/inf 转换为 None
    """
    if value is None:
        return None
    try:
        f = float(value)
        if math.isnan(f) or math.isinf(f):
            return None
        return f
    except (ValueError, TypeError):
        return None


def _zfill_code(code: str) -> str:
    try:
        s = str(code).strip()
        if len(s) == 6 and s.isdigit():
            return s
        return s.zfill(6)
    except Exception:
        return str(code)


async def _get_latest_a_share_snapshot(db, code6: str) -> Optional[Dict[str, Any]]:
    return await db["stock_daily_quotes"].find_one(
        {"symbol": code6, "period": "daily"},
        {"_id": 0},
        sort=[("trade_date", -1)],
    )


async def _get_foreign_latest_quote(db, market: str, code: str) -> Optional[Dict[str, Any]]:
    collection_map = {
        "HK": "stock_daily_quotes_hk",
        "US": "stock_daily_quotes_us",
    }
    collection_name = collection_map.get(market)
    if not collection_name:
        return None
    return await db[collection_name].find_one(
        {"$or": [{"symbol": code}, {"code": code}]},
        {"_id": 0},
        sort=[("trade_date", -1)],
    )


async def _get_foreign_latest_kline_metadata(db, market: str, code: str) -> Optional[Dict[str, Any]]:
    collection_map = {
        "HK": "stock_daily_quotes_hk",
        "US": "stock_daily_quotes_us",
    }
    collection_name = collection_map.get(market)
    if not collection_name:
        return None
    return await db[collection_name].find_one(
        {"$or": [{"symbol": code}, {"code": code}]},
        {"trade_date": 1, "updated_at": 1, "_id": 0},
        sort=[("trade_date", -1)],
    )


async def _get_foreign_news_metadata(db, market: str, code: str) -> Optional[Dict[str, Any]]:
    collection_map = {
        "HK": "stock_news_hk",
        "US": "stock_news_us",
    }
    collection_name = collection_map.get(market)
    if not collection_name:
        return None
    return await db[collection_name].find_one(
        {
            "$or": [
                {"symbol": code},
                {"code": code},
                {"symbols": code},
            ]
        },
        {"publish_time": 1, "updated_at": 1, "_id": 0},
        sort=[("publish_time", -1)],
    )


def _detect_market_and_code(code: str) -> Tuple[str, str]:
    """
    检测股票代码的市场类型并标准化代码

    Args:
        code: 股票代码

    Returns:
        (market, normalized_code): 市场类型和标准化后的代码
            - CN: A股（6位数字）
            - HK: 港股（4-5位数字或带.HK后缀）
            - US: 美股（字母代码）
    """
    code = code.strip().upper()

    # 数字货币：BINANCE:BTCUSDT 或 BTCUSDT
    if ":" in code:
        prefix, rest = code.split(":", 1)
        if prefix == "BINANCE" and rest:
            normalized = re.sub(r"[^A-Z0-9]", "", rest)
            if normalized:
                return ("CRYPTO", normalized)
    if re.match(r"^[A-Z0-9]{5,20}$", code) and re.search(r"(USDT|USD)$", code):
        return ("CRYPTO", code)

    # 数字货币：支持 BTC-USDT / BTC_USDT / BTC/USDT 等输入
    if any(sep in code for sep in ["-", "_", "/"]):
        normalized = re.sub(r"[^A-Z0-9]", "", code)
        if re.match(r"^[A-Z0-9]{5,20}$", normalized) and re.search(r"(USDT|USD)$", normalized):
            return ("CRYPTO", normalized)

    # 港股：带.HK后缀
    if code.endswith('.HK'):
        return ('HK', code[:-3].zfill(5))  # 移除.HK，补齐到5位

    # 美股：纯字母
    if re.match(r'^[A-Z]+$', code):
        return ('US', code)

    # 港股：4-5位数字
    if re.match(r'^\d{4,5}$', code):
        return ('HK', code.zfill(5))  # 补齐到5位

    # A股：6位数字
    if re.match(r'^\d{6}$', code):
        return ('CN', code)

    # 默认当作A股处理
    return ('CN', _zfill_code(code))


def _binance_get_json(path: str, params: Dict[str, Any]) -> Any:
    urls = [
        f"https://api.binance.com{path}",
        f"https://api1.binance.com{path}",
        f"https://api2.binance.com{path}",
        f"https://api3.binance.com{path}",
        f"https://data-api.binance.vision{path}",
    ]
    last_err: Exception | None = None
    for url in urls:
        for _ in range(2):
            try:
                resp = requests.get(
                    url,
                    params=params,
                    timeout=8,
                    headers={"User-Agent": "Mozilla/5.0"},
                )
                if resp.status_code != 200:
                    try:
                        err_json = resp.json()
                        if isinstance(err_json, dict) and ("code" in err_json or "msg" in err_json):
                            raise RuntimeError(f"HTTP {resp.status_code}: {err_json}; url={url}; params={params}")
                    except Exception:
                        pass
                    raise RuntimeError(f"HTTP {resp.status_code}: {resp.text[:200]}; url={url}; params={params}")
                data = resp.json()
                if isinstance(data, dict) and ("code" in data and "msg" in data):
                    raise RuntimeError(f"Binance错误响应: {data}; url={url}; params={params}")
                return data
            except Exception as e:
                last_err = e
                continue
    raise RuntimeError(f"Binance请求失败: {last_err}; path={path}; params={params}")


@router.get("/{code}/quote", response_model=dict)
async def get_quote(
    code: str,
    current_user: dict = Depends(get_current_user)
):
    """
    获取股票实时行情（支持A股/港股/美股）

    自动识别市场类型：
    - 6位数字 → A股
    - 4位数字或.HK → 港股
    - 纯字母 → 美股

    参数：
    - code: 股票代码

    返回字段（data内，蛇形命名）:
      - code, name, market
      - price(close), change_percent(pct_chg), amount, prev_close(估算)
      - turnover_rate, amplitude（振幅，替代量比）
      - trade_date, updated_at
    """
    # 检测市场类型
    market, normalized_code = _detect_market_and_code(code)

    # TODO(阶段5): 加密货币需建立 ingestion + read model，当前为已知例外 — 直接调用 Binance API 违反 `功能 => 数据库`
    # 数字货币：使用 Binance 公共接口
    if market == 'CRYPTO':
        try:
            data = _binance_get_json("/api/v3/ticker/price", {"symbol": normalized_code})
            quote = {
                "code": normalized_code,
                "name": normalized_code,
                "market": "CRYPTO",
                "price": _clean_float(data.get("price")) if data.get("price") is not None else None,
                "open": None,
                "high": None,
                "low": None,
                "volume": None,
                "amount": None,
                "change_percent": None,
                "prev_close": None,
                "turnover_rate": None,
                "amplitude": None,
                "turnover_rate_date": None,
                "amplitude_date": None,
                "trade_date": datetime.now().strftime('%Y-%m-%d'),
                "updated_at": datetime.now().isoformat(),
                "currency": "USDT",
                "source": "binance"
            }
            return ok(data=quote)
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"获取数字货币行情失败: {str(e)}"
            )

    # 港股和美股：使用新服务
    if market in ['HK', 'US']:
        db = get_mongo_db()
        unified_service = UnifiedStockService(db)
        quote_doc = await _get_foreign_latest_quote(db, market, normalized_code)
        info_doc = await unified_service.get_stock_info(market, normalized_code)

        if not quote_doc and not info_doc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到该股票的任何信息")

        quote = {
            "code": normalized_code,
            "name": (info_doc or {}).get("name"),
            "market": market,
            "price": (quote_doc or {}).get("close"),
            "open": (quote_doc or {}).get("open"),
            "high": (quote_doc or {}).get("high"),
            "low": (quote_doc or {}).get("low"),
            "volume": (quote_doc or {}).get("volume"),
            "amount": (quote_doc or {}).get("amount"),
            "change_percent": (quote_doc or {}).get("pct_chg"),
            "prev_close": (quote_doc or {}).get("pre_close"),
            "turnover_rate": (quote_doc or {}).get("turnover_rate"),
            "amplitude": None,
            "turnover_rate_date": (quote_doc or {}).get("trade_date"),
            "amplitude_date": None,
            "trade_date": (quote_doc or {}).get("trade_date"),
            "updated_at": (quote_doc or {}).get("updated_at") or (info_doc or {}).get("updated_at"),
            "currency": (quote_doc or {}).get("currency") or (info_doc or {}).get("currency"),
            "source": "database",
            "query_mode": "database_only",
            "has_data": quote_doc is not None,
        }
        return ok(data=quote)

    # A股：使用现有逻辑
    db = get_mongo_db()
    code6 = normalized_code

    q = await _get_latest_a_share_snapshot(db, code6)

    b = await db["stock_basic_info"].find_one(
        {"code": code6},
        {"_id": 0},
        sort=[("updated_at", -1)],
    )

    if not q and not b:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到该股票的任何信息")

    close = (q or {}).get("close")
    pct = (q or {}).get("pct_chg")
    pre_close_saved = (q or {}).get("pre_close")
    prev_close = pre_close_saved
    if prev_close is None:
        try:
            if close is not None and pct is not None:
                prev_close = round(float(close) / (1.0 + float(pct) / 100.0), 4)
        except Exception:
            prev_close = None

    turnover_rate = (q or {}).get("turnover_rate")
    turnover_rate_date = None
    if turnover_rate is None:
        turnover_rate = (b or {}).get("turnover_rate")
        turnover_rate_date = (b or {}).get("trade_date")  # 来自日度数据
    else:
        turnover_rate_date = (q or {}).get("trade_date")  # 来自实时数据

    # 🔥 计算振幅（amplitude）替代量比（volume_ratio）
    # 振幅 = (最高价 - 最低价) / 昨收价 × 100%
    amplitude = None
    amplitude_date = None
    try:
        high = (q or {}).get("high")
        low = (q or {}).get("low")
        logger.info(f"🔍 计算振幅: high={high}, low={low}, prev_close={prev_close}")
        if high is not None and low is not None and prev_close is not None and prev_close > 0:
            amplitude = round((float(high) - float(low)) / float(prev_close) * 100, 2)
            amplitude_date = (q or {}).get("trade_date")  # 来自实时数据
            logger.info(f"  ✅ 振幅计算成功: {amplitude}%")
        else:
            logger.warning(f"  ⚠️ 数据不完整，无法计算振幅")
    except Exception as e:
        logger.warning(f"  ❌ 计算振幅失败: {e}")
        amplitude = None

    data = {
        "code": code6,
        "name": (b or {}).get("name"),
        "market": (b or {}).get("market"),
        "price": close,
        "change_percent": pct,
        "amount": (q or {}).get("amount"),
        "volume": (q or {}).get("volume"),
        "open": (q or {}).get("open"),
        "high": (q or {}).get("high"),
        "low": (q or {}).get("low"),
        "prev_close": prev_close,
        # 🔥 优先使用实时数据，降级到日度数据
        "turnover_rate": turnover_rate,
        "amplitude": amplitude,  # 🔥 新增：振幅（替代量比）
        "turnover_rate_date": turnover_rate_date,  # 🔥 新增：换手率数据日期
        "amplitude_date": amplitude_date,  # 🔥 新增：振幅数据日期
        "trade_date": (q or {}).get("trade_date"),
        "updated_at": (q or {}).get("updated_at"),
    }

    return ok(data)


@router.get("/{code}/fundamentals", response_model=dict)
async def get_fundamentals(
    code: str,
    source: Optional[str] = Query(None, description="数据源（兼容参数；不传时读取数据库最新真源记录）"),
    current_user: dict = Depends(get_current_user)
):
    """
    获取基础面快照（支持A股/港股/美股）

    数据来源：
    1. stock_basic_info 集合（基础信息）
    2. stock_financial_data 集合（财务指标：ROE、负债率等）

    参数：
    - code: 股票代码
    - source: 数据源（兼容参数，可选）
    """
    # 检测市场类型
    market, normalized_code = _detect_market_and_code(code)

    # 港股和美股：使用新服务
    if market in ['HK', 'US']:
        db = get_mongo_db()
        unified_service = UnifiedStockService(db)
        info = await unified_service.get_stock_info(market, normalized_code, source=source)
        if not info:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到该股票的基础信息")

        data = {
            "code": normalized_code,
            "name": info.get("name"),
            "industry": info.get("industry"),
            "market": market,
            "sector": info.get("sector") or info.get("market"),
            "pe": info.get("pe"),
            "pb": info.get("pb"),
            "pe_ttm": info.get("pe_ttm"),
            "pb_mrq": info.get("pb_mrq"),
            "ps": info.get("ps"),
            "ps_ttm": info.get("ps_ttm"),
            "pe_source": "database",
            "pe_is_realtime": False,
            "pe_updated_at": info.get("updated_at"),
            "roe": info.get("roe"),
            "debt_ratio": info.get("debt_ratio"),
            "total_mv": info.get("total_mv"),
            "circ_mv": info.get("circ_mv"),
            "mv_is_realtime": False,
            "turnover_rate": info.get("turnover_rate"),
            "volume_ratio": info.get("volume_ratio"),
            "updated_at": info.get("updated_at"),
            "query_mode": "database_only",
            "has_data": True,
        }
        return ok(data)

    # A股：使用现有逻辑
    db = get_mongo_db()
    code6 = normalized_code

    # 1. 获取基础信息（支持数据源筛选）
    query = {"code": code6}

    if source:
        query["source"] = source
    b = await db["stock_basic_info"].find_one(
        query,
        {"_id": 0},
        sort=[("updated_at", -1)],
    )

    if not b:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="未找到该股票的基础信息")

    latest_daily_quote = await db["stock_daily_quotes"].find_one(
        {"symbol": code6, **build_daily_price_filter()},
        {"_id": 0},
        sort=[("trade_date", -1)],
    )
    latest_metrics_quote = await db["stock_daily_quotes"].find_one(
        {
            "symbol": code6,
            **build_daily_basic_metric_filter(),
        },
        {"_id": 0},
        sort=[("trade_date", -1)],
    )
    merged_latest_quote = merge_latest_quote_with_metrics(latest_daily_quote, latest_metrics_quote)
    latest_quote_metrics = extract_latest_quote_metrics(merged_latest_quote)
    latest_market_caps = extract_latest_market_caps_from_daily_quote(merged_latest_quote)

    # 2. 尝试从 stock_financial_data 获取最新财务指标
    financial_data = None
    try:
        financial_query: Dict[str, Any] = {"$or": [{"symbol": code6}, {"code": code6}]}
        if source:
            financial_query["data_source"] = source
        financial_data = await db["stock_financial_data"].find_one(
            financial_query,
            {"_id": 0},
            sort=[("report_period", -1), ("updated_at", -1)],
        )
    except Exception as e:
        logger.error(f"获取财务数据失败: {e}")

    # 3. 从 stock_daily_queries 已获取的数据中提取 PE/PB
    # （extract_latest_quote_metrics 已在 line 467 从 merged_latest_quote 提取了估值指标，
    #  无需再次查询数据库或调用 tradingagents 层函数）
    total_mv_wan = latest_market_caps.get("total_mv_wan")
    total_mv = wan_to_yi(total_mv_wan) if total_mv_wan is not None else None
    circ_mv = wan_to_yi(latest_market_caps.get("circ_mv_wan"))

    data = {
        "code": code6,
        "name": b.get("name"),
        "industry": b.get("industry"),  # 行业（如：银行、软件服务）
        "market": b.get("market"),      # 交易所（如：主板、创业板）

        # 板块信息：使用 market 字段（主板/创业板/科创板/北交所等）
        "sector": b.get("market"),

        # 估值指标：从 stock_daily_quotes 最新记录提取（无需额外查询）
        "pe": latest_quote_metrics.get("pe"),
        "pb": latest_quote_metrics.get("pb"),
        "pe_ttm": latest_quote_metrics.get("pe_ttm"),
        "pb_mrq": latest_quote_metrics.get("pb_mrq"),

        # 🔥 市销率（PS）- 动态计算（使用实时市值）
        "ps": None,
        "ps_ttm": None,

        # PE/PB 数据来源标识
        "pe_source": "stock_daily_quotes",
        "pe_is_realtime": False,
        "pe_updated_at": merged_latest_quote.get("updated_at") if merged_latest_quote else None,

        # ROE（优先从 stock_financial_data 获取，其次从 stock_basic_info）
        "roe": None,

        # 负债率（从 stock_financial_data 获取）
        "debt_ratio": None,

        # 市值：只取 stock_daily_quotes 最新记录
        "total_mv": total_mv,
        "circ_mv": circ_mv,

        # 🔥 市值来源标识
        "mv_is_realtime": False,

        # 交易指标（可能为空）
        "turnover_rate": latest_quote_metrics.get("turnover_rate"),
        "volume_ratio": latest_quote_metrics.get("volume_ratio"),

        "updated_at": merged_latest_quote.get("updated_at") if merged_latest_quote else b.get("updated_at"),
    }

    # 5. 从财务数据中提取 ROE、负债率和计算 PS
    if financial_data:
        # ROE（净资产收益率）
        if financial_data.get("financial_indicators"):
            indicators = financial_data["financial_indicators"]
            data["roe"] = indicators.get("roe")
            data["debt_ratio"] = indicators.get("debt_to_assets")

        # 如果 financial_indicators 中没有，尝试从顶层字段获取
        if data["roe"] is None:
            data["roe"] = financial_data.get("roe")
        if data["debt_ratio"] is None:
            data["debt_ratio"] = financial_data.get("debt_to_assets")

        # 🔥 动态计算 PS（市销率）- 使用实时市值
        # 优先使用 TTM 营业收入，如果没有则使用单期营业收入
        revenue_ttm = financial_data.get("revenue_ttm")
        revenue = financial_data.get("revenue")
        revenue_for_ps = revenue_ttm if revenue_ttm and revenue_ttm > 0 else revenue

        if revenue_for_ps and revenue_for_ps > 0:
            # 🔥 使用实时市值（如果有），否则使用静态市值
            if total_mv and total_mv > 0:
                # 营业收入单位：元，需要转换为亿元
                revenue_yi = revenue_for_ps / 100000000
                ps_calculated = total_mv / revenue_yi
                data["ps"] = round(ps_calculated, 2)
                data["ps_ttm"] = round(ps_calculated, 2) if revenue_ttm else None

    # 6. 如果财务数据中没有 ROE，使用 stock_basic_info 中的
    if data["roe"] is None:
        data["roe"] = b.get("roe")

    return ok(data)


@router.get("/{code}/kline", response_model=dict)
async def get_kline(
    code: str,
    period: str = "day",
    limit: int = 120,
    adj: str = "none",
    current_user: dict = Depends(get_current_user)
):
    """
    获取K线数据（支持A股/港股/美股）

    period: day/week/month/5m/15m/30m/60m
    adj: none/qfq/hfq

    当天最新快照直接从 `stock_daily_quotes` 读取
    """
    import logging
    from datetime import datetime, timedelta, time as dtime
    from zoneinfo import ZoneInfo
    logger = logging.getLogger(__name__)

    valid_periods = {"day","week","month","5m","15m","30m","60m"}
    if period not in valid_periods:
        raise HTTPException(status_code=400, detail=f"不支持的period: {period}")

    # 检测市场类型
    market, normalized_code = _detect_market_and_code(code)

    # TODO(阶段5): 加密货币需建立 ingestion + read model，当前为已知例外 — 直接调用 Binance API 违反 `功能 => 数据库`
    # 数字货币：使用 Binance 公共K线接口
    if market == 'CRYPTO':
        interval_map = {
            "day": "1d",
            "week": "1w",
            "month": "1M",
            "5m": "5m",
            "15m": "15m",
            "30m": "30m",
            "60m": "1h",
        }
        interval = interval_map.get(period)
        if not interval:
            raise HTTPException(status_code=400, detail=f"不支持的period: {period}")
        try:
            klines = _binance_get_json(
                "/api/v3/klines",
                {
                    "symbol": normalized_code,
                    "interval": interval,
                    "limit": min(int(limit or 120), 1000),
                },
            )
            items: List[Dict[str, Any]] = []
            for k in (klines or []):
                # k: [ openTime, open, high, low, close, volume, closeTime, quoteAssetVolume, trades, ... ]
                ts = int(k[0]) / 1000
                items.append({
                    "time": datetime.fromtimestamp(ts).strftime('%Y-%m-%d %H:%M'),
                    "open": float(k[1]),
                    "high": float(k[2]),
                    "low": float(k[3]),
                    "close": float(k[4]),
                    "volume": float(k[5]),
                    "amount": None,
                })
            return ok(data={
                'code': normalized_code,
                'period': period,
                'items': items,
                'source': 'binance'
            })
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"获取数字货币K线数据失败: {str(e)}"
            )

    # 港股和美股：使用新服务
    if market in ['HK', 'US']:
        db = get_mongo_db()
        unified_service = UnifiedStockService(db)
        kline_docs = await unified_service.get_daily_quotes(
            market=market,
            code=normalized_code,
            limit=limit,
        )
        items = []
        for row in reversed(kline_docs):
            items.append({
                "time": row.get("trade_date", row.get("date", "")),
                "open": _clean_float(row.get("open")),
                "high": _clean_float(row.get("high")),
                "low": _clean_float(row.get("low")),
                "close": _clean_float(row.get("close")),
                "volume": _clean_float(row.get("volume", row.get("vol"))),
                "amount": _clean_float(row.get("amount")),
            })

        data = {
            'code': normalized_code,
            'period': period,
            'items': items,
            'source': 'database',
            'query_mode': 'database_only',
            'has_data': len(items) > 0,
        }
        if not items:
            latest_available = await _get_foreign_latest_kline_metadata(db, market, normalized_code)
            if latest_available:
                data["latest_available_trade_date"] = latest_available.get("trade_date")
                data["latest_db_updated_at"] = latest_available.get("updated_at")
        return ok(data=data)

    # A股：使用现有逻辑
    code_padded = normalized_code
    adj_norm = None if adj in (None, "none", "", "null") else adj
    items = None
    source = None

    # 周期映射：前端 -> MongoDB
    period_map = {
        "day": "daily",
        "week": "weekly",
        "month": "monthly",
        "5m": "5min",
        "15m": "15min",
        "30m": "30min",
        "60m": "60min"
    }
    mongodb_period = period_map.get(period, "daily")

    # 获取当前时间（北京时间）
    from app.core.config import settings
    tz = ZoneInfo(settings.TIMEZONE)
    now = datetime.now(tz)
    today_str_yyyymmdd = now.strftime("%Y%m%d")  # 格式：20251028（用于查询）
    today_str_formatted = now.strftime("%Y-%m-%d")  # 格式：2025-10-28（用于返回）

    # 1. 优先从 MongoDB 缓存获取
    try:
        from tradingagents.dataflows.cache.mongodb_cache_adapter import get_mongodb_cache_adapter
        adapter = get_mongodb_cache_adapter()

        # 计算日期范围
        end_date = now.strftime("%Y-%m-%d")
        start_date = (now - timedelta(days=limit * 2)).strftime("%Y-%m-%d")

        logger.info(f"🔍 尝试从 MongoDB 获取 K 线数据: {code_padded}, period={period} (MongoDB: {mongodb_period}), limit={limit}")
        df = adapter.get_historical_data(code_padded, start_date, end_date, period=mongodb_period)

        if df is not None and not df.empty:
            # 转换 DataFrame 为列表格式
            items = []
            for _, row in df.tail(limit).iterrows():
                item = {
                    "time": row.get("trade_date", row.get("date", "")),  # 前端期望 time 字段
                    "open": _clean_float(row.get("open", 0)),
                    "high": _clean_float(row.get("high", 0)),
                    "low": _clean_float(row.get("low", 0)),
                    "close": _clean_float(row.get("close", 0)),
                    "volume": _clean_float(row.get("volume", row.get("vol", 0))),
                    "amount": _clean_float(row.get("amount", 0)) if "amount" in row else None,
                    "adj_factor": _clean_float(row.get("adj_factor")),
                }
                # 同步 qfq_*/hfq_* 字段供复权映射使用
                for col in row.index:
                    if col.startswith(("qfq_", "hfq_")):
                        item[col] = _clean_float(row[col])
                items.append(item)
            source = "mongodb"
            logger.info(f"✅ 从 MongoDB 获取到 {len(items)} 条 K 线数据")
    except Exception as e:
        logger.warning(f"⚠️ MongoDB 获取 K 线失败: {e}")

    if not items:
        logger.info(f"ℹ️ MongoDB 中暂无 K 线数据: {code_padded}, period={period}")
        items = []
        source = "database"

    # 🔥 3. 检查是否需要添加当天实时数据（仅针对日线）
    if period == "day" and items:
        try:
            # 检查历史数据中是否已有当天的数据（支持两种日期格式）
            has_today_data = any(
                item.get("time") in [today_str_yyyymmdd, today_str_formatted]
                for item in items
            )

            # 判断是否在交易时间内或收盘后缓冲期
            current_time = now.time()
            is_weekday = now.weekday() < 5  # 周一到周五

            # 交易时间：9:30-11:30, 13:00-15:00
            # 收盘后缓冲期：15:00-15:30（确保获取到收盘价）
            is_trading_time = (
                is_weekday and (
                    (dtime(9, 30) <= current_time <= dtime(11, 30)) or
                    (dtime(13, 0) <= current_time <= dtime(15, 30))
                )
            )

            # 🔥 只在交易时间或收盘后缓冲期内才添加实时数据
            # 非交易日（周末、节假日）不添加实时数据
            should_fetch_realtime = is_trading_time

            if should_fetch_realtime:
                logger.info(f"🔥 尝试从 stock_daily_quotes 获取当天最新快照: {code_padded} (交易时间: {is_trading_time}, 已有当天数据: {has_today_data})")

                db = get_mongo_db()
                realtime_quote = await db["stock_daily_quotes"].find_one(
                    {"symbol": code_padded, "period": "daily", "trade_date": today_str_formatted},
                    {"_id": 0},
                )

                if realtime_quote:
                    # 🔥 构造当天的K线数据（使用统一的日期格式 YYYY-MM-DD）
                    today_kline = {
                        "time": today_str_formatted,  # 🔥 使用 YYYY-MM-DD 格式，与历史数据保持一致
                        "open": _clean_float(realtime_quote.get("open", 0)),
                        "high": _clean_float(realtime_quote.get("high", 0)),
                        "low": _clean_float(realtime_quote.get("low", 0)),
                        "close": _clean_float(realtime_quote.get("close", 0)),
                        "volume": _clean_float(realtime_quote.get("volume", 0)),
                        "amount": _clean_float(realtime_quote.get("amount", 0)),
                        "adj_factor": _clean_float(realtime_quote.get("adj_factor")),
                    }

                    # 如果历史数据中已有当天数据，替换；否则追加
                    if has_today_data:
                        # 替换最后一条数据（假设最后一条是当天的）
                        items[-1] = today_kline
                        logger.info(f"✅ 替换当天K线数据: {code_padded}")
                    else:
                        # 追加到末尾
                        items.append(today_kline)
                        logger.info(f"✅ 追加当天K线数据: {code_padded}")

                    source = f"{source}+stock_daily_quotes"
                else:
                    logger.warning(f"⚠️ stock_daily_quotes 中未找到当天数据: {code_padded}")
        except Exception as e:
            logger.warning(f"⚠️ 获取当天实时数据失败（忽略）: {e}")



    # 4. 复权价格计算（使用 adj_factor 公式）
    # 前复权(qfq): close × adj_factor[t] / adj_factor[base]
    # 后复权(hfq): close × adj_factor[t]
    if adj_norm in ("qfq", "hfq") and items:
        base_adj = 1.0
        for item in reversed(items):
            af = item.get("adj_factor")
            if af is not None:
                base_adj = float(af)
                break
        for item in items:
            af = item.get("adj_factor")
            if af is None:
                continue
            factor = float(af) / base_adj if adj_norm == "qfq" else float(af)
            if abs(factor - 1.0) > 0.0001:
                item["open"] = _clean_float(item["open"] * factor) if item["open"] is not None else None
                item["high"] = _clean_float(item["high"] * factor) if item["high"] is not None else None
                item["low"] = _clean_float(item["low"] * factor) if item["low"] is not None else None
                item["close"] = _clean_float(item["close"] * factor) if item["close"] is not None else None

    data = {
        "code": code_padded,
        "period": period,
        "limit": limit,
        "adj": adj if adj else "none",
        "source": source,
        "query_mode": "database_only",
        "has_data": len(items or []) > 0,
        "items": items or []
    }

    if not items:
        try:
            db = get_mongo_db()
            latest_available = await db["stock_daily_quotes"].find_one(
                {"symbol": code_padded, "period": mongodb_period},
                {"trade_date": 1, "updated_at": 1, "_id": 0},
                sort=[("trade_date", -1)],
            )
            if latest_available:
                data["latest_available_trade_date"] = latest_available.get("trade_date")
                data["latest_db_updated_at"] = latest_available.get("updated_at")
        except Exception as e:
            logger.warning(f"⚠️ 获取最新 K 线数据库状态失败: {e}")

    return ok(data)


@router.get("/{code}/news", response_model=dict)
async def get_news(code: str, days: int = 30, limit: int = 50, include_announcements: bool = True, current_user: dict = Depends(get_current_user)):
    """获取新闻与公告（支持A股、港股、美股）"""
    from app.services.data.news.news_data_service import get_news_data_service, NewsQueryParams

    # 检测股票类型
    market, normalized_code = _detect_market_and_code(code)

    if market in ['US', 'HK']:
        db = get_mongo_db()
        collection_name = "stock_news_us" if market == "US" else "stock_news_hk"
        start_time = datetime.utcnow() - timedelta(days=days)
        query = {
            "$and": [
                {
                    "$or": [
                        {"symbol": normalized_code},
                        {"code": normalized_code},
                        {"symbols": normalized_code},
                    ]
                },
                {"publish_time": {"$gte": start_time}},
            ]
        }
        news_list = await db[collection_name].find(query, {"_id": 0}).sort("publish_time", -1).limit(limit).to_list(length=limit)
        latest_doc = await _get_foreign_news_metadata(db, market, normalized_code)
        items = []
        for news in news_list:
            publish_time = news.get("publish_time", "")
            if isinstance(publish_time, datetime):
                publish_time = publish_time.isoformat()
            items.append({
                "title": news.get("title", ""),
                "source": news.get("source", ""),
                "time": publish_time,
                "url": news.get("url", ""),
                "type": "news",
                "content": news.get("content", ""),
                "summary": news.get("summary", ""),
            })
        data = {
            "code": normalized_code,
            "days": days,
            "limit": limit,
            "source": "database",
            "query_mode": "database_only",
            "has_data": len(items) > 0,
            "latest_db_publish_time": latest_doc.get("publish_time") if latest_doc else None,
            "latest_db_updated_at": latest_doc.get("updated_at") if latest_doc else None,
            "items": items,
        }
        return ok(data)
    else:
        # A股：纯数据库查询
        try:
            logger.info(f"=" * 80)
            logger.info(f"📰 开始获取新闻: code={code}, normalized_code={normalized_code}, days={days}, limit={limit}")

            from app.services.data.news.news_data_service import get_news_data_service, NewsQueryParams
            from datetime import datetime, timedelta

            service = await get_news_data_service()
            db = get_mongo_db()

            # 计算时间范围
            hours_back = days * 24

            # 🔥 不设置 start_time 限制，直接查询最新的 N 条新闻
            # 因为数据库中的新闻可能不是最近几天的，而是历史数据
            params = NewsQueryParams(
                symbol=normalized_code,
                limit=limit,
                sort_by="publish_time",
                sort_order=-1
            )

            logger.info(f"🔍 查询参数: symbol={params.symbol}, limit={params.limit} (不限制时间范围)")

            logger.info(f"📊 步骤1: 从数据库查询新闻...")
            news_list = await service.query_news(params)
            logger.info(f"📊 数据库查询结果: 返回 {len(news_list)} 条新闻")

            data_source = "database"
            latest_doc = await db["stock_news"].find_one(
                {"symbol": normalized_code},
                {"publish_time": 1, "updated_at": 1, "_id": 0},
                sort=[("publish_time", -1)],
            )

            # 转换为旧格式（兼容前端）
            logger.info(f"🔄 步骤2: 转换数据格式...")
            items = []
            for news in news_list:
                # 🔥 将 datetime 对象转换为 ISO 字符串
                publish_time = news.get("publish_time", "")
                if isinstance(publish_time, datetime):
                    publish_time = publish_time.isoformat()

                items.append({
                    "title": news.get("title", ""),
                    "source": news.get("source", ""),
                    "time": publish_time,
                    "url": news.get("url", ""),
                    "type": "news",
                    "content": news.get("content", ""),
                    "summary": news.get("summary", "")
                })

            logger.info(f"✅ 转换完成: {len(items)} 条新闻")

            data = {
                "code": normalized_code,
                "days": days,
                "limit": limit,
                "include_announcements": include_announcements,
                "source": data_source,
                "query_mode": "database_only",
                "has_data": len(items) > 0,
                "latest_db_publish_time": latest_doc.get("publish_time") if latest_doc else None,
                "latest_db_updated_at": latest_doc.get("updated_at") if latest_doc else None,
                "items": items
            }

            logger.info(f"📤 最终返回: source={data_source}, items_count={len(items)}")
            logger.info(f"=" * 80)
            return ok(data)

        except Exception as e:
            logger.error(f"❌ 获取新闻失败: {e}", exc_info=True)
            data = {
                "code": normalized_code,
                "days": days,
                "limit": limit,
                "include_announcements": include_announcements,
                "source": None,
                "items": []
            }
            return ok(data)
