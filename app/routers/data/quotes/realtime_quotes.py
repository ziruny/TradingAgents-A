"""
实时行情API路由
"""
from fastapi import APIRouter, Depends, Query
from typing import List, Optional

from app.core.response import ok, error
from app.core.database import get_database
from app.services.data.quotes.realtime_quotes_service import RealtimeQuotesService
from app.routers.core.auth import get_current_user

router = APIRouter(prefix="/api/quotes/realtime", tags=["实时行情"])


@router.get("/{symbol}")
async def get_realtime_quote(
    symbol: str,
    current_user: dict = Depends(get_current_user),
    db = Depends(get_database)
):
    """
    获取单只股票的实时行情
    
    Args:
        symbol: 6位股票代码（如 000001）
        
    Returns:
        {
            "symbol": "000001",
            "name": "平安银行",
            "close": 12.34,
            "pct_chg": 1.23,
            "volume": 123456789,
            "amount": 1234567890.0,
            "trade_date": "2026-02-05",
            "trade_time": "14:30:00",
            "updated_at": "2026-02-05T14:30:00",
            ...
        }
    """
    service = RealtimeQuotesService(db)
    quote = await service.get_quote(symbol)
    
    if quote is None:
        return error(message=f"未找到股票 {symbol} 的实时行情", code=404)
    
    return ok(data=quote)


@router.get("")
async def get_realtime_quotes_batch(
    symbols: Optional[str] = Query(None, description="股票代码列表，逗号分隔"),
    limit: Optional[int] = Query(None, description="限制返回数量"),
    current_user: dict = Depends(get_current_user),
    db = Depends(get_database)
):
    """
    批量获取实时行情
    
    Args:
        symbols: 股票代码列表，逗号分隔（如 000001,000002,000003）
                如果不提供，返回所有股票的实时行情
        limit: 限制返回数量（仅在不提供 symbols 时有效）
        
    Returns:
        批量查询（提供 symbols）:
        {
            "000001": {...},
            "000002": {...},
            ...
        }
        
        全部查询（不提供 symbols）:
        [
            {...},
            {...},
            ...
        ]
    """
    service = RealtimeQuotesService(db)
    
    if symbols:
        # 批量查询
        symbol_list = [s.strip() for s in symbols.split(',')]
        quotes = await service.get_quotes_batch(symbol_list)
        return ok(data=quotes)
    else:
        # 全部查询
        quotes = await service.get_all_quotes(limit=limit)
        return ok(data=quotes)


@router.get("/stats/count")
async def get_quotes_count(
    current_user: dict = Depends(get_current_user),
    db = Depends(get_database)
):
    """
    获取实时行情数量
    
    Returns:
        {
            "count": 5000
        }
    """
    service = RealtimeQuotesService(db)
    count = await service.get_quotes_count()
    
    return ok(data={"count": count})
