#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
统一股票数据服务（跨市场，支持多数据源）

功能：
1. 跨市场数据访问（A股/港股/美股）
2. 多数据源优先级查询
3. 统一的查询接口

设计说明：
- 参考A股多数据源设计
- 同一股票可有多个数据源记录
- 通过 (code, source) 联合查询
- 数据源优先级从数据库配置读取
"""

import logging
from typing import Dict, List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase

logger = logging.getLogger("webapi")


class UnifiedStockService:
    """统一股票数据服务（跨市场，支持多数据源）"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        
        # 集合映射
        self.collection_map = {
            "CN": {
                "basic_info": "stock_basic_info",
                "quotes": "stock_daily_quotes",
                "daily": "stock_daily_quotes",
                "financial": "stock_financial_data",
                "news": "stock_news"
            },
            "HK": {
                "basic_info": "stock_basic_info_hk",
                "quotes": "stock_daily_quotes_hk",
                "daily": "stock_daily_quotes_hk",
                "financial": "stock_financial_data_hk",
                "news": "stock_news_hk"
            },
            "US": {
                "basic_info": "stock_basic_info_us",
                "quotes": "stock_daily_quotes_us",
                "daily": "stock_daily_quotes_us",
                "financial": "stock_financial_data_us",
                "news": "stock_news_us"
            }
        }

    async def get_stock_info(
        self, 
        market: str, 
        code: str, 
        source: Optional[str] = None
    ) -> Optional[Dict]:
        """
        获取股票基础信息（支持多数据源）
        
        Args:
            market: 市场类型 (CN/HK/US)
            code: 股票代码
            source: 指定数据源（可选）
        
        Returns:
            股票基础信息字典
        """
        collection_name = self.collection_map[market]["basic_info"]
        collection = self.db[collection_name]
        
        query = {"code": code}
        if source:
            query["source"] = source
        doc = await collection.find_one(
            query,
            {"_id": 0},
            sort=[("updated_at", -1)],
        )
        
        return doc

    async def _get_source_priority(self, market: str) -> List[str]:
        """
        从数据库获取数据源优先级
        
        Args:
            market: 市场类型 (CN/HK/US)
        
        Returns:
            数据源优先级列表
        """
        market_category_map = {
            "CN": "a_shares",
            "HK": "hk_stocks",
            "US": "us_stocks"
        }
        
        market_category_id = market_category_map.get(market)
        
        try:
            # 从 datasource_groupings 集合查询
            groupings = await self.db.datasource_groupings.find({
                "market_category_id": market_category_id,
                "enabled": True
            }).sort("priority", -1).to_list(length=None)
            
            if groupings:
                # 🔥 使用正确的字段名：data_source_type（不是 data_source_name）
                priority_list = [g["data_source_type"] for g in groupings if g.get("data_source_type")]
                logger.debug(f"📊 {market} 数据源优先级（从数据库）: {priority_list}")
                return priority_list
        except Exception as e:
            logger.warning(f"⚠️ 从数据库读取数据源优先级失败: {e}")
        
        # 默认优先级
        default_priority = {
            "CN": ["tushare", "akshare", "baostock"],
            "HK": ["yfinance_hk", "akshare_hk"],
            "US": ["yfinance_us"]
        }
        priority_list = default_priority.get(market, [])
        logger.debug(f"📊 {market} 数据源优先级（默认）: {priority_list}")
        return priority_list

    async def get_stock_quote(self, market: str, code: str) -> Optional[Dict]:
        """
        获取实时行情
        
        Args:
            market: 市场类型 (CN/HK/US)
            code: 股票代码
        
        Returns:
            实时行情字典
        """
        collection_name = self.collection_map[market]["quotes"]
        collection = self.db[collection_name]
        return await collection.find_one(
            {"$or": [{"symbol": code}, {"code": code}]},
            {"_id": 0},
            sort=[("trade_date", -1)],
        )

    async def search_stocks(
        self, 
        market: str, 
        query: str, 
        limit: int = 20
    ) -> List[Dict]:
        """
        搜索股票（去重，只返回每个股票的最优数据源）
        
        Args:
            market: 市场类型 (CN/HK/US)
            query: 搜索关键词
            limit: 返回数量限制
        
        Returns:
            股票列表
        """
        collection_name = self.collection_map[market]["basic_info"]
        collection = self.db[collection_name]

        # 支持代码和名称搜索
        filter_query = {
            "$or": [
                {"code": {"$regex": query, "$options": "i"}},
                {"name": {"$regex": query, "$options": "i"}},
                {"name_en": {"$regex": query, "$options": "i"}}
            ]
        }

        pipeline = [
            {"$match": filter_query},
            {"$sort": {"updated_at": -1, "code": 1}},
            {
                "$group": {
                    "_id": "$code",
                    "doc": {"$first": "$$ROOT"}
                }
            },
            {"$replaceRoot": {"newRoot": "$doc"}},
            {"$limit": limit},
            {"$project": {"_id": 0}},
        ]
        result_list = await collection.aggregate(pipeline).to_list(length=limit)
        logger.info(f"🔍 搜索 {market} 市场: '{query}' -> {len(result_list)} 条结果（已去重）")
        return result_list

    async def get_daily_quotes(
        self,
        market: str,
        code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict]:
        """
        获取历史K线数据
        
        Args:
            market: 市场类型 (CN/HK/US)
            code: 股票代码
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            limit: 返回数量限制
        
        Returns:
            K线数据列表
        """
        collection_name = self.collection_map[market]["daily"]
        collection = self.db[collection_name]

        # stock_daily_quotes 使用 symbol 字段，兼容旧集合的 code 字段
        query: dict = {"$or": [{"symbol": code}, {"code": code}]}
        if start_date or end_date:
            date_filter = {}
            if start_date:
                date_filter["$gte"] = start_date
            if end_date:
                date_filter["$lte"] = end_date
            query = {
                "$and": [
                    {"$or": [{"symbol": code}, {"code": code}]},
                    {"trade_date": date_filter}
                ]
            }

        cursor = collection.find(query, {"_id": 0}).sort("trade_date", -1).limit(limit)
        return await cursor.to_list(length=limit)

    async def get_supported_markets(self) -> List[Dict]:
        """
        获取支持的市场列表
        
        Returns:
            市场列表
        """
        return [
            {
                "code": "CN",
                "name": "A股",
                "name_en": "China A-Share",
                "currency": "CNY",
                "timezone": "Asia/Shanghai"
            },
            {
                "code": "HK",
                "name": "港股",
                "name_en": "Hong Kong Stock",
                "currency": "HKD",
                "timezone": "Asia/Hong_Kong"
            },
            {
                "code": "US",
                "name": "美股",
                "name_en": "US Stock",
                "currency": "USD",
                "timezone": "America/New_York"
            }
        ]
