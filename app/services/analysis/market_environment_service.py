#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
市场环境服务

用于获取市场环境数据，计算 Alpha（超额收益）
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_mongo_db

logger = logging.getLogger(__name__)


class MarketEnvironmentService:
    """市场环境服务"""
    
    def __init__(self):
        """初始化服务"""
        self.db: Optional[AsyncIOMotorDatabase] = None
    
    async def get_market_index_data(
        self,
        start_date: str,
        end_date: str,
        market_type: str = "a_shares"
    ) -> Optional[Dict[str, Any]]:
        """获取大盘指数数据
        
        Args:
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            market_type: 市场类型 (a_shares/hk_stocks/us_stocks)
        
        Returns:
            {
                "start_price": 3000.0,
                "end_price": 3050.0,
                "change_pct": 1.67
            }
        """
        try:
            # 根据市场类型选择指数代码
            index_symbol_map = {
                "a_shares": "000001",      # 上证指数（使用6位代码）
                "hk_stocks": "HSI",        # 恒生指数
                "us_stocks": "^GSPC"       # 标普500
            }
            
            index_symbol = index_symbol_map.get(market_type, "000001")
            
            # 获取数据库连接
            db = self.db if self.db is not None else await get_mongo_db()
            
            # 查询开始日期的收盘价
            start_doc = await db.stock_daily_quotes.find_one(
                {
                    "symbol": index_symbol,
                    "trade_date": start_date
                },
                {"close": 1}
            )
            
            # 查询结束日期的收盘价
            end_doc = await db.stock_daily_quotes.find_one(
                {
                    "symbol": index_symbol,
                    "trade_date": end_date
                },
                {"close": 1}
            )
            
            if not start_doc or not end_doc:
                logger.warning(f"⚠️ 未找到指数数据: {index_symbol} ({start_date} ~ {end_date})")
                return None
            
            start_price = start_doc.get("close")
            end_price = end_doc.get("close")
            
            if not start_price or not end_price:
                logger.warning(f"⚠️ 指数数据缺失收盘价: {index_symbol}")
                return None
            
            change_pct = ((end_price - start_price) / start_price) * 100
            
            logger.info(f"✅ 大盘指数数据: {index_symbol} {start_date}~{end_date} 涨跌: {change_pct:.2f}%")
            
            return {
                "start_price": float(start_price),
                "end_price": float(end_price),
                "change_pct": round(change_pct, 2)
            }
        
        except Exception as e:
            logger.error(f"❌ 获取大盘指数数据失败: {e}")
            return None
    
    async def get_industry_average_return(
        self,
        industry: str,
        start_date: str,
        end_date: str
    ) -> Optional[float]:
        """获取行业平均收益
        
        Args:
            industry: 行业名称
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
        
        Returns:
            行业平均收益百分比，如果无法计算则返回 None
        """
        try:
            # 获取数据库连接
            db = self.db if self.db is not None else await get_mongo_db()
            
            # 1. 从 stock_basic_info 获取该行业的所有股票
            cursor = db.stock_basic_info.find(
                {"industry": industry},
                {"code": 1}
            )
            stocks = await cursor.to_list(length=None)
            
            if not stocks:
                logger.warning(f"⚠️ 未找到行业股票: {industry}")
                return None
            
            stock_codes = [s["code"] for s in stocks]
            
            # 2. 查询这些股票的收益率
            returns = []
            
            for code in stock_codes:
                # 查询开始日期的收盘价
                start_doc = await db.stock_daily_quotes.find_one(
                    {
                        "symbol": code,
                        "trade_date": start_date
                    },
                    {"close": 1}
                )
                
                # 查询结束日期的收盘价
                end_doc = await db.stock_daily_quotes.find_one(
                    {
                        "symbol": code,
                        "trade_date": end_date
                    },
                    {"close": 1}
                )
                
                if start_doc and end_doc:
                    start_price = start_doc.get("close")
                    end_price = end_doc.get("close")
                    
                    if start_price and end_price and start_price > 0:
                        change_pct = ((end_price - start_price) / start_price) * 100
                        returns.append(change_pct)
            
            if not returns:
                logger.warning(f"⚠️ 无法计算行业平均收益: {industry} (无有效数据)")
                return None
            
            # 3. 计算平均收益
            avg_return = sum(returns) / len(returns)
            
            logger.info(f"✅ 行业平均收益: {industry} = {avg_return:.2f}% (样本数: {len(returns)}/{len(stock_codes)})")
            
            return round(avg_return, 2)
        
        except Exception as e:
            logger.error(f"❌ 计算行业平均收益失败: {industry} - {e}")
            return None
    
    def calculate_alpha(
        self,
        stock_return: float,
        industry_return: Optional[float] = None,
        market_return: Optional[float] = None
    ) -> float:
        """计算 Alpha（超额收益）
        
        Args:
            stock_return: 股票收益率 (%)
            industry_return: 行业平均收益率 (%)，优先使用
            market_return: 市场收益率 (%)，作为备选
        
        Returns:
            Alpha 值 (%)
        """
        # 优先使用行业收益作为基准
        if industry_return is not None:
            alpha = stock_return - industry_return
            logger.info(f"✅ Alpha (vs 行业): {alpha:.2f}% = {stock_return:.2f}% - {industry_return:.2f}%")
            return round(alpha, 2)
        
        # 如果没有行业数据，使用市场收益
        if market_return is not None:
            alpha = stock_return - market_return
            logger.info(f"✅ Alpha (vs 市场): {alpha:.2f}% = {stock_return:.2f}% - {market_return:.2f}%")
            return round(alpha, 2)
        
        # 如果都没有，返回股票收益本身
        logger.warning(f"⚠️ 无法计算 Alpha，返回股票收益: {stock_return:.2f}%")
        return round(stock_return, 2)
    
    # 🔥 同步方法（用于在线程池中调用）
    
    def get_market_index_data_sync(
        self,
        db,
        start_date: str,
        end_date: str,
        market_type: str = "a_shares"
    ) -> Optional[Dict[str, Any]]:
        """获取大盘指数数据（同步版本）
        
        Args:
            db: 同步的 MongoDB 数据库连接
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
            market_type: 市场类型 (a_shares/hk_stocks/us_stocks)
        
        Returns:
            {
                "start_price": 3000.0,
                "end_price": 3050.0,
                "change_pct": 1.67
            }
        """
        try:
            # 根据市场类型选择指数代码
            index_symbol_map = {
                "a_shares": "000001",      # 上证指数（使用6位代码）
                "hk_stocks": "HSI",        # 恒生指数
                "us_stocks": "^GSPC"       # 标普500
            }
            
            index_symbol = index_symbol_map.get(market_type, "000001")
            
            # 查询开始日期的收盘价
            start_doc = db.stock_daily_quotes.find_one(
                {
                    "symbol": index_symbol,
                    "trade_date": start_date
                },
                {"close": 1}
            )
            
            # 查询结束日期的收盘价
            end_doc = db.stock_daily_quotes.find_one(
                {
                    "symbol": index_symbol,
                    "trade_date": end_date
                },
                {"close": 1}
            )
            
            if not start_doc or not end_doc:
                logger.warning(f"⚠️ 未找到指数数据: {index_symbol} ({start_date} ~ {end_date})")
                return None
            
            start_price = start_doc.get("close")
            end_price = end_doc.get("close")
            
            if not start_price or not end_price:
                logger.warning(f"⚠️ 指数数据缺失收盘价: {index_symbol}")
                return None
            
            change_pct = ((end_price - start_price) / start_price) * 100
            
            logger.info(f"✅ 大盘指数数据: {index_symbol} {start_date}~{end_date} 涨跌: {change_pct:.2f}%")
            
            return {
                "start_price": float(start_price),
                "end_price": float(end_price),
                "change_pct": round(change_pct, 2)
            }
        
        except Exception as e:
            logger.error(f"❌ 获取大盘指数数据失败: {e}")
            return None
    
    def get_industry_average_return_sync(
        self,
        db,
        industry: str,
        start_date: str,
        end_date: str
    ) -> Optional[float]:
        """获取行业平均收益（同步版本）
        
        Args:
            db: 同步的 MongoDB 数据库连接
            industry: 行业名称
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)
        
        Returns:
            行业平均收益百分比，如果无法计算则返回 None
        """
        try:
            # 1. 从 stock_basic_info 获取该行业的所有股票
            stocks = list(db.stock_basic_info.find(
                {"industry": industry},
                {"code": 1}
            ))
            
            if not stocks:
                logger.warning(f"⚠️ 未找到行业股票: {industry}")
                return None
            
            stock_codes = [s["code"] for s in stocks]
            
            # 2. 查询这些股票的收益率
            returns = []
            
            for code in stock_codes:
                # 查询开始日期的收盘价
                start_doc = db.stock_daily_quotes.find_one(
                    {
                        "symbol": code,
                        "trade_date": start_date
                    },
                    {"close": 1}
                )
                
                # 查询结束日期的收盘价
                end_doc = db.stock_daily_quotes.find_one(
                    {
                        "symbol": code,
                        "trade_date": end_date
                    },
                    {"close": 1}
                )
                
                if start_doc and end_doc:
                    start_price = start_doc.get("close")
                    end_price = end_doc.get("close")
                    
                    if start_price and end_price and start_price > 0:
                        change_pct = ((end_price - start_price) / start_price) * 100
                        returns.append(change_pct)
            
            if not returns:
                logger.warning(f"⚠️ 无法计算行业平均收益: {industry} (无有效数据)")
                return None
            
            # 3. 计算平均收益
            avg_return = sum(returns) / len(returns)
            
            logger.info(f"✅ 行业平均收益: {industry} = {avg_return:.2f}% (样本数: {len(returns)}/{len(stock_codes)})")
            
            return round(avg_return, 2)
        
        except Exception as e:
            logger.error(f"❌ 计算行业平均收益失败: {industry} - {e}")
            return None


# 单例模式
_market_environment_service = None


def get_market_environment_service() -> MarketEnvironmentService:
    """获取市场环境服务实例（单例）"""
    global _market_environment_service
    if _market_environment_service is None:
        _market_environment_service = MarketEnvironmentService()
    return _market_environment_service
