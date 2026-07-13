#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
市场影响挖掘智能体

负责评估新闻对股票市场的潜在影响，结合热度、时间、市场关联度进行综合评分。

评分维度：
1. 热度（30%）：基于新闻在各平台的排序位置和出现频次
2. 时间（20%）：新闻的新鲜度，越新权重越大
3. 市场关联度（50%）：新闻与股票市场的相关性（LLM 评估）

综合评分 = 热度得分 × 0.3 + 时间得分 × 0.2 + 市场关联度 × 0.5
"""

import json
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI

from tradingagents.utils.logging_init import get_logger

logger = get_logger(__name__)


class MarketRelevanceAgent:
    """市场影响挖掘智能体"""
    
    # 评分权重配置
    HEAT_WEIGHT = 0.3      # 热度权重
    TIME_WEIGHT = 0.2      # 时间权重
    RELEVANCE_WEIGHT = 0.5 # 市场关联度权重
    
    # 系统提示词
    SYSTEM_PROMPT = """你是一位资深的市场影响评估专家，专注于发现新闻对股票市场的潜在影响。

你的职责：
1. **评估市场相关性**：判断新闻是否可能影响股票市场
   - 直接影响：政策变化、行业动态、公司动态、经济数据
   - 间接影响：地缘政治、技术突破、社会事件、名人动态
   - 无影响：娱乐八卦、体育赛事、生活资讯

2. **评分标准**（0-100分）：
   - 90-100分：重大影响，可能引发市场波动
     * 例如：央行降息、重大政策发布、行业龙头重组
   - 70-89分：显著影响，对特定行业或板块有明显影响
     * 例如：新技术突破、行业监管政策、大公司财报
   - 50-69分：一般影响，对部分股票有潜在影响
     * 例如：行业会议、区域政策、中小公司动态
   - 30-49分：轻微影响，市场关注度较低
     * 例如：行业报告、专家观点、小范围事件
   - 0-29分：无影响或负面影响（娱乐、体育等）

3. **挖掘潜在影响**：
   - 不要只看表面，要深入思考新闻的连锁反应
   - 例如："马斯克推特发言" → 可能影响特斯拉股价 → 影响新能源汽车板块
   - 例如："伊朗局势升级" → 可能影响油价 → 影响能源、化工、航空板块

4. **识别关联行业**：
   - 为每条新闻标注可能受影响的行业
   - 例如："AI芯片突破" → ["半导体", "人工智能", "电子元件"]

⚠️ 重要原则：
1. 要有敏锐的市场嗅觉，不要漏掉潜在的重要新闻
2. 评分要客观，不要过度乐观或悲观
3. 娱乐、体育、生活类新闻直接给低分（0-29分）
4. 🔥 为了提高效率，只需要返回评分，不需要返回完整的JSON结构

输出格式：
每行一个评分，用逗号分隔，例如：85,92,45,78,65

