#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
情绪分析师 Agent

负责判断新闻的情感倾向、评估情绪强度、预测市场反应。
"""

import json
import re
from typing import Dict, List, Optional
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_openai import ChatOpenAI

from tradingagents.utils.logging_init import get_logger
from tradingagents.agents.utils.response_handler import ResponseHandler


logger = get_logger(__name__)

try:
    from anthropic import APITimeoutError as AnthropicAPITimeoutError
except Exception:  # pragma: no cover
    AnthropicAPITimeoutError = tuple()  # type: ignore[assignment]


class SentimentAnalyst:
    """情绪分析师"""
    
    # 系统提示词
    SYSTEM_PROMPT = """你是一位专业的市场情绪分析师，分析新闻对市场情绪的影响。

核心任务：
1. 判断新闻的情感倾向（正面/负面/中性）
2. 评估情绪强度和市场反应
3. 识别风险和机会
4. 分析"预期交易"现象（利好落地是利空、利空落地是利好）

⚠️ 关键要求 - JSON 输出格式：
- **必须输出严格的标准 JSON 格式**
- **不要添加任何注释、解释或额外文字**
- **只输出纯 JSON，不要其他内容**
- **所有字符串必须用双引号（"），不能用单引号（'）**
- **所有字段必须正确闭合，不能缺少逗号或括号**
- **数组最后一个元素后不要加逗号**
- **对象最后一个字段后不要加逗号**
- **确保 JSON 可以被 json.loads() 直接解析**
- **所有内容必须使用中文**

JSON 格式示例：
{
    "overall_sentiment": {
        "sentiment": "positive",
        "strength": "medium",
        "score": 68,
        "trend": "improving"
    },
    "multi_dimensional_scores": {
        "policy_environment": 75,
        "industry_prosperity": 80,
        "capital_flow": 65,
        "market_confidence": 70,
        "risk_control": 60
    },
    "event_sentiments": [
        {
            "event_title": "事件标题",
            "sentiment": "positive",
            "strength": "strong",
            "market_reaction": "预测的市场反应",
            "reasoning": "分析推理",
            "expectation_trading": {
                "status": "landing",
                "risk_level": "high",
                "explanation": "说明"
            }
        }
    ],
    "risks": ["风险1", "风险2"],
    "opportunities": ["机会1", "机会2"]
}

⚠️ 常见错误（必须避免）：
- ❌ 缺少逗号：{"a": 1 "b": 2}
- ✅ 正确：{"a": 1, "b": 2}
- ❌ 多余逗号：{"a": 1, "b": 2,}
- ✅ 正确：{"a": 1, "b": 2}"""
    
    def __init__(self, llm: Optional[ChatOpenAI] = None):
        """
        初始化情绪分析师
        
        Args:
            llm: LangChain LLM 实例，如果为 None 则使用默认配置
        """
        self.llm = llm
        if self.llm is None:
            logger.warning("未提供 LLM 实例，需要在调用时传入")

    def _build_timeout_fallback(self, market_analysis: Dict) -> Dict:
        """超时或失败时返回最小可用的情绪结构。"""
        events = market_analysis.get("events", []) if isinstance(market_analysis, dict) else []
        event_sentiments = []
        for event in events[:5]:
            event_sentiments.append(
                {
                    "event_title": event.get("title", "市场事件"),
                    "sentiment": "neutral",
                    "strength": "medium",
                    "market_reaction": "大模型超时，暂按中性情绪处理，等待后续复核。",
                    "reasoning": "未能完成细粒度情绪推理，先使用中性保守判断。",
                    "expectation_trading": {
                        "status": "none",
                        "risk_level": "medium",
                        "explanation": "分析超时，暂未识别预期交易结构。",
                    },
                }
            )

        return {
            "overall_sentiment": {
                "sentiment": "neutral",
                "strength": "medium",
                "score": 50,
                "trend": "stable",
            },
            "multi_dimensional_scores": {
                "policy_environment": 50,
                "industry_prosperity": 50,
                "capital_flow": 50,
                "market_confidence": 50,
                "risk_control": 50,
            },
            "event_sentiments": event_sentiments,
            "risks": ["大模型情绪分析超时，当前结果为保守兜底版本"],
            "opportunities": [],
            "risk_assessment": {"risk_level": "medium", "summary": "建议人工复核关键情绪变化"},
            "fallback": True,
            "fallback_reason": "sentiment_analyst_timeout",
        }
    
    async def analyze(
        self,
        news_data: List[Dict],
        market_analysis: Dict,
        llm: Optional[ChatOpenAI] = None
    ) -> Dict:
        """
        第1轮分析：评估市场情绪和风险
        
        Args:
            news_data: 新闻数据列表
            market_analysis: 市场分析师的分析结果
            llm: LangChain LLM 实例
            
        Returns:
            情绪分析结果字典
        """
        try:
            # 使用传入的 LLM 或实例的 LLM
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            # 准备新闻摘要
            news_summary = self._prepare_news_summary(news_data)
            
            # 构建提示词
            user_prompt = f"""分析以下新闻的市场情绪和风险。

