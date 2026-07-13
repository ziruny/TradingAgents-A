"""
热点推送技术分析服务

负责对热点行业的股票执行技术分析，并将结果存储到 hot_spot_technical 集合。
"""

import asyncio
import logging
from datetime import datetime
from app.utils.timezone import now_utc_naive
from typing import Dict, List, Optional, Tuple
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_mongo_db
from tradingagents.utils.market_cap_utils import build_daily_price_filter

logger = logging.getLogger("webapi")


class HotSpotTechnicalAnalysisService:
    """热点推送技术分析服务"""
    
    def __init__(self, db: Optional[AsyncIOMotorDatabase] = None):
        """
        初始化服务
        
        Args:
            db: 数据库连接（可选，默认使用全局连接）
        """
        if db is None:
            try:
                self.db = get_mongo_db()
            except RuntimeError:
                # 如果数据库未初始化，设置为 None（用于测试）
                self.db = None
        else:
            self.db = db
    
    async def should_reanalyze(self, stock_code: str) -> Tuple[bool, Optional[str]]:
        """
        判断是否需要重新分析
        
        通过比较 stock_daily_quotes 的最新 trade_date 和 hot_spot_technical 的 data_date
        来判断股票数据是否更新，从而决定是否需要重新分析。
        
        ⚠️ 重要：如果当天的数据还没有，会使用前一个交易日的数据，避免技术分析得0分
        
        Args:
            stock_code: 股票代码
        
        Returns:
            (是否需要分析, 股票数据的最新日期)
        """
        try:
            # 1. 查询股票数据的最新日期
            latest_quote = await self.db.stock_daily_quotes.find_one(
                {"symbol": stock_code, **build_daily_price_filter()},
                sort=[("trade_date", -1)]
            )
            
            if not latest_quote:
                logger.warning(f"股票 {stock_code} 没有行情数据")
                return False, None
            
            stock_data_date = latest_quote['trade_date']
            
            logger.debug(f"股票 {stock_code} 最新数据日期: {stock_data_date}")
            
            # 2. 查询 hot_spot_technical 集合中的记录
            existing_analysis = await self.db.hot_spot_technical.find_one({
                "stock_code": stock_code
            })
            
            if not existing_analysis:
                # 没有分析记录，需要分析
                logger.info(f"股票 {stock_code} 没有技术分析记录，需要分析（数据日期: {stock_data_date}）")
                return True, stock_data_date
            
            analysis_data_date = existing_analysis.get("data_date")
            
            # 3. 比较两个日期
            if stock_data_date > analysis_data_date:
                # 股票数据更新了，需要重新分析
                logger.info(f"股票 {stock_code} 数据已更新: {analysis_data_date} -> {stock_data_date}，需要重新分析")
                return True, stock_data_date
            
            # 4. 数据日期一致或更旧，使用集合中的数据
            logger.debug(f"股票 {stock_code} 数据未更新 ({stock_data_date})，使用集合数据")
            return False, stock_data_date
            
        except Exception as e:
            logger.error(f"判断股票 {stock_code} 是否需要重新分析失败: {e}", exc_info=True)
            return False, None
    
    async def analyze_stock(self, stock_code: str, stock_name: str, data_date: str) -> Optional[Dict]:
        """
        对单只股票执行技术分析
        
        调用高级技术分析模块，提取各理论评分，保存到 hot_spot_technical 集合。
        
        Args:
            stock_code: 股票代码
            stock_name: 股票名称
            data_date: 数据日期（来自 stock_daily_quotes）
        
        Returns:
            分析结果字典，失败返回 None
        """
        try:
            logger.info(f"开始分析股票 {stock_code} ({stock_name})，数据日期: {data_date}")
            
            # 调用高级技术分析服务
            from app.services.analysis.technical_analysis_service import TechnicalAnalysisService
            
            # 创建技术分析服务实例
            tech_service = TechnicalAnalysisService(
                db=self.db,
                config={
                    'technical_analysis': {
                        'enabled_analyzers': [
                            'candlestick',
                            'pattern',
                            'volume_price',
                            'market_structure',
                            'fibonacci',
                            'harmonic'
                        ]
                    },
                    'ai': {'enabled': False}  # 热点推送不需要 AI 解读
                }
            )
            
            # 执行技术分析
            import asyncio
            try:
                result = await asyncio.wait_for(
                    tech_service.analyze_stock(
                        stock_code=stock_code,
                        start_date=None,  # 使用默认日期范围
                        end_date=None,
                        analyzers=None,  # 使用配置中的分析器
                        use_ai=False
                    ),
                    timeout=180  # 3分钟超时
                )
            except asyncio.TimeoutError:
                logger.error(f"股票 {stock_code} 技术分析超时（3分钟）")
                return None
            
            # 提取理论评分
            theory_scores = self._extract_theory_scores(result)
            
            # 提取技术指标
            indicators = result.get('indicators', {})
            
            # 生成摘要
            summary = self._generate_summary(theory_scores)
            
            # 构建保存数据
            analysis_data = {
                "stock_code": stock_code,
                "stock_name": stock_name,
                "data_date": data_date,
                "analysis_date": now_utc_naive(),
                "theory_scores": theory_scores,
                "indicators": indicators,
                "summary": summary,
                "updated_at": now_utc_naive()
            }
            
            # 保存到 hot_spot_technical 集合
            await self.db.hot_spot_technical.update_one(
                {"stock_code": stock_code},
                {"$set": analysis_data},
                upsert=True
            )
            
            logger.info(f"✅ 股票 {stock_code} 技术分析完成，评分: {theory_scores}")
            return analysis_data
            
        except Exception as e:
            logger.error(f"❌ 股票 {stock_code} 技术分析失败: {e}", exc_info=True)
            return None
    
    def _extract_theory_scores(self, result: Dict) -> Dict[str, float]:
        """
        从技术分析结果中提取各理论评分
        
        高级技术分析模块返回的数据结构：
        {
            'technical_results': {
                'candlestick': {
                    'signals': [
                        {'type': 'buy', 'strength': 80.0, 'description': '...'},
                        ...
                    ],
                    'confidence': 0.16,
                    'summary': '...'
                },
                ...
            }
        }
        
        评分计算逻辑：
        1. 如果有信号，根据信号强度（0-100）和置信度计算评分
        2. ⚠️ 如果没有信号，不返回该理论的评分（避免拉低综合得分）
        
        ⚠️ 重要：信号的 strength 字段是 0-100 的数值，不是字符串！
        
        Args:
            result: 技术分析结果
        
        Returns:
            理论评分字典 {"candlestick": 80, "volume_price": 75, ...}
            只包含有效识别的理论（有信号的理论）
        """
        theory_scores = {}
        
        technical_results = result.get('technical_results', {})
        
        for theory_id, theory_result in technical_results.items():
            # 获取信号列表和置信度
            signals = theory_result.get('signals', [])
            confidence = theory_result.get('confidence', 0.5)
            
            # 🔥 只处理有信号的理论
            if not signals:
                # 没有信号，跳过该理论（不参与加权计算）
                logger.debug(f"理论 {theory_id} 未识别出形态，跳过评分")
                continue
            
            # 🔥 有信号，根据信号强度（0-100）计算评分
            # 注意：strength 是数值（如 80.0），不是字符串（如 'strong'）
            
            # 计算平均信号强度
            total_strength = 0
            for signal in signals:
                # 🔥 直接使用 strength 数值（0-100）
                strength_value = signal.get('strength', 50.0)
                total_strength += strength_value
            
            avg_strength = total_strength / len(signals) if signals else 50.0
            
            # 🔥 评分 = 平均强度（0-100）* 置信度（0-1）
            # 例如：平均强度 80，置信度 0.8 → 评分 64
            score = avg_strength * confidence
            
            theory_scores[theory_id] = round(score, 1)
        
        logger.info(f"提取到 {len(theory_scores)} 个有效理论评分: {list(theory_scores.keys())}")
        
        return theory_scores
    
    def _generate_summary(self, theory_scores: Dict[str, float]) -> str:
        """
        根据理论评分生成详细摘要
        
        Args:
            theory_scores: 理论评分字典（只包含有效识别的理论）
        
        Returns:
            摘要文本
        """
        if not theory_scores:
            return "暂无有效的技术分析信号"
        
        # 理论名称映射
        theory_names = {
            'candlestick': '蜡烛图形态',
            'pattern': '经典形态',
            'volume_price': '量价分析',
            'market_structure': '市场结构',
            'fibonacci': '斐波那契',
            'harmonic': '和谐形态'
        }
        
        # 计算平均分
        avg_score = sum(theory_scores.values()) / len(theory_scores)
        
        # 按得分排序
        sorted_theories = sorted(theory_scores.items(), key=lambda x: x[1], reverse=True)
        
        # 构建详细摘要
        summary_parts = [f"综合评分 {avg_score:.1f}分（基于{len(theory_scores)}个理论）"]
        
        # 添加各理论得分（只显示前3个）
        theory_details = []
        for theory_id, score in sorted_theories[:3]:
            theory_name = theory_names.get(theory_id, theory_id)
            
            # 根据得分添加评价
            if score >= 80:
                evaluation = "表现优异"
            elif score >= 70:
                evaluation = "表现良好"
            elif score >= 60:
                evaluation = "表现一般"
            else:
                evaluation = "表现较弱"
            
            theory_details.append(f"{theory_name}{evaluation}({score:.1f}分)")
        
        if theory_details:
            summary_parts.append("，".join(theory_details))
        
        return "，".join(summary_parts)
    
    async def analyze_hot_spot_stocks(self, industry: Optional[str] = None, limit: int = 100) -> Dict:
        """
        批量分析热点股票
        
        Args:
            industry: 行业名称（可选，不指定则分析所有热点行业）
            limit: 每个行业最多分析的股票数量
        
        Returns:
            分析统计结果
        """
        try:
            logger.info(f"开始批量分析热点股票，行业: {industry or '全部'}")
            
            # 获取热点行业
            if industry:
                industries = [industry]
            else:
                # 从 hot_spot_sentiment 获取热点行业
                industries = await self._get_hot_industries()
            
            total_analyzed = 0
            total_skipped = 0
            total_failed = 0
            
            for ind in industries:
                logger.info(f"分析行业: {ind}")
                
                # 获取行业股票
                stocks = await self._get_industry_stocks(ind, limit)
                
                for stock in stocks:
                    stock_code = stock['code']
                    stock_name = stock['name']
                    
                    # 判断是否需要重新分析
                    need_analyze, data_date = await self.should_reanalyze(stock_code)
                    
                    if not need_analyze:
                        total_skipped += 1
                        continue
                    
                    # 执行分析
                    try:
                        result = await asyncio.wait_for(
                            self.analyze_stock(stock_code, stock_name, data_date),
                            timeout=180  # 3分钟超时
                        )
                    except asyncio.TimeoutError:
                        logger.error(f"股票 {stock_code} 技术分析超时（3分钟）")
                        total_failed += 1
                        continue
                    
                    if result:
                        total_analyzed += 1
                    else:
                        total_failed += 1
            
            logger.info(f"✅ 批量分析完成: 分析 {total_analyzed} 只，跳过 {total_skipped} 只，失败 {total_failed} 只")
            
            return {
                'success': True,
                'analyzed': total_analyzed,
                'skipped': total_skipped,
                'failed': total_failed,
                'total': total_analyzed + total_skipped + total_failed
            }
            
        except Exception as e:
            logger.error(f"批量分析失败: {e}", exc_info=True)
            return {
                'success': False,
                'error': str(e)
            }
    
    async def _get_hot_industries(self) -> List[str]:
        """
        从 hot_spot_sentiment 获取热点行业列表（标准行业）
        
        ⚠️ 重要：使用 HotSpotService.get_hot_industries() 获取标准行业列表
        - 它会自动将概念性行业展开为标准行业
        - 返回的是可以直接用于查询 stock_basic_info 的标准行业名称
        
        Returns:
            标准行业名称列表（如["软件服务", "互联网", "电子元件"]）
        """
        try:
            # 🔥 使用 HotSpotService 的方法，获取标准行业列表
            from app.services.hot_spot.service import HotSpotService
            hot_spot_service = HotSpotService(self.db)
            
            # 获取热点行业（已展开为标准行业）
            industries_data = await hot_spot_service.get_hot_industries(days=7, min_news=5)
            
            # 提取标准行业名称
            industries = [item['industry'] for item in industries_data]
            
            logger.info(f"获取到 {len(industries)} 个标准行业")
            
            return industries
            
        except Exception as e:
            logger.error(f"获取热点行业失败: {e}", exc_info=True)
            return []
    
    async def _get_industry_stocks(self, industry: str, limit: int = 100) -> List[Dict]:
        """
        获取行业股票列表
        
        ⚠️ 重要：使用 HotSpotService 的方法，通过 related_standard_industries 映射查询
        
        Args:
            industry: 行业名称（概念性行业，如"人工智能"）
            limit: 最多返回数量
        
        Returns:
            股票列表 [{"code": "000001", "name": "平安银行"}, ...]
        """
        try:
            # 🔥 使用 HotSpotService 的方法，它会处理行业映射
            from app.services.hot_spot.service import HotSpotService
            hot_spot_service = HotSpotService(self.db)
            
            stocks = await hot_spot_service._get_stocks_by_industry(industry)
            
            # 限制返回数量（如果limit为None，返回所有股票）
            if limit is None:
                return stocks if stocks else []
            else:
                return stocks[:limit] if stocks else []
            
        except Exception as e:
            logger.error(f"获取行业 {industry} 股票失败: {e}", exc_info=True)
            return []