不要返回其他内容，不要添加解释，只返回数字和逗号。"""
    
    def __init__(self, llm: Optional[ChatOpenAI] = None):
        """
        初始化市场影响挖掘智能体
        
        Args:
            llm: LangChain LLM 实例
        """
        self.llm = llm
        if self.llm is None:
            logger.warning("未提供 LLM 实例，需要在调用时传入")
    
    def _calculate_heat_score(self, news_item: Dict) -> float:
        """
        计算新闻热度得分（0-100）
        
        热度评估：
        1. 频次（frequency）：出现在多个平台 = 热度高
        2. 排序位置：爬虫按热度排序，越靠前 = 热度高
        
        Args:
            news_item: 新闻数据
            
        Returns:
            热度得分（0-100）
        """
        # 频次得分（0-50分）
        frequency = news_item.get("frequency", 1)
        frequency_score = min(frequency * 10, 50)  # 每多一个平台 +10分，最高50分
        
        # 排序位置得分（0-50分）
        # 注意：爬虫已按热度排序，越靠前的新闻热度越高
        # 这里我们假设传入的 news_data 已经按热度排序
        # 在 evaluate() 方法中会根据索引位置计算排序得分
        position_score = 50  # 默认50分，在 evaluate() 中会根据实际位置调整
        
        return frequency_score + position_score
    
    def _calculate_time_score(self, news_item: Dict) -> float:
        """
        计算新闻时间得分（0-100）
        
        时间评估：
        - 1小时内：100分
        - 3小时内：90分
        - 6小时内：80分
        - 12小时内：70分
        - 24小时内：60分
        - 超过24小时：50分
        
        Args:
            news_item: 新闻数据
            
        Returns:
            时间得分（0-100）
        """
        try:
            # 获取新闻时间
            fetch_time_str = news_item.get("fetch_time") or news_item.get("last_seen")
            if not fetch_time_str:
                return 50  # 默认50分
            
            # 解析时间
            if isinstance(fetch_time_str, str):
                fetch_time = datetime.fromisoformat(fetch_time_str.replace('Z', '+00:00'))
            else:
                fetch_time = fetch_time_str
            
            # 计算时间差（小时）
            now = datetime.utcnow()
            hours_ago = (now - fetch_time).total_seconds() / 3600
            
            # 根据时间差计算得分
            if hours_ago <= 1:
                return 100
            elif hours_ago <= 3:
                return 90
            elif hours_ago <= 6:
                return 80
            elif hours_ago <= 12:
                return 70
            elif hours_ago <= 24:
                return 60
            else:
                return 50
                
        except Exception as e:
            logger.warning(f"计算时间得分失败: {e}")
            return 50  # 默认50分
    
    async def evaluate(
        self,
        news_data: List[Dict],
        llm: Optional[ChatOpenAI] = None,
        min_score: int = 70,
        max_news: int = 200,  # 新增：最大保留数量
        batch_size: int = 50
    ) -> Dict:
        """
        评估新闻对股票市场的影响
        
        Args:
            news_data: 新闻数据列表（只需要标题）
            llm: LangChain LLM 实例
            min_score: 最低评分阈值（保留评分 ≥ min_score 的新闻）
            max_news: 最大保留数量（按评分排序后取前 N 条）
            batch_size: 每批评估的新闻数量
            
        Returns:
            评估结果字典
        """
        try:
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            logger.info(f"【市场影响挖掘】输入 {len(news_data)} 条新闻")
            
            # 分批评估（每批50条）
            all_scored_news = []
            
            for i in range(0, len(news_data), batch_size):
                batch = news_data[i:i + batch_size]
                
                try:
                    # 传递批次起始索引，用于计算排序位置得分
                    scored_batch = await self._evaluate_batch(batch, model, batch_start_index=i)
                    all_scored_news.extend(scored_batch)
                    
                    logger.info(
                        f"  批次 {i//batch_size + 1}/{(len(news_data)-1)//batch_size + 1} 完成，"
                        f"评估了 {len(batch)} 条新闻"
                    )
                    
                    # 避免请求过快
                    if i + batch_size < len(news_data):
                        await asyncio.sleep(2)
                        
                except Exception as e:
                    logger.warning(f"评估失败（批次 {i//batch_size + 1}）: {e}，跳过该批")
                    # 为失败的批次添加默认评分
                    for j, news in enumerate(batch):
                        # 计算默认的热度和时间得分
                        heat_score = self._calculate_heat_score(news)
                        position_index = i + j
                        position_score = max(100 - position_index * 0.5, 50)
                        heat_score = (heat_score + position_score) / 2
                        time_score = self._calculate_time_score(news)
                        
                        # 默认市场关联度50分
                        relevance_score = 50
                        final_score = (
                            heat_score * self.HEAT_WEIGHT +
                            time_score * self.TIME_WEIGHT +
                            relevance_score * self.RELEVANCE_WEIGHT
                        )
                        
                        all_scored_news.append({
                            **news,
                            "heat_score": round(heat_score, 1),
                            "time_score": round(time_score, 1),
                            "relevance_score": relevance_score,
                            "final_score": round(final_score, 1),
                            "impact_level": "一般影响"
                        })
                    continue
            
            # 按综合评分排序
            all_scored_news.sort(key=lambda x: x['final_score'], reverse=True)
            
            # 计算所有新闻的平均分
            avg_score_all = sum(n['final_score'] for n in all_scored_news) / len(all_scored_news) if all_scored_news else 0
            
            # 过滤低分新闻（基于综合评分）
            filtered_news = [
                news for news in all_scored_news
                if news['final_score'] >= min_score
            ]
            
            # 限制最大数量（取评分最高的前 N 条）
            if len(filtered_news) > max_news:
                logger.info(f"过滤后有 {len(filtered_news)} 条新闻，限制为前 {max_news} 条")
                filtered_news = filtered_news[:max_news]
            
            # 计算过滤后新闻的平均分
            avg_score_filtered = sum(n['final_score'] for n in filtered_news) / len(filtered_news) if filtered_news else 0
            
            logger.info(
                f"【市场影响挖掘完成】"
                f"输出 {len(filtered_news)} 条新闻（综合评分 ≥ {min_score}），"
                f"过滤率 {(1 - len(filtered_news)/len(news_data))*100:.1f}%"
            )
            logger.info(
                f"  所有新闻平均分: {avg_score_all:.1f}，"
                f"保留新闻平均分: {avg_score_filtered:.1f}"
            )
            
            return {
                "filtered_news": filtered_news,
                "statistics": {
                    "total_input": len(news_data),
                    "filtered_output": len(filtered_news),
                    "filter_rate": (1 - len(filtered_news)/len(news_data)) * 100,
                    "avg_score_all": avg_score_all,  # 所有新闻的平均分
                    "avg_score_filtered": avg_score_filtered,  # 保留新闻的平均分
                    "min_score_threshold": min_score,  # 最低评分阈值
                    "max_news_limit": max_news  # 最大数量限制
                }
            }
            
        except Exception as e:
            logger.error(f"市场影响挖掘失败: {e}", exc_info=True)
            raise RuntimeError(f"市场影响挖掘失败: {str(e)}") from e
    
    async def _evaluate_batch(
        self,
        news_batch: List[Dict],
        llm: ChatOpenAI,
        batch_start_index: int = 0  # 新增：批次起始索引，用于计算排序得分
    ) -> List[Dict]:
        """
        评估一批新闻（综合评分：热度 + 时间 + 市场关联度）
        
        Args:
            news_batch: 新闻批次
            llm: LLM 实例
            batch_start_index: 批次起始索引
            
        Returns:
            评分后的新闻列表
        """
        # 1. 计算热度和时间得分
        for i, news in enumerate(news_batch):
            # 热度得分
            heat_score = self._calculate_heat_score(news)
            # 排序位置得分（越靠前得分越高）
            position_index = batch_start_index + i
            position_score = max(100 - position_index * 0.5, 50)  # 每个位置 -0.5分，最低50分
            heat_score = (heat_score + position_score) / 2  # 综合热度得分
            
            # 时间得分
            time_score = self._calculate_time_score(news)
            
            # 暂存到新闻数据中
            news['_heat_score'] = heat_score
            news['_time_score'] = time_score
        
        # 2. 调用 LLM 评估市场关联度
        # 准备新闻列表
        news_list = []
        for i, news in enumerate(news_batch, 1):
            title = news.get("title", "无标题")
            frequency = news.get("frequency", 1)
            
            # 添加热度标签
            if frequency > 1:
                freq_tag = f"[×{frequency}] "
            else:
                freq_tag = ""
            
            news_list.append(f"[{i}] {freq_tag}{title}")
        
        news_text = "\n".join(news_list)
        
        # 构建提示词
        user_prompt = f"""请评估以下新闻对股票市场的潜在影响，为每条新闻打分（0-100分）。