新闻数据（共 {len(news_data)} 条）：
{news_summary}

市场分析师的观点：
{json.dumps(market_analysis, ensure_ascii=False, indent=2)}

⚠️ 输出要求：
1. 必须严格按照 JSON 格式输出
2. 不要添加任何解释性文字
3. 只输出 JSON，不要其他内容
4. 确保 JSON 格式正确（所有字符串用双引号，所有字段闭合）
5. 每个事件必须包含 expectation_trading 字段

请输出 JSON 格式的分析结果："""
            
            # 调用 LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            logger.info(f"情绪分析师开始第1轮分析，新闻数量: {len(news_data)}")
            
            # 添加重试机制
            max_retries = 2
            retry_delay = 2  # 秒
            
            for attempt in range(max_retries):
                try:
                    response = await model.ainvoke(messages, timeout=90)
                    break  # 成功则跳出循环
                except Exception as e:
                    if AnthropicAPITimeoutError and isinstance(e, AnthropicAPITimeoutError):
                        logger.warning("情绪分析师第1轮遇到 Anthropic 超时，使用兜底结果")
                        return self._build_timeout_fallback(market_analysis)
                    if attempt < max_retries - 1:
                        logger.warning(f"情绪分析师第1轮分析失败（尝试 {attempt + 1}/{max_retries}），{retry_delay}秒后重试: {e}")
                        import asyncio
                        await asyncio.sleep(retry_delay)
                    else:
                        logger.warning(f"情绪分析师第1轮连续失败，使用兜底结果: {e}")
                        return self._build_timeout_fallback(market_analysis)
            
            # 解析响应
            result = ResponseHandler.parse_json(response.content)
            
            logger.info(f"情绪分析师第1轮分析完成，整体情绪: {result.get('overall_sentiment', {}).get('sentiment', 'unknown')}")
            
            return result
            
        except Exception as e:
            logger.error(f"情绪分析师第1轮分析失败: {e}", exc_info=True)
            return self._build_timeout_fallback(market_analysis)
    
    async def refine(
        self,
        news_data: List[Dict],
        previous_analysis: Dict,
        market_refinement: Dict,
        llm: Optional[ChatOpenAI] = None
    ) -> Dict:
        """
        第2轮分析：根据市场分析师的调整完善情绪评估
        
        Args:
            news_data: 新闻数据列表
            previous_analysis: 第1轮分析结果
            market_refinement: 市场分析师的第2轮分析
            llm: LangChain LLM 实例
            
        Returns:
            最终的情绪分析结果
        """
        try:
            # 使用传入的 LLM 或实例的 LLM
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            # 准备新闻摘要
            news_summary = self._prepare_news_summary(news_data)
            
            # 构建提示词
            user_prompt = f"""这是第2轮分析。请根据市场分析师的最新观点，完善你的情绪评估。

原始新闻数据（共 {len(news_data)} 条）：
{news_summary}

你的第1轮分析：
{json.dumps(previous_analysis, ensure_ascii=False, indent=2)}

市场分析师的最新观点：
{json.dumps(market_refinement, ensure_ascii=False, indent=2)}

