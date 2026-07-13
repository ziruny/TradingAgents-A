"""
股票日线行情数据API

功能:
- 查询日线行情数据
- 数据覆盖率统计
- 数据源统计
"""
from fastapi import APIRouter, Query, Depends, HTTPException, status
from typing import Optional, List
from datetime import datetime, timedelta
import logging

from app.core.database import get_mongo_db
from app.core.response import ok
from app.routers.core.auth import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/quotes", tags=["行情数据"])


@router.get("/daily/{symbol}")
async def get_daily_quotes(
    symbol: str,
    start_date: Optional[str] = Query(None, description="开始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="结束日期 (YYYY-MM-DD)"),
    limit: int = Query(100, ge=1, le=1000, description="返回记录数"),
    data_source: Optional[str] = Query(None, description="数据源过滤 (tushare/akshare)"),
    current_user: dict = Depends(get_current_user)
):
    """
    获取股票日线行情数据
    
    Args:
        symbol: 股票代码 (6位)
        start_date: 开始日期 (YYYY-MM-DD)
        end_date: 结束日期 (YYYY-MM-DD)
        limit: 返回记录数
        data_source: 数据源过滤
    
    Returns:
        {
            "success": true,
            "data": {
                "symbol": "000001",
                "quotes": [
                    {
                        "trade_date": "2024-01-15",
                        "open": 12.50,
                        "high": 12.80,
                        "low": 12.30,
                        "close": 12.65,
                        "volume": 125000000,
                        "amount": 1580000000,
                        "data_source": "tushare"
                    },
                    ...
                ],
                "total": 100
            }
        }
    """
    db = get_mongo_db()
    collection = db.stock_daily_quotes
    
    try:
        # 构建查询条件
        query = {
            'symbol': symbol.zfill(6),
            'period': 'daily'
        }
        
        # 日期范围过滤
        if start_date or end_date:
            query['trade_date'] = {}
            if start_date:
                query['trade_date']['$gte'] = start_date
            if end_date:
                query['trade_date']['$lte'] = end_date
        
        # 数据源过滤
        if data_source:
            query['data_source'] = data_source
        
        # 查询数据
        cursor = collection.find(
            query,
            {
                '_id': 0,
                'trade_date': 1,
                'open': 1,
                'high': 1,
                'low': 1,
                'close': 1,
                'pre_close': 1,
                'change': 1,
                'pct_chg': 1,
                'volume': 1,
                'amount': 1,
                'turnover_rate': 1,
                'data_source': 1
            }
        ).sort('trade_date', -1).limit(limit)
        
        quotes = await cursor.to_list(length=limit)
        
        return ok(data={
            "symbol": symbol,
            "quotes": quotes,
            "total": len(quotes)
        })
        
    except Exception as e:
        logger.error(f"❌ 查询日线行情失败: symbol={symbol}, error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"查询日线行情失败: {str(e)}"
        )


@router.get("/coverage/stats")
async def get_coverage_stats(
    trade_date: Optional[str] = Query(None, description="交易日期 (YYYY-MM-DD), 默认最近交易日"),
    current_user: dict = Depends(get_current_user)
):
    """
    获取数据覆盖率统计
    
    Args:
        trade_date: 交易日期 (YYYY-MM-DD), 默认最近交易日
    
    Returns:
        {
            "success": true,
            "data": {
                "trade_date": "2024-01-15",
                "total_stocks": 5449,
                "coverage": {
                    "tushare": 5449,
                    "akshare": 0
                },
                "coverage_rate": {
                    "tushare": 100.0,
                    "akshare": 0.0
                },
                "total_coverage": 5449,
                "total_coverage_rate": 100.0
            }
        }
    """
    db = get_mongo_db()
    
    try:
        # 如果没有指定日期,获取最近的交易日
        if not trade_date:
            latest_quote = await db.stock_daily_quotes.find_one(
                {'period': 'daily'},
                sort=[('trade_date', -1)]
            )
            if latest_quote:
                trade_date = latest_quote['trade_date']
            else:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="没有找到任何行情数据"
                )
        
        # 获取股票总数
        total_stocks = await db.stock_basic_info.count_documents({})
        
        # 统计各数据源的覆盖情况
        pipeline = [
            {
                '$match': {
                    'trade_date': trade_date,
                    'period': 'daily'
                }
            },
            {
                '$group': {
                    '_id': '$data_source',
                    'count': {'$sum': 1}
                }
            }
        ]
        
        cursor = db.stock_daily_quotes.aggregate(pipeline)
        source_stats = await cursor.to_list(length=None)
        
        # 构建统计结果
        coverage = {}
        coverage_rate = {}
        
        for stat in source_stats:
            source = stat['_id']
            count = stat['count']
            coverage[source] = count
            coverage_rate[source] = round(count / total_stocks * 100, 2) if total_stocks > 0 else 0.0
        
        # 计算总覆盖率(去重)
        total_coverage = await db.stock_daily_quotes.count_documents({
            'trade_date': trade_date,
            'period': 'daily'
        })
        
        total_coverage_rate = round(total_coverage / total_stocks * 100, 2) if total_stocks > 0 else 0.0
        
        return ok(data={
            "trade_date": trade_date,
            "total_stocks": total_stocks,
            "coverage": coverage,
            "coverage_rate": coverage_rate,
            "total_coverage": total_coverage,
            "total_coverage_rate": total_coverage_rate
        })
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"❌ 获取覆盖率统计失败: trade_date={trade_date}, error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取覆盖率统计失败: {str(e)}"
        )


