"""
热点推送核心服务

提供热点推送功能的核心业务逻辑，包括：
- 获取舆情热点行业
- 获取行业推荐股票
- 获取综合推荐列表
- 数据获取和整合
"""

import asyncio
import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.hot_spot import HotSpotConfig
from .scoring_service import HotSpotScoringService

logger = logging.getLogger(__name__)


def _is_report_usable(report: Optional[Dict]) -> bool:
    """判断热点报告是否有可用内容。"""
    if not isinstance(report, dict) or not report:
        return False

    key_events = report.get("key_events") or []
    industry_impact = report.get("industry_impact") or []
    return bool(key_events or industry_impact)


class HotSpotService:
    """热点推送核心服务"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        """
        初始化服务
        
        Args:
            db: MongoDB数据库连接
        """
        self.db = db
        self.scoring_service = HotSpotScoringService()
    
    async def get_hot_industries(
        self,
        days: int = 7,
        min_news: int = 5
    ) -> List[Dict]:
        """
        获取舆情热点行业（从全局分析结果）
        
        ⚠️ 重要：将AI识别的概念性行业展开为标准行业
        - 从 hot_spot_sentiment 读取最新的全局分析报告（analysis_type="global"）
        - 提取 industry_impact 中的 related_standard_industries
        - 展开为标准行业列表，每个标准行业带上置信度和影响得分
        
        Args:
            days: 查询天数（暂时未使用，保留接口兼容性）
            min_news: 最小新闻数量（暂时未使用，保留接口兼容性）
            
        Returns:
            标准行业列表，每个行业包含：
            - industry: 标准行业名称（如"软件服务"）
            - impact_score: 影响得分（继承自AI行业）
            - confidence: 置信度（来自行业关联分析）
            - ai_industry: 来源的AI行业（如"人工智能"）
            - reasoning: 关联原因
            - event_count: 事件数量
            - sentiment: 情绪
        """
        try:
            # 🔥 从 hot_spot_sentiment 集合读取最新的全局分析报告
            cursor = self.db.hot_spot_sentiment.find(
                {
                    "analysis_type": "global",
                    "status": "completed"
                },
                sort=[("analyzed_at", -1)]
            ).limit(10)
            reports = await cursor.to_list(length=10)
            latest_report = next(
                (item for item in reports if _is_report_usable(item.get("report"))),
                None
            )

            if not latest_report:
                logger.warning("未找到全局舆情分析报告")
                return []
            
            # 提取行业影响数据
            industry_impact = latest_report["report"].get("industry_impact", [])
            
            if not industry_impact:
                logger.warning("全局舆情分析报告中没有行业影响数据")
                return []
            
            logger.info(f"获取到 {len(industry_impact)} 个AI识别的行业")
            
            # 🔥 展开为标准行业列表
            standard_industries = []
            seen_industries = set()  # 去重
            
            for ai_industry_item in industry_impact:
                ai_industry_name = ai_industry_item.get("industry", "")
                impact_score = ai_industry_item.get("impact_score", 0)
                event_count = ai_industry_item.get("event_count", 0)
                sentiment = ai_industry_item.get("sentiment", "neutral")
                
                # 获取关联的标准行业
                related_standards = ai_industry_item.get("related_standard_industries", [])
                
                if not related_standards:
                    logger.warning(f"AI行业 '{ai_industry_name}' 没有关联的标准行业，跳过")
                    continue
                
                # 展开每个标准行业
                for standard in related_standards:
                    standard_industry_name = standard.get("industry", "")
                    confidence = standard.get("confidence", 0)
                    reasoning = standard.get("reasoning", "")
                    
                    if not standard_industry_name:
                        continue
                    
                    # 去重：如果同一个标准行业被多个AI行业关联，保留置信度最高的
                    if standard_industry_name in seen_industries:
                        # 查找已存在的记录
                        existing = next((s for s in standard_industries if s["industry"] == standard_industry_name), None)
                        if existing and confidence > existing.get("confidence", 0):
                            # 更新为置信度更高的
                            existing.update({
                                "impact_score": impact_score,
                                "confidence": confidence,
                                "ai_industry": ai_industry_name,
                                "reasoning": reasoning,
                                "event_count": event_count,
                                "sentiment": sentiment
                            })
                        continue
                    
                    seen_industries.add(standard_industry_name)
                    
                    # 添加标准行业
                    standard_industries.append({
                        "industry": standard_industry_name,  # 标准行业名称
                        "impact_score": impact_score,  # 继承AI行业的影响得分
                        "confidence": confidence,  # 置信度
                        "ai_industry": ai_industry_name,  # 来源的AI行业
                        "reasoning": reasoning,  # 关联原因
                        "event_count": event_count,  # 事件数量
                        "sentiment": sentiment  # 情绪
                    })
            
            # 按影响得分降序排列
            standard_industries.sort(key=lambda x: x["impact_score"], reverse=True)
            
            logger.info(f"✅ 展开为 {len(standard_industries)} 个标准行业")
            
            return standard_industries
            
        except Exception as e:
            logger.error(f"获取热点行业失败: {e}", exc_info=True)
            return []
    
    async def get_industry_stocks(
        self,
        industry: str,
        config: HotSpotConfig,
        min_score: float = 60.0,
        limit: int = 20,
        market_cap_filter: Optional['MarketCapFilter'] = None
    ) -> Dict:
        """
        获取行业推荐股票
        
        Args:
            industry: 行业名称
            config: 热点推送配置
            min_score: 最小综合评分
            limit: 返回数量
            market_cap_filter: 市值筛选器（可选，实时筛选参数）
            
        Returns:
            {
                "industry": "软件服务",
                "total_stocks": 150,
                "filtered_stocks": 25,
                "stocks": [...]
            }
        """
        try:
            # 1. 获取行业股票列表
            stocks = await self._get_stocks_by_industry(industry)
            total_stocks = len(stocks)
            
            if total_stocks == 0:
                return {
                    "industry": industry,
                    "total_stocks": 0,
                    "filtered_stocks": 0,
                    "stocks": []
                }
            
            # 提取股票代码
            stock_codes = [stock['code'] for stock in stocks]
            
            # 2. 批量获取数据
            sentiment_data = await self._get_sentiment_data(stock_codes)
            technical_data = await self._get_technical_data(stock_codes)
            market_cap_data = await self._get_market_cap_data(stock_codes)
            
            # 3. 整合数据并计算综合评分
            stocks_with_score = []
            skipped_no_technical = 0
            skipped_no_market_cap = 0
            skipped_low_score = 0
            
            for stock in stocks:
                stock_code = stock['code']
                
                # 获取各维度数据
                sentiment = sentiment_data.get(stock_code)
                technical = technical_data.get(stock_code)
                market_cap = market_cap_data.get(stock_code)
                
                # 🔥 必须有市值数据才能显示（价格、市值等基础信息）
                if not market_cap:
                    skipped_no_market_cap += 1
                    continue
                
                # 🔥 技术分析数据是可选的，没有也可以显示
                if technical:
                    # 🔥 不在后端计算综合得分，只返回原始的理论评分
                    # 前端会根据用户配置的权重实时计算综合得分
                    theory_scores = technical.get('theory_scores', {})
                    technical_score = 0  # 后端不计算，前端计算
                    recommendation_level = "待计算"  # 前端计算后更新
                else:
                    # 没有技术分析数据
                    theory_scores = {}
                    technical_score = 0
                    recommendation_level = "暂无数据"
                    skipped_no_technical += 1
                
                # 组装结果
                stocks_with_score.append({
                    "stock_code": stock_code,
                    "stock_name": stock['name'],
                    "industry": industry,
                    "sentiment": sentiment,
                    "technical": {
                        "score": technical_score,  # 🔥 后端不计算，前端计算
                        "recommendation_level": recommendation_level,
                        "theory_scores": theory_scores,  # 🔥 返回原始理论评分
                        "data_date": technical.get('data_date') if technical else None,
                        "summary": technical.get('summary', '暂无技术分析') if technical else '暂无技术分析',
                        "indicators": technical.get('indicators', {}) if technical else {}
                    },
                    "market_cap": market_cap
                })
            
            logger.info(f"数据整合完成：跳过 {skipped_no_technical} 只（无技术分析），跳过 {skipped_no_market_cap} 只（无市值数据），保留 {len(stocks_with_score)} 只")
            
            # 4. 市值筛选（使用传入的参数，而不是配置中的）
            if market_cap_filter:
                stocks_with_score = self.scoring_service.filter_by_market_cap(
                    stocks=stocks_with_score,
                    min_market_cap=market_cap_filter.min,
                    max_market_cap=market_cap_filter.max
                )
            
            # 🔥 5. 不在后端进行技术得分筛选和排序
            # 前端会根据用户配置的权重计算综合得分，然后筛选和排序
            # 后端只返回原始数据，让前端灵活处理
            
            # 6. 限制返回数量（返回更多数据，让前端有足够的数据进行筛选）
            # 注意：这里不限制数量，返回所有符合市值条件的股票
            # 前端会根据计算后的得分进行筛选和分页
            
            logger.info(f"行业 '{industry}' 返回结果：{total_stocks} → {len(stocks_with_score)}")
            
            return {
                "industry": industry,
                "total_stocks": total_stocks,
                "filtered_stocks": len(stocks_with_score),
                "stocks": stocks_with_score
            }
            
        except Exception as e:
            logger.error(f"获取行业股票失败: {e}", exc_info=True)
            raise
    
    async def get_top_picks(
        self,
        limit: int = 20,
        config: Optional[HotSpotConfig] = None,
        min_score: float = 70.0,
        market_cap_filter: Optional['MarketCapFilter'] = None
    ) -> List[Dict]:
        """
        获取综合推荐列表（跨行业）
        
        Args:
            limit: 返回数量
            config: 热点推送配置（可选）
            min_score: 最小综合评分
            market_cap_filter: 市值筛选器（可选，实时筛选参数）
            
        Returns:
            推荐股票列表，按综合评分降序排列
        """
        try:
            # 如果没有提供配置，使用默认配置
            if not config:
                from .config_service import HotSpotConfigService
                config = HotSpotConfigService.get_default_config()
            
            # 1. 获取所有热点行业
            industries = await self.get_hot_industries(days=7, min_news=5)
            
            if not industries:
                logger.warning("没有热点行业")
                return []
            
            # 2. 对每个行业获取推荐股票
            all_stocks = []
            
            for industry_info in industries[:10]:  # 只取前10个热点行业
                industry = industry_info['industry']
                
                result = await self.get_industry_stocks(
                    industry=industry,
                    config=config,
                    min_score=0,  # 🔥 不在后端筛选，前端计算后筛选
                    limit=None,  # 🔥 不限制数量，返回所有数据
                    market_cap_filter=market_cap_filter
                )
                
                all_stocks.extend(result['stocks'])
            
            # 🔥 3. 不在后端排序和筛选
            # 前端会根据用户配置的权重计算综合得分，然后排序和筛选
            
            # 4. 去重（同一只股票可能出现在多个行业）
            seen_codes = set()
            unique_stocks = []
            
            for stock in all_stocks:
                stock_code = stock['stock_code']
                if stock_code not in seen_codes:
                    seen_codes.add(stock_code)
                    unique_stocks.append(stock)
            
            logger.info(f"获取到 {len(unique_stocks)} 只股票（去重后），前端将根据权重计算得分并筛选")
            
            return unique_stocks
            
        except Exception as e:
            logger.error(f"获取综合推荐失败: {e}", exc_info=True)
            return []
    
    async def _get_stocks_by_industry(self, industry: str) -> List[Dict]:
        """
        从 stock_basic_info 查询行业股票
        
        ⚠️ 重要：前端传入的是标准行业名称（如"新型电力"），直接用于查询 stock_basic_info
        
        Args:
            industry: 标准行业名称（如"新型电力"、"软件服务"）
            
        Returns:
            股票列表 [{"code": "000001", "name": "平安银行"}, ...]
        """
        try:
            # 🔥 直接使用标准行业名称查询股票
            # 前端传入的已经是标准行业名称，不需要再做映射
            cursor = self.db.stock_basic_info.find(
                {
                    "industry": industry,
                    "list_status": "L"
                },
                {"code": 1, "name": 1, "_id": 0}
            )
            
            stocks = await cursor.to_list(length=None)
            logger.info(f"标准行业 '{industry}' 共有 {len(stocks)} 只股票")
            return stocks
            
        except Exception as e:
            logger.error(f"查询行业股票失败: {e}", exc_info=True)
            return []
    
    async def _get_sentiment_data(self, stock_codes: List[str]) -> Dict[str, Dict]:
        """
        批量获取舆情数据（从 news_items 集合提取）
        
        ⚠️ 重要：
        - hot_spot_sentiment 存储的是分析报告（不是新闻！）
        - news_items 存储的是原始新闻数据
        - 需要从 news_items 中提取与股票相关的新闻，计算舆情得分
        
        Args:
            stock_codes: 股票代码列表
            
        Returns:
            {
                "000001": {
                    "score": 85.5,
                    "news_count": 15,
                    "keywords": ["业绩增长", "市场份额"],
                    "summary": "近期舆情积极..."
                },
                ...
            }
        """
        try:
            # 计算时间范围（最近7天）
            end_date = datetime.now()
            start_date = end_date - timedelta(days=7)
            
            # 🔥 从 news_items 集合查询新闻数据
            # 注意：news_items 的结构需要确认（可能有 related_stocks 或 stock_codes 字段）
            
            # 先检查 news_items 集合是否存在以及数据结构
            sample = await self.db.news_items.find_one({})
            
            if not sample:
                logger.warning("news_items 集合为空，无法获取舆情数据")
                return {}
            
            logger.debug(f"news_items 样本数据字段: {list(sample.keys())}")
            
            # 🔥 暂时返回空数据，等待确认 news_items 的数据结构
            # TODO: 根据实际的 news_items 结构实现舆情数据提取
            logger.warning("舆情数据提取功能待实现（需要确认 news_items 数据结构）")
            
            return {}
            
        except Exception as e:
            logger.error(f"获取舆情数据失败: {e}")
            return {}
    
    async def _get_technical_data(self, stock_codes: List[str]) -> Dict[str, Dict]:
        """
        批量获取技术分析数据（从 hot_spot_technical 集合读取）
        
        ⚠️ 重要：
        - 技术分析数据从 hot_spot_technical 集合读取
        - 该集合由定时任务填充（调用高级技术分析模块）
        - 如果没有数据，返回空字典（不实时计算）
        - 返回的数据包含 composite_score（技术综合得分）
        
        Args:
            stock_codes: 股票代码列表
            
        Returns:
            {
                "000001": {
                    "data_date": "2026-02-27",
                    "theory_scores": {"candlestick": 80, "volume_price": 75, ...},
                    "composite_score": 77.5,  # 技术综合得分（根据理论权重计算）
                    "indicators": {...},
                    "summary": "综合评分 77.5，量价分析表现最佳 (85.0分)"
                },
                ...
            }
        """
        try:
            # 🔥 批量查询 hot_spot_technical 集合
            cursor = self.db.hot_spot_technical.find(
                {"stock_code": {"$in": stock_codes}},
                {
                    "stock_code": 1,
                    "data_date": 1,
                    "theory_scores": 1,
                    "indicators": 1,
                    "summary": 1,
                    "_id": 0
                }
            )
            
            technical_data = {}
            async for doc in cursor:
                theory_scores = doc.get('theory_scores', {})
                
                # 🔥 计算技术综合得分（简单平均，用户查询时会根据配置的权重重新计算）
                if theory_scores:
                    composite_score = sum(theory_scores.values()) / len(theory_scores)
                else:
                    composite_score = 0
                
                technical_data[doc['stock_code']] = {
                    'data_date': doc.get('data_date'),
                    'theory_scores': theory_scores,
                    'composite_score': composite_score,
                    'indicators': doc.get('indicators', {}),
                    'summary': doc.get('summary', '')
                }
            
            logger.info(f"获取到 {len(technical_data)} 只股票的技术分析数据")
            return technical_data
            
        except Exception as e:
            logger.error(f"获取技术分析数据失败: {e}")
            return {}
    
    async def _get_market_cap_data(self, stock_codes: List[str]) -> Dict[str, Dict]:
        """
        批量获取市值数据（从 stock_daily_quotes 读取）
        
        ⚠️ 重要：如果最新交易日没有数据，自动回溯到前一个交易日（最多回溯3天）
        
        Args:
            stock_codes: 股票代码列表
            
        Returns:
            {
                "000001": {
                    "total_mv": 1000000000000,  # 元
                    "circ_mv": 800000000000,    # 元
                    "pe": 15.5,
                    "pb": 2.3,
                    "data_date": "2026-02-11"
                },
                ...
            }
        """
        try:
            from datetime import datetime, timedelta
            
            # 获取最新交易日期
            latest_result = await self.db.stock_daily_quotes.find_one(
                {},
                {"trade_date": 1},
                sort=[("trade_date", -1)]
            )
            
            if not latest_result or not latest_result.get('trade_date'):
                logger.warning("无法获取最新交易日期")
                return {}
            
            latest_trade_date = latest_result['trade_date']
            logger.info(f"数据库中最新交易日期: {latest_trade_date}")
            
            # 🔥 尝试多个交易日（最多回溯3天）
            result = {}
            max_attempts = 3
            
            for attempt in range(max_attempts):
                # 计算查询日期
                if attempt == 0:
                    query_date = latest_trade_date
                else:
                    # 回溯 attempt 天
                    date_obj = datetime.strptime(latest_trade_date, "%Y-%m-%d")
                    query_date = (date_obj - timedelta(days=attempt)).strftime("%Y-%m-%d")
                
                logger.info(f"尝试查询交易日期: {query_date} (第 {attempt + 1}/{max_attempts} 次)")
                
                # 批量查询市值数据
                cursor = self.db.stock_daily_quotes.find(
                    {
                        "symbol": {"$in": stock_codes},
                        "trade_date": query_date
                    },
                    {
                        "symbol": 1,
                        "total_mv": 1,
                        "circ_mv": 1,
                        "pe": 1,
                        "pb": 1,
                        "_id": 0
                    }
                )
                
                data = await cursor.to_list(length=None)
                
                if data:
                    logger.info(f"✅ 在 {query_date} 找到 {len(data)} 只股票的市值数据")
                    
                    # 格式化结果
                    import math
                    for item in data:
                        symbol = item.get('symbol')
                        total_mv = item.get('total_mv', 0)
                        circ_mv = item.get('circ_mv', 0)
                        
                        # 检查数据有效性
                        if not total_mv or math.isnan(total_mv) or total_mv <= 0:
                            continue
                        
                        # 只添加还没有数据的股票（优先使用最新日期的数据）
                        if symbol not in result:
                            # 单位转换：万元 → 元
                            result[symbol] = {
                                "total_mv": total_mv * 10000,
                                "circ_mv": circ_mv * 10000 if circ_mv and not math.isnan(circ_mv) else 0,
                                "pe": item.get('pe'),
                                "pb": item.get('pb'),
                                "data_date": query_date
                            }
                    
                    # 如果已经获取到足够的数据，提前退出
                    if len(result) >= len(stock_codes) * 0.8:  # 至少80%的股票有数据
                        logger.info(f"✅ 已获取到 {len(result)} 只股票的市值数据（占比 {len(result)/len(stock_codes)*100:.1f}%），提前退出")
                        break
                else:
                    logger.warning(f"⚠️ 在 {query_date} 没有找到市值数据")
            
            logger.info(f"最终获取到 {len(result)} 只股票的市值数据")
            
            return result
            
        except Exception as e:
            logger.error(f"获取市值数据失败: {e}")
            return {}
    
    def _get_recommendation_level(self, score: float) -> str:
        """
        根据评分获取推荐等级
        
        Args:
            score: 评分（0-100）
            
        Returns:
            推荐等级
        """
        if score >= 90:
            return "强烈推荐"
        elif score >= 80:
            return "推荐"
        elif score >= 70:
            return "关注"
        elif score >= 60:
            return "观望"
        else:
            return "不推荐"