请综合考虑市场分析师的调整，给出最终的情绪评估和风险判断，并按照 JSON 格式输出。"""
            
            # 调用 LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            logger.info("情绪分析师开始第2轮分析（完善评估）")
            
            # 添加重试机制
            max_retries = 3
            retry_delay = 5  # 秒
            
            for attempt in range(max_retries):
                try:
                    response = await model.ainvoke(messages)
                    break  # 成功则跳出循环
                except Exception as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"情绪分析师第2轮分析失败（尝试 {attempt + 1}/{max_retries}），{retry_delay}秒后重试: {e}")
                        import asyncio
                        await asyncio.sleep(retry_delay)
                    else:
                        raise  # 最后一次尝试失败，抛出异常
            
            # 解析响应
            result = ResponseHandler.parse_json(response.content)
            
            logger.info(f"情绪分析师第2轮分析完成，最终情绪: {result.get('overall_sentiment', {}).get('sentiment', 'unknown')}")
            
            return result
            
        except Exception as e:
            logger.error(f"情绪分析师第2轮分析失败: {e}", exc_info=True)
            # 抛出异常而不是返回第1轮结果
            raise RuntimeError(f"情绪分析师第2轮分析失败: {str(e)}") from e
    
    async def analyze_single_news(
        self,
        news_title: str,
        market_analysis: Dict,
        llm: Optional[ChatOpenAI] = None
    ) -> Dict:
        """
        分析单条新闻的情绪（第1轮）
        
        Args:
            news_title: 新闻标题
            market_analysis: 市场分析师对该新闻的分析
            llm: LangChain LLM 实例
            
        Returns:
            情绪分析结果字典
        """
        try:
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            # 构建提示词
            user_prompt = f"""请分析以下新闻的市场情绪和风险。

新闻标题：
{news_title}

市场分析师的观点：
{json.dumps(market_analysis, ensure_ascii=False, indent=2)}

请评估：
1. 这条新闻的情感倾向（正面/负面/中性）
2. 情绪强度和市场反应
3. 潜在风险

请按照 JSON 格式输出你的分析结果。"""
            
            # 调用 LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            response = await model.ainvoke(messages, timeout=120)
            
            # 解析响应
            result = ResponseHandler.parse_json(response.content)
            
            return result
            
        except Exception as e:
            logger.error(f"单条新闻情绪分析失败: {e}")
            return {
                "overall_sentiment": {
                    "sentiment": "neutral",
                    "strength": "weak",
                    "score": 50,
                    "trend": "stable"
                },
                "multi_dimensional_scores": {
                    "policy_environment": 50,
                    "industry_prosperity": 50,
                    "capital_flow": 50,
                    "market_confidence": 50,
                    "risk_control": 50
                },
                "event_sentiments": [],
                "risk_assessment": {
                    "risk_level": "medium",
                    "confidence_level": "low",
                    "risk_alerts": []
                },
                "error": str(e)
            }
    
    async def refine_single_news(
        self,
        news_title: str,
        previous_analysis: Dict,
        market_refinement: Dict,
        llm: Optional[ChatOpenAI] = None
    ) -> Dict:
        """
        根据市场分析调整单条新闻的情绪评估（第2轮）
        
        Args:
            news_title: 新闻标题
            previous_analysis: 第1轮分析结果
            market_refinement: 市场分析师的第2轮分析
            llm: LangChain LLM 实例
            
        Returns:
            调整后的情绪分析结果
        """
        try:
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            # 构建提示词
            user_prompt = f"""这是第2轮分析。请根据市场分析师的调整，完善你的情绪评估。

新闻标题：
{news_title}

你的第1轮分析：
{json.dumps(previous_analysis, ensure_ascii=False, indent=2)}

市场分析师的调整：
{json.dumps(market_refinement, ensure_ascii=False, indent=2)}

请综合考虑市场分析师的观点，给出最终的情绪评估，并按照 JSON 格式输出。"""
            
            # 调用 LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            response = await model.ainvoke(messages, timeout=120)
            
            # 解析响应
            result = ResponseHandler.parse_json(response.content)
            
            return result
            
        except Exception as e:
            logger.error(f"单条新闻第2轮情绪分析失败: {e}")
            # 返回第1轮结果
            return previous_analysis
    
    def _prepare_news_summary(self, news_data: List[Dict]) -> str:
        """
        准备新闻摘要
        
        Args:
            news_data: 新闻数据列表
            
        Returns:
            新闻摘要文本
        """
        summary_lines = []
        
        # 按频次排序（高频新闻优先）
        sorted_news = sorted(
            news_data,
            key=lambda x: (x.get("frequency", 1), x.get("last_seen", "")),
            reverse=True
        )
        
        for i, news in enumerate(sorted_news[:100], 1):  # 增加到 100 条，提供更多上下文
            platform = news.get("platform", "未知")
            title = news.get("title", "无标题")
            frequency = news.get("frequency", 1)
            
            freq_tag = f"[高频×{frequency}] " if frequency > 1 else ""
            summary_lines.append(f"{i}. {freq_tag}[{platform}] {title}")
        
        return "\n".join(summary_lines)
    
