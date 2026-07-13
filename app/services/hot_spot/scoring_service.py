"""
热点推送评分服务

提供评分算法实现，包括：
- 市值筛选

注意：技术综合得分计算已移到前端
- 前端根据用户配置的技术理论权重实时计算
- 实现真正的个性化排序
"""

import logging
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class HotSpotScoringService:
    """热点推送评分服务"""
    
    @staticmethod
    def filter_by_market_cap(
        stocks: List[Dict],
        min_market_cap: Optional[float] = None,
        max_market_cap: Optional[float] = None
    ) -> List[Dict]:
        """
        按市值筛选股票
        
        Args:
            stocks: 股票列表
            min_market_cap: 最小市值（元）
            max_market_cap: 最大市值（元）
            
        Returns:
            筛选后的股票列表
        """
        try:
            filtered_stocks = []
            
            for stock in stocks:
                market_cap = stock.get('market_cap', {}).get('total_mv', 0)
                
                # 跳过市值为0的股票
                if market_cap <= 0:
                    continue
                
                # 最小市值筛选
                if min_market_cap is not None and market_cap < min_market_cap:
                    continue
                
                # 最大市值筛选
                if max_market_cap is not None and market_cap > max_market_cap:
                    continue
                
                filtered_stocks.append(stock)
            
            logger.info(f"市值筛选：{len(stocks)} → {len(filtered_stocks)}")
            
            return filtered_stocks
            
        except Exception as e:
            logger.error(f"市值筛选失败: {e}")
            return stocks