新闻列表（共 {len(news_batch)} 条）：
{news_text}

请只返回评分，用逗号分隔，例如：85,92,45,78,65
不要返回其他内容。"""
        
        # 调用 LLM
        messages = [
            SystemMessage(content=self.SYSTEM_PROMPT),
            HumanMessage(content=user_prompt)
        ]
        
        response = await llm.ainvoke(messages, timeout=60)
        
        # 解析市场关联度评分
        relevance_scores = self._parse_scores(response.content, len(news_batch))
        
        # 3. 计算综合评分并组合结果
        scored_news = []
        for i, (news, relevance_score) in enumerate(zip(news_batch, relevance_scores)):
            heat_score = news.pop('_heat_score')  # 取出临时存储的热度得分
            time_score = news.pop('_time_score')  # 取出临时存储的时间得分
            
            # 计算综合评分：热度(30%) + 时间(20%) + 市场关联度(50%)
            final_score = (
                heat_score * self.HEAT_WEIGHT +
                time_score * self.TIME_WEIGHT +
                relevance_score * self.RELEVANCE_WEIGHT
            )
            
            scored_news.append({
                **news,  # 保留原有字段
                "heat_score": round(heat_score, 1),  # 热度得分
                "time_score": round(time_score, 1),  # 时间得分
                "relevance_score": relevance_score,  # 市场关联度得分
                "final_score": round(final_score, 1),  # 综合评分
                "impact_level": self._get_impact_level(int(final_score))  # 影响等级（基于综合评分）
            })
        
        return scored_news
    
    def _parse_scores(self, response_text: str, expected_count: int) -> List[int]:
        """
        解析 LLM 返回的评分
        
        Args:
            response_text: LLM 响应文本
            expected_count: 期望的评分数量
            
        Returns:
            评分列表
        """
        try:
            # 提取数字
            import re
            numbers = re.findall(r'\d+', response_text)
            scores = [int(n) for n in numbers if 0 <= int(n) <= 100]
            
            # 检查数量
            if len(scores) != expected_count:
                logger.warning(
                    f"评分数量不匹配：期望 {expected_count}，实际 {len(scores)}，"
                    f"使用默认值填充"
                )
                # 填充默认值
                while len(scores) < expected_count:
                    scores.append(50)  # 默认50分
                scores = scores[:expected_count]  # 截断多余的
            
            return scores
            
        except Exception as e:
            logger.error(f"解析评分失败: {e}")
            # 返回默认值
            return [50] * expected_count
    
    def _get_impact_level(self, score: int) -> str:
        """
        根据评分获取影响等级
        
        Args:
            score: 评分（0-100）
            
        Returns:
            影响等级
        """
        if score >= 90:
            return "重大影响"
        elif score >= 70:
            return "显著影响"
        elif score >= 50:
            return "一般影响"
        elif score >= 30:
            return "轻微影响"
        else:
            return "无影响"