@router.get("/coverage/history")
async def get_coverage_history(
    days: int = Query(7, ge=1, le=30, description="统计天数"),
    current_user: dict = Depends(get_current_user)
):
    """
    获取历史覆盖率统计
    
    Args:
        days: 统计天数 (1-30)
    
    Returns:
        {
            "success": true,
            "data": {
                "history": [
                    {
                        "trade_date": "2024-01-15",
                        "total_coverage": 5449,
                        "coverage_rate": 100.0,
                        "by_source": {
                            "tushare": 5449,
                            "akshare": 0
                        }
                    },
                    ...
                ]
            }
        }
    """
    db = get_mongo_db()
    
    try:
        # 获取最近N天的交易日
        end_date = datetime.now().strftime("%Y-%m-%d")
        start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        
        # 获取股票总数
        total_stocks = await db.stock_basic_info.count_documents({})
        
        # 聚合查询
        pipeline = [
            {
                '$match': {
                    'trade_date': {'$gte': start_date, '$lte': end_date},
                    'period': 'daily'
                }
            },
            {
                '$group': {
                    '_id': {
                        'trade_date': '$trade_date',
                        'data_source': '$data_source'
                    },
                    'count': {'$sum': 1}
                }
            },
            {
                '$sort': {'_id.trade_date': -1}
            }
        ]
        
        cursor = db.stock_daily_quotes.aggregate(pipeline)
        results = await cursor.to_list(length=None)
        
        # 按日期组织数据
        history_dict = {}
        for result in results:
            trade_date = result['_id']['trade_date']
            data_source = result['_id']['data_source']
            count = result['count']
            
            if trade_date not in history_dict:
                history_dict[trade_date] = {
                    'trade_date': trade_date,
                    'by_source': {},
                    'total_coverage': 0
                }
            
            history_dict[trade_date]['by_source'][data_source] = count
        
        # 计算每天的总覆盖率
        for trade_date, data in history_dict.items():
            total_coverage = await db.stock_daily_quotes.count_documents({
                'trade_date': trade_date,
                'period': 'daily'
            })
            data['total_coverage'] = total_coverage
            data['coverage_rate'] = round(total_coverage / total_stocks * 100, 2) if total_stocks > 0 else 0.0
        
        # 转换为列表并排序
        history = sorted(history_dict.values(), key=lambda x: x['trade_date'], reverse=True)
        
        return ok(data={
            "history": history
        })
        
    except Exception as e:
        logger.error(f"❌ 获取历史覆盖率失败: days={days}, error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取历史覆盖率失败: {str(e)}"
        )


@router.get("/data-source/stats")
async def get_data_source_stats(
    start_date: Optional[str] = Query(None, description="开始日期 (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="结束日期 (YYYY-MM-DD)"),
    current_user: dict = Depends(get_current_user)
):
    """
    获取数据源使用统计
    
    Args:
        start_date: 开始日期 (YYYY-MM-DD)
        end_date: 结束日期 (YYYY-MM-DD)
    
    Returns:
        {
            "success": true,
            "data": {
                "date_range": {
                    "start_date": "2024-01-01",
                    "end_date": "2024-01-15"
                },
                "stats": {
                    "tushare": {
                        "count": 81735,
                        "percentage": 100.0
                    },
                    "akshare": {
                        "count": 0,
                        "percentage": 0.0
                    }
                },
                "total": 81735
            }
        }
    """
    db = get_mongo_db()
    
    try:
        # 构建查询条件
        query = {'period': 'daily'}
        
        if start_date or end_date:
            query['trade_date'] = {}
            if start_date:
                query['trade_date']['$gte'] = start_date
            if end_date:
                query['trade_date']['$lte'] = end_date
        
        # 聚合查询
        pipeline = [
            {'$match': query},
            {
                '$group': {
                    '_id': '$data_source',
                    'count': {'$sum': 1}
                }
            }
        ]
        
        cursor = db.stock_daily_quotes.aggregate(pipeline)
        results = await cursor.to_list(length=None)
        
        # 计算总数
        total = sum(r['count'] for r in results)
        
        # 构建统计结果
        stats = {}
        for result in results:
            source = result['_id']
            count = result['count']
            percentage = round(count / total * 100, 2) if total > 0 else 0.0
            
            stats[source] = {
                'count': count,
                'percentage': percentage
            }
        
        return ok(data={
            "date_range": {
                "start_date": start_date,
                "end_date": end_date
            },
            "stats": stats,
            "total": total
        })
        
    except Exception as e:
        logger.error(f"❌ 获取数据源统计失败: error={e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取数据源统计失败: {str(e)}"
        )
