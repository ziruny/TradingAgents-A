#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多 Agent 辩论分析器

协调市场挖掘分析师和情绪分析师进行多轮对话分析。

架构说明：
1. 新闻爬取：从各大平台爬取热点新闻
2. 市场影响挖掘：MarketRelevanceAgent 评估新闻对股票市场的潜在影响（0-100分）
3. 筛选高分新闻：保留影响得分 ≥ 70 的新闻
4. 多轮对话分析：
   - 第1轮：市场分析师识别事件 → 情绪分析师评估情绪
   - 第2轮：市场分析师调整 → 情绪分析师调整
5. 生成综合报告：整合分析结果，生成关键事件、行业影响、市场情绪等
"""

import asyncio
from datetime import datetime
from typing import Dict, List, Optional
from langchain_openai import ChatOpenAI

from .market_analyst import MarketAnalyst
from .sentiment_analyst import SentimentAnalyst
from tradingagents.utils.logging_init import get_logger

logger = get_logger(__name__)


class MultiAgentAnalyzer:
    """
    多 Agent 辩论分析器
    
    协调市场分析师和情绪分析师进行多轮对话分析。
    
    工作流程：
    1. 接收已经过市场影响挖掘的新闻数据
    2. 第1轮：市场分析师识别事件 → 情绪分析师评估情绪
    3. 第2轮：市场分析师调整 → 情绪分析师调整
    4. 生成综合报告
    """
    
    def __init__(self):
        """初始化分析器"""
        self.market_analyst = MarketAnalyst()
        self.sentiment_analyst = SentimentAnalyst()
        from .industry_mapper import IndustryMapperAgent
        self.industry_mapper = IndustryMapperAgent()
    
    async def analyze(
        self,
        news_data: List[Dict],
        llm: ChatOpenAI,
        keywords: Optional[List[str]] = None,  # 已废弃，保留参数以兼容旧代码
        progress_callback: Optional[callable] = None,
        config: Optional[Dict] = None
    ) -> Dict:
        """
        执行多轮 Agent 对话分析
        
        Args:
            news_data: 新闻数据列表（已经过市场影响挖掘）
            llm: LangChain LLM 实例
            keywords: 关键词列表（已废弃，保留参数以兼容旧代码）
            progress_callback: 进度回调函数（可选）
            config: 配置字典（可选）
            
        Returns:
            分析结果字典，包含对话历史和最终报告
        """
        try:
            logger.info("开始多轮对话分析（已跳过新闻筛选）")
            # 添加整体超时保护（10分钟）
            import asyncio
            return await asyncio.wait_for(
                self._analyze_batch(news_data, llm, keywords, progress_callback),
                timeout=600
            )
            
        except asyncio.TimeoutError:
            logger.error("多 Agent 辩论分析超时（10分钟）")
            return {
                "success": False,
                "error": "分析超时（10分钟）",
                "conversation_history": [],
                "report": None
            }
        except Exception as e:
            logger.error(f"多 Agent 辩论分析失败: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "conversation_history": [],
                "report": None
            }
    
    async def _analyze_batch(
        self,
        news_data: List[Dict],
        llm: ChatOpenAI,
        keywords: Optional[List[str]] = None,
        progress_callback: Optional[callable] = None
    ) -> Dict:
        """
        批量分析流程（直接执行4轮对话）
        
        Args:
            news_data: 新闻数据列表（已经过市场影响挖掘）
            llm: LangChain LLM 实例
            keywords: 关键词列表（已废弃，保留以兼容）
            progress_callback: 进度回调函数
            
        Returns:
            分析结果字典
        """
        logger.info(f"开始批量分析，新闻数量: {len(news_data)}")
        start_time = datetime.now()
        
        # 初始化状态
        state = {
            "news_data": news_data,
            "keywords": keywords,
            "filtered_news": news_data,  # 直接使用传入的新闻（已过滤）
            "round": 1,
            "market_analysis_round1": None,
            "sentiment_analysis_round1": None,
            "market_analysis_round2": None,
            "sentiment_analysis_round2": None,
            "final_report": None,
            "conversation_history": [],
            "llm": llm,
            "progress_callback": progress_callback
        }
        
        # 手动执行2轮对话（优化token消耗）
        # 第1轮：市场分析师
        state = await self._market_analyst_round1(state)
        
        # 第2轮：情绪分析师
        state = await self._sentiment_analyst_round1(state)
        
        # 🔥 注释掉第3、4轮（降低token消耗）
        # 第3轮：市场分析师（调整）
        # state = await self._market_analyst_round2(state)
        
        # 第4轮：情绪分析师（调整）
        # state = await self._sentiment_analyst_round2(state)
        
        # 生成最终报告（使用第1轮分析结果）
        state = await self._generate_report(state)
        
        # 计算耗时
        duration = (datetime.now() - start_time).total_seconds()
        
        logger.info(f"批量分析完成，耗时: {duration:.2f} 秒")
        
        # 返回结果
        return {
            "success": True,
            "conversation_history": state["conversation_history"],
            "report": state["final_report"],
            "duration": duration,
            "analyzed_at": datetime.now().isoformat()
        }
    
    async def _market_analyst_round1(self, state: Dict) -> Dict:
        """市场分析师第1轮分析"""
        try:
            logger.info("执行节点: 市场分析师第1轮")
            
            # 使用传入的新闻（已过市场影响挖掘）
            news_to_analyze = state.get("filtered_news") or state["news_data"]
            
            # 执行分析
            result = await self.market_analyst.analyze(
                news_data=news_to_analyze,
                llm=state["llm"],
                keywords=state.get("keywords")
            )
            
            # 验证结果
            if not result or not result.get("events"):
                raise RuntimeError("市场分析师第1轮返回空结果")
            
            # 记录对话历史
            state["conversation_history"].append({
                "round": 1,
                "agent": "market_analyst",
                "role": "市场挖掘分析师",
                "message": f"我识别了 {len(result.get('events', []))} 个重要事件，涉及 {len(result.get('industries', []))} 个行业。",
                "timestamp": datetime.now().isoformat(),
                "analysis_data": result,
                "progress": 30,
                "step_name": "市场分析师第1轮",
                "step_description": f"识别了 {len(result.get('events', []))} 个重要事件"
            })
            
            # 调用进度回调
            if state.get("progress_callback"):
                await state["progress_callback"](state["conversation_history"])
            
            # 更新状态
            state["market_analysis_round1"] = result
            state["round"] = 1
            
            return state
            
        except Exception as e:
            logger.error(f"市场分析师第1轮失败: {e}", exc_info=True)
            raise RuntimeError(f"市场分析师第1轮失败: {str(e)}") from e
    
    async def _sentiment_analyst_round1(self, state: Dict) -> Dict:
        """情绪分析师第1轮分析"""
        try:
            logger.info("执行节点: 情绪分析师第1轮")
            
            # 使用传入的新闻（已过市场影响挖掘）
            news_to_analyze = state.get("filtered_news") or state["news_data"]
            
            # 执行分析
            result = await self.sentiment_analyst.analyze(
                news_data=news_to_analyze,
                market_analysis=state["market_analysis_round1"],
                llm=state["llm"]
            )
            
            # 验证结果
            if not result or not result.get("overall_sentiment"):
                raise RuntimeError("情绪分析师第1轮返回空结果")
            
            # 记录对话历史
            overall = result.get("overall_sentiment", {})
            sentiment_desc = f"{overall.get('sentiment', 'neutral')}（评分: {overall.get('score', 50)}）"
            
            state["conversation_history"].append({
                "round": 1,
                "agent": "sentiment_analyst",
                "role": "情绪分析师",
                "message": f"市场整体情绪为 {sentiment_desc}，风险等级: {result.get('risk_assessment', {}).get('risk_level', 'medium')}。",
                "timestamp": datetime.now().isoformat(),
                "analysis_data": result,
                "progress": 50,
                "step_name": "情绪分析师第1轮",
                "step_description": f"市场情绪: {sentiment_desc}"
            })
            
            # 调用进度回调
            if state.get("progress_callback"):
                await state["progress_callback"](state["conversation_history"])
            
            # 更新状态
            state["sentiment_analysis_round1"] = result
            
            return state
            
        except Exception as e:
            logger.error(f"情绪分析师第1轮失败: {e}", exc_info=True)
            raise RuntimeError(f"情绪分析师第1轮失败: {str(e)}") from e
    
    async def _market_analyst_round2(self, state: Dict) -> Dict:
        """市场分析师第2轮分析"""
        try:
            logger.info("执行节点: 市场分析师第2轮")
            
            # 执行分析
            result = await self.market_analyst.refine(
                news_data=state["news_data"],
                previous_analysis=state["market_analysis_round1"],
                sentiment_feedback=state["sentiment_analysis_round1"],
                llm=state["llm"]
            )
            
            # 验证结果
            if not result or not result.get("events"):
                raise RuntimeError("市场分析师第2轮返回空结果")
            
            # 记录对话历史
            state["conversation_history"].append({
                "round": 2,
                "agent": "market_analyst",
                "role": "市场挖掘分析师",
                "message": f"根据情绪分析调整后，最终识别 {len(result.get('events', []))} 个事件。",
                "timestamp": datetime.now().isoformat(),
                "analysis_data": result,
                "progress": 75,
                "step_name": "市场分析师第2轮",
                "step_description": f"调整后识别 {len(result.get('events', []))} 个事件"
            })
            
            # 调用进度回调
            if state.get("progress_callback"):
                await state["progress_callback"](state["conversation_history"])
            
            # 更新状态
            state["market_analysis_round2"] = result
            state["round"] = 2
            
            return state
            
        except Exception as e:
            logger.error(f"市场分析师第2轮失败: {e}", exc_info=True)
            raise RuntimeError(f"市场分析师第2轮失败: {str(e)}") from e
    
    async def _sentiment_analyst_round2(self, state: Dict) -> Dict:
        """情绪分析师第2轮分析"""
        try:
            logger.info("执行节点: 情绪分析师第2轮")
            
            # 执行分析
            result = await self.sentiment_analyst.refine(
                news_data=state["news_data"],
                previous_analysis=state["sentiment_analysis_round1"],
                market_refinement=state["market_analysis_round2"],
                llm=state["llm"]
            )
            
            # 验证结果
            if not result or not result.get("overall_sentiment"):
                raise RuntimeError("情绪分析师第2轮返回空结果")
            
            # 记录对话历史
            overall = result.get("overall_sentiment", {})
            sentiment_desc = f"{overall.get('sentiment', 'neutral')}（评分: {overall.get('score', 50)}）"
            
            state["conversation_history"].append({
                "round": 2,
                "agent": "sentiment_analyst",
                "role": "情绪分析师",
                "message": f"最终评估：市场情绪 {sentiment_desc}，趋势: {overall.get('trend', 'stable')}。",
                "timestamp": datetime.now().isoformat(),
                "analysis_data": result,
                "progress": 90,
                "step_name": "情绪分析师第2轮",
                "step_description": f"最终评估: {sentiment_desc}"
            })
            
            # 调用进度回调
            if state.get("progress_callback"):
                await state["progress_callback"](state["conversation_history"])
            
            # 更新状态
            state["sentiment_analysis_round2"] = result
            
            return state
            
        except Exception as e:
            logger.error(f"情绪分析师第2轮失败: {e}", exc_info=True)
            raise RuntimeError(f"情绪分析师第2轮失败: {str(e)}") from e
    
    async def _generate_report(self, state: Dict) -> Dict:
        """
        生成综合分析报告（内部方法）
        
        Args:
            state: 分析状态字典
            
        Returns:
            更新后的状态字典
        """
        try:
            logger.info("生成综合分析报告")
            
            # 🔥 使用第1轮分析结果（2轮对话优化）
            market_final = state["market_analysis_round1"]
            sentiment_final = state["sentiment_analysis_round1"]
            
            # 使用传入的新闻数据
            filtered_news = state.get("filtered_news") or state["news_data"]
            
            # 生成综合报告
            report = await self._create_report(
                news_data=state["news_data"],  # 原始新闻数据（用于统计总数）
                filtered_news=filtered_news,  # 筛选后的新闻数据（用于统计筛选后数量）
                market_analysis=market_final,
                sentiment_analysis=sentiment_final,
                llm=state["llm"]
            )
            
            # 更新状态
            state["final_report"] = report
            
            logger.info("分析报告生成完成")
            
            return state
            
        except Exception as e:
            logger.error(f"生成报告失败: {e}", exc_info=True)
            state["final_report"] = {"error": str(e)}
            return state
    
    async def _create_report(
        self,
        news_data: List[Dict],
        filtered_news: List[Dict],  # 🔥 新增：筛选后的新闻数据
        market_analysis: Dict,
        sentiment_analysis: Dict,
        llm: ChatOpenAI  # 🔥 添加 LLM 参数
    ) -> Dict:
        """
        生成综合分析报告
        
        Args:
            news_data: 原始新闻数据（用于统计总数）
            filtered_news: 筛选后的新闻数据（用于统计筛选后数量）
            market_analysis: 市场分析结果
            sentiment_analysis: 情绪分析结果
            llm: LangChain LLM 实例
            
        Returns:
            综合报告字典
        """
        # 提取关键事件
        events = market_analysis.get("events", [])
        key_events = []
        seen_titles = set()  # 🔥 用于去重
        
        # 🔥 创建新闻索引映射（编号 -> 新闻数据）
        # filtered_news 是筛选后的新闻列表，按频次排序后取前500条
        news_index_map = {}
        sorted_news = sorted(
            filtered_news,
            key=lambda x: (x.get("frequency", 1), x.get("last_seen", "")),
            reverse=True
        )
        for i, news in enumerate(sorted_news[:500], 1):
            news_index_map[i] = news
        
        for event in events:
            # 🔥 去重：跳过已经见过的标题
            title = event["title"]
            if title in seen_titles:
                logger.debug(f"跳过重复事件: {title}")
                continue
            
            seen_titles.add(title)
            
            # 匹配情绪分析
            event_sentiment = self._find_event_sentiment(
                event["title"],
                sentiment_analysis.get("event_sentiments", [])
            )
            
            # 🔥 根据新闻编号获取来源（最多5个不同平台）
            source_indices = event.get("source_news_indices", [])
            sources = []
            seen_platforms = set()  # 用于去重平台
            
            if source_indices:
                for idx in source_indices:
                    if idx in news_index_map:
                        news = news_index_map[idx]
                        platform_name = news.get("platform_name", "未知来源")
                        
                        # 🔥 只保留不同的平台，最多5个
                        if platform_name not in seen_platforms and len(sources) < 5:
                            sources.append({
                                "platform_name": platform_name,
                                "url": news.get("url", "")
                            })
                            seen_platforms.add(platform_name)
                
                logger.info(f"事件 '{title[:30]}...' 引用了 {len(sources)} 个不同平台")
            else:
                # 如果LLM没有输出编号，标记为未知来源
                logger.warning(f"事件 '{title[:30]}...' 没有引用新闻编号")
                sources = [{"platform_name": "未知来源", "url": ""}]
            
            key_events.append({
                "title": event["title"],
                "importance": event.get("importance", 50),
                "sentiment": event_sentiment.get("sentiment", "neutral"),
                "sentiment_strength": event_sentiment.get("strength", "medium"),
                "affected_industries": event.get("affected_industries", []),
                "affected_stocks": event.get("affected_stocks", []),
                "news_count": len(sources),
                "frequency": len(sources),
                "summary": event.get("reasoning", ""),
                "sources": sources,  # 🔥 多个来源
                # 🔥 保留预期交易字段
                "expectation_trading": event_sentiment.get("expectation_trading", {
                    "status": "none",
                    "risk_level": "low", 
                    "direction": "consistent",
                    "label": "无预期交易",
                    "reasoning": "未分析预期交易状态"
                })
            })
        
        logger.info(f"关键事件去重：原始 {len(events)} 个，去重后 {len(key_events)} 个")
        
        # 按重要性排序
        key_events.sort(key=lambda x: x["importance"], reverse=True)
        
        # 🔥 提取行业影响并进行关联分析
        industries = market_analysis.get("industries", [])
        industry_impact = []
        
        # 🔥 获取标准行业列表
        standard_industries = await self._get_standard_industries()
        
        logger.info(f"获取到 {len(standard_industries)} 个标准行业")
        if standard_industries:
            logger.info(f"标准行业示例（前10个）: {standard_industries[:10]}")
        
        # 🔥 调用行业关联Agent
        ai_industry_names = [ind["name"] for ind in industries if ind.get("name")]
        logger.info(f"AI识别的行业（{len(ai_industry_names)}个）: {ai_industry_names}")
        
        industry_mapping = {}
        
        if ai_industry_names and standard_industries:
            try:
                logger.info("开始调用行业关联Agent...")
                industry_mapping = await self.industry_mapper.analyze(
                    ai_industries=ai_industry_names,
                    standard_industries=standard_industries,
                    llm=llm  # 🔥 使用函数参数中的 llm
                )
                logger.info(f"行业关联分析完成：{len(industry_mapping)} 个AI行业有关联")
                if industry_mapping:
                    for ai_ind, relations in industry_mapping.items():
                        logger.info(f"  {ai_ind} -> {len(relations)} 个关联: {[r['industry'] for r in relations]}")
            except Exception as e:
                logger.error(f"行业关联分析失败: {e}", exc_info=True)
                industry_mapping = {}
        else:
            if not ai_industry_names:
                logger.warning("AI行业列表为空，跳过行业关联分析")
            if not standard_industries:
                logger.warning("标准行业列表为空，跳过行业关联分析")
        
        for industry in industries:
            # 计算该行业的相关事件数
            event_count = len([e for e in events if industry["name"] in e.get("affected_industries", [])])
            
            # 🔥 只保留有相关事件的行业（过滤掉 event_count = 0 的行业）
            if event_count > 0:
                # 🔥 添加关联的标准行业
                related_standards = industry_mapping.get(industry["name"], [])
                
                industry_impact.append({
                    "industry": industry["name"],
                    "impact_score": industry.get("impact_score", 50),
                    "sentiment": "positive",  # 简化处理
                    "event_count": event_count,
                    "key_drivers": industry.get("key_drivers", []),
                    "related_standard_industries": related_standards  # 🔥 新增字段
                })
            else:
                logger.warning(f"行业 '{industry['name']}' 没有关联的具体事件，已过滤")
        
        # 按影响程度排序
        industry_impact.sort(key=lambda x: x["impact_score"], reverse=True)
        
        # 市场情绪
        overall_sentiment = sentiment_analysis.get("overall_sentiment", {})
        
        # 转换情绪和趋势为中文
        sentiment_map = {
            'positive': '积极',
            'negative': '消极',
            'neutral': '中性',
            'optimistic': '乐观',
            'pessimistic': '悲观'
        }
        trend_map = {
            'stable': '稳定',
            'improving': '改善',
            'declining': '下降',
            'rising': '上升',
            'falling': '下跌'
        }
        
        sentiment_text = sentiment_map.get(overall_sentiment.get('sentiment', 'neutral'), '中性')
        trend_text = trend_map.get(overall_sentiment.get('trend', 'stable'), '稳定')
        
        market_sentiment = {
            "overall_score": overall_sentiment.get("score", 50),
            "trend": overall_sentiment.get("trend", "stable"),
            "confidence_level": sentiment_analysis.get("risk_assessment", {}).get("confidence_level", "medium"),
            "risk_level": sentiment_analysis.get("risk_assessment", {}).get("risk_level", "medium"),
            "description": f"市场整体情绪为{sentiment_text}，趋势{trend_text}",
            # 🔥 添加多维度评分
            "multi_dimensional_scores": sentiment_analysis.get("multi_dimensional_scores", {
                "policy_environment": 50,
                "industry_prosperity": 50,
                "capital_flow": 50,
                "market_confidence": 50,
                "risk_control": 50
            })
        }
        
        # 风险提示
        risk_alerts = sentiment_analysis.get("risk_assessment", {}).get("risk_alerts", [])
        
        # 统计信息
        total_news = len(news_data)  # 原始新闻总数
        filtered_count = len(filtered_news)  # 筛选后新闻数
        unique_news = len(set(item.get("dedup_key", item.get("news_id", "")) for item in news_data))
        high_frequency_news = len([item for item in news_data if item.get("frequency", 1) >= 3])
        
        statistics = {
            "total_news": total_news,
            "filtered_news": filtered_count,  # 🔥 新增：筛选后新闻数
            "unique_news": unique_news,
            "duplicates_removed": total_news - unique_news,
            "high_frequency_news": high_frequency_news,
            "events_identified": len(events),
            "industries_affected": len(industries)
            # 🔥 移除 stocks_mentioned，因为不再提取股票
        }
        
        # 生成摘要（移除股票统计）
        summary = f"最近24小时市场出现 {len(events)} 个重要事件，涉及 {len(industries)} 个行业。"
        
        return {
            "summary": summary,
            "key_events": key_events,
            "industry_impact": industry_impact,
            "market_sentiment": market_sentiment,
            "risk_alerts": risk_alerts,
            "statistics": statistics
        }
    
    def _find_event_sentiment(self, event_title: str, event_sentiments: List[Dict]) -> Dict:
        """
        查找事件的情绪分析
        
        Args:
            event_title: 事件标题
            event_sentiments: 事件情绪列表
            
        Returns:
            情绪分析字典
        """
        for sentiment in event_sentiments:
            if sentiment.get("event_title") == event_title:
                return sentiment
        
        # 默认返回中性
        return {
            "sentiment": "neutral",
            "strength": "medium",
            "market_reaction": "观望"
        }
    

    
    async def _get_stock_info(self, stock_code_or_name: str) -> Optional[Dict]:
        """
        从 stock_basic_info 集合获取股票信息
        
        Args:
            stock_code_or_name: 股票代码或股票名称
            
        Returns:
            股票信息字典，如果不存在则返回 None
        """
        try:
            from app.core.database import get_mongo_db
            db = get_mongo_db()
            
            # 🔥 先尝试用代码查询
            stock_info = await db.stock_basic_info.find_one(
                {"code": stock_code_or_name},
                {"code": 1, "name": 1, "industry": 1, "_id": 0}
            )
            
            # 🔥 如果找不到，尝试用名称查询
            if not stock_info:
                stock_info = await db.stock_basic_info.find_one(
                    {"name": stock_code_or_name},
                    {"code": 1, "name": 1, "industry": 1, "_id": 0}
                )
            
            return stock_info
            
        except Exception as e:
            logger.error(f"查询股票信息失败 {stock_code_or_name}: {e}")
            return None
    
    async def _get_standard_industries(self) -> List[str]:
        """
        从 stock_basic_info 获取所有标准行业
        
        Returns:
            标准行业列表
        """
        try:
            from app.core.database import get_mongo_db
            db = get_mongo_db()
            
            # 先检查集合是否有数据
            total_count = await db.stock_basic_info.count_documents({})
            logger.info(f"stock_basic_info 集合总记录数: {total_count}")
            
            if total_count == 0:
                logger.warning("stock_basic_info 集合为空，请先同步股票基础信息")
                return []
            
            # 聚合查询：获取所有唯一的行业（只查上市股票）
            pipeline = [
                {"$match": {
                    "list_status": "L",  # 只查上市股票
                    "industry": {"$exists": True, "$ne": None, "$ne": ""}  # 只查有行业信息的
                }},
                {"$group": {"_id": "$industry"}},
                {"$sort": {"_id": 1}}
            ]
            
            result = await db.stock_basic_info.aggregate(pipeline).to_list(length=None)
            industries = [r["_id"] for r in result if r["_id"]]
            
            logger.info(f"获取到 {len(industries)} 个标准行业")
            if industries:
                logger.info(f"标准行业示例: {industries[:10]}")
            
            return industries
            
        except Exception as e:
            logger.error(f"获取标准行业列表失败: {e}")
            return []

