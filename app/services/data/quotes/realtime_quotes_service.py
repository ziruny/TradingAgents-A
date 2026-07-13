"""
实时行情查询服务

提供实时行情的查询接口
"""
import logging
from typing import Dict, List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger(__name__)


class RealtimeQuotesService:
    """实时行情查询服务"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        """
        初始化服务
        
        Args:
            db: MongoDB数据库连接
        """
        self.db = db

    async def _get_latest_trade_date(self) -> Optional[str]:
        latest = await self.db.stock_daily_quotes.find_one(
            {"period": "daily"},
            {"trade_date": 1, "_id": 0},
            sort=[("trade_date", -1)]
        )
        return latest.get("trade_date") if latest else None
    
    async def get_quote(self, symbol: str) -> Optional[Dict]:
        """
        获取单只股票的实时行情
        
        Args:
            symbol: 6位股票代码
            
        Returns:
            实时行情数据，如果不存在返回 None
        """
        try:
            quote = await self.db.stock_daily_quotes.find_one(
                {"symbol": symbol, "period": "daily"},
                sort=[("trade_date", -1)]
            )
            
            if quote:
                quote.pop('_id', None)
            
            return quote
            
        except Exception as e:
            logger.error(f"获取实时行情失败 {symbol}: {e}")
            return None
    
    async def get_quotes_batch(self, symbols: List[str]) -> Dict[str, Dict]:
        """
        批量获取实时行情
        
        Args:
            symbols: 股票代码列表
            
        Returns:
            {symbol: quote_data}
        """
        try:
            latest_trade_date = await self._get_latest_trade_date()
            if latest_trade_date is None:
                return {}

            cursor = self.db.stock_daily_quotes.find({
                'symbol': {'$in': symbols},
                'period': 'daily',
                'trade_date': latest_trade_date,
            })
            
            quotes = {}
            async for doc in cursor:
                symbol = doc.pop('symbol')
                doc.pop('_id', None)
                quotes[symbol] = doc
            
            return quotes
            
        except Exception as e:
            logger.error(f"批量获取实时行情失败: {e}")
            return {}
    
    async def get_all_quotes(self, limit: Optional[int] = None) -> List[Dict]:
        """
        获取所有实时行情
        
        Args:
            limit: 限制返回数量（可选）
            
        Returns:
            实时行情列表
        """
        try:
            latest_trade_date = await self._get_latest_trade_date()
            if latest_trade_date is None:
                return []

            cursor = self.db.stock_daily_quotes.find({
                'period': 'daily',
                'trade_date': latest_trade_date,
            }).sort('symbol', 1)
            
            if limit:
                cursor = cursor.limit(limit)
            
            quotes = []
            async for doc in cursor:
                doc.pop('_id', None)
                quotes.append(doc)
            
            return quotes
            
        except Exception as e:
            logger.error(f"获取所有实时行情失败: {e}")
            return []
    
    async def get_quotes_count(self) -> int:
        """
        获取实时行情数量
        
        Returns:
            行情数量
        """
        try:
            latest_trade_date = await self._get_latest_trade_date()
            if latest_trade_date is None:
                return 0

            count = await self.db.stock_daily_quotes.count_documents({
                'period': 'daily',
                'trade_date': latest_trade_date,
            })
            return count
        except Exception as e:
            logger.error(f"获取行情数量失败: {e}")
            return 0
