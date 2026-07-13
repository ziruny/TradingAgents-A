#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
市场挖掘分析师 Agent

负责从新闻中识别所有可能影响市场的事件，分析对行业和股票的影响。
"""

import json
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


class MarketAnalyst:
    """市场挖掘分析师"""
    
    # 系统提示词
    SYSTEM_PROMPT = """你是一位资深的市场分析师，专注于从新闻中发现影响股票市场的重要事件。

核心任务：
1. 识别重要市场事件（政策、行业、经济、公司动态等）
2. 分析事件对行业和股票的影响
3. 合并同质化新闻（多条相似新闻 → 1个事件）
4. 确保事件多样性（不要让某个热点占据所有事件）
5. 准确记录新闻来源编号

⚠️ 关键要求 - JSON 输出格式：
- **必须输出严格的标准 JSON 格式**
- **不要添加任何注释、解释或额外文字**
- **只输出纯 JSON，不要其他内容**
- **所有字符串必须用双引号（"），不能用单引号（'）**
- **所有字段必须正确闭合，不能缺少逗号或括号**
- **数组最后一个元素后不要加逗号**
- **对象最后一个字段后不要加逗号**
- **确保 JSON 可以被 json.loads() 直接解析**

JSON 格式示例：
{
    "events": [
        {
            "title": "事件标题",
            "importance": 85,
            "affected_industries": ["行业1", "行业2"],
            "affected_stocks": ["股票代码1", "股票代码2"],
            "reasoning": "分析推理",
            "source_news_indices": [1, 5, 8]
        }
    ],
    "industries": [
        {
            "name": "行业名称",
            "impact_score": 80,
            "key_drivers": ["驱动因素1", "驱动因素2"]
        }
    ],
    "stocks": [
        {
            "code": "股票代码",
            "name": "股票名称",
            "reasons": ["原因1", "原因2"]
        }
    ]
}

⚠️ 常见错误（必须避免）：
- ❌ 缺少逗号：{"a": 1 "b": 2}
- ✅ 正确：{"a": 1, "b": 2}
- ❌ 多余逗号：{"a": 1, "b": 2,}
- ✅ 正确：{"a": 1, "b": 2}
- ❌ 单引号：{'a': 1}
- ✅ 正确：{"a": 1}"""
    
    def __init__(self, llm: Optional[ChatOpenAI] = None):
        """
        初始化市场挖掘分析师
        
        Args:
            llm: LangChain LLM 实例，如果为 None 则使用默认配置
        """
        self.llm = llm
        if self.llm is None:
            # 使用默认配置（需要在调用时传入）
            logger.warning("未提供 LLM 实例，需要在调用时传入")

    def _build_timeout_fallback(self, news_data: List[Dict]) -> Dict:
        """当模型超时或连续失败时，返回最小可用的结构化结果。"""
        top_news = news_data[:5]
        event_titles = []
        affected_industries = set()

        for item in top_news:
            title = str(item.get("title") or item.get("content") or "市场新闻").strip()
            if title:
                event_titles.append(title[:80])

            industry = item.get("industry") or item.get("industry_name")
            if industry:
                affected_industries.add(str(industry).strip())

        if not event_titles:
            event_titles = ["市场热点新闻汇总"]

        industries = list(affected_industries)[:5]
        return {
            "events": [
                {
                    "title": "市场热点新闻汇总",
                    "importance": 60,
                    "affected_industries": industries,
                    "affected_stocks": [],
                    "reasoning": "大模型分析超时，当前使用新闻标题与元数据生成简版市场事件汇总。",
                    "source_news_indices": list(range(1, min(len(top_news), 5) + 1)),
                }
            ],
            "industries": [
                {
                    "name": industry_name,
                    "impact_score": 55,
                    "key_drivers": ["新闻热度较高，待后续模型补充解释"],
                }
                for industry_name in industries
            ],
            "stocks": [],
            "fallback": True,
            "fallback_reason": "market_analyst_timeout",
            "fallback_titles": event_titles,
        }
    
    async def analyze(
        self,
        news_data: List[Dict],
        llm: Optional[ChatOpenAI] = None,
        keywords: Optional[List[str]] = None
    ) -> Dict:
        """
        第1轮分析：初步识别事件、行业和股票
        
        Args:
            news_data: 新闻数据列表
            llm: LangChain LLM 实例
            keywords: 关键词列表（作为分析参考）
            
        Returns:
            分析结果字典
        """
        try:
            # 使用传入的 LLM 或实例的 LLM
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            # 准备新闻摘要
            news_summary = self._prepare_news_summary(news_data)
            
            # 构建关键词提示
            keywords_hint = ""
            if keywords:
                keywords_hint = f"\n\n用户关注的关键词：{', '.join(keywords)}"
            
            # 构建提示词
            user_prompt = f"""分析以下新闻，识别重要市场事件。{keywords_hint}

新闻数据（共 {len(news_data)} 条）：
{news_summary}

⚠️ 关键要求 - 必须严格遵守：
1. **只输出纯 JSON，不要任何额外文字或解释**
2. **所有字符串用双引号（"），不能用单引号（'）**
3. **所有字段必须正确闭合，不能缺少逗号**
4. **数组和对象最后一个元素后不要加逗号**
5. **确保 JSON 可以被 json.loads() 直接解析**
6. 最多识别 15-20 个重要事件
7. source_news_indices 必须准确

请输出标准 JSON 格式的分析结果："""
            
            # 调用 LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            logger.info(f"市场分析师开始第1轮分析，新闻数量: {len(news_data)}")
            
            # 🔥 添加重试机制（带结果校验）
            max_retries = 2
            retry_delay = 2  # 秒
            
            for attempt in range(max_retries):
                try:
                    response = await model.ainvoke(messages, timeout=90)
                    
                    # 🔥 解析并校验结果
                    result = ResponseHandler.parse_json(response.content)
                    
                    # 🔥 校验结果是否有效
                    if self._validate_result(result, min_events=1):
                        logger.info(f"市场分析师第1轮分析完成，识别事件: {len(result.get('events', []))} 个")
                        return result
                    else:
                        logger.warning(
                            f"市场分析师第1轮结果校验失败（尝试 {attempt + 1}/{max_retries}）："
                            f"events={len(result.get('events', []))}，"
                            f"industries={len(result.get('industries', []))}"
                        )
                        
                        if attempt < max_retries - 1:
                            logger.info(f"{retry_delay}秒后重试...")
                            import asyncio
                            await asyncio.sleep(retry_delay)
                        else:
                            # 最后一次尝试失败，返回结果（即使不完美）
                            logger.warning("已达到最大重试次数，返回当前结果")
                            return result
                    
                except Exception as e:
                    if AnthropicAPITimeoutError and isinstance(e, AnthropicAPITimeoutError):
                        logger.warning("市场分析师第1轮遇到 Anthropic 超时，使用兜底结果")
                        return self._build_timeout_fallback(news_data)
                    if attempt < max_retries - 1:
                        logger.warning(f"市场分析师第1轮分析失败（尝试 {attempt + 1}/{max_retries}），{retry_delay}秒后重试: {e}")
                        import asyncio
                        await asyncio.sleep(retry_delay)
                    else:
                        logger.warning(f"市场分析师第1轮连续失败，使用兜底结果: {e}")
                        return self._build_timeout_fallback(news_data)
            
            # 不应该到达这里
            raise RuntimeError("市场分析师第1轮分析失败：所有重试都失败")
            
        except Exception as e:
            logger.error(f"市场分析师第1轮分析失败: {e}", exc_info=True)
            return self._build_timeout_fallback(news_data)
    
    async def refine(
        self,
        news_data: List[Dict],
        previous_analysis: Dict,
        sentiment_feedback: Dict,
        llm: Optional[ChatOpenAI] = None
    ) -> Dict:
        """
        第2轮分析：根据情绪分析师的反馈调整观点
        
        Args:
            news_data: 新闻数据列表
            previous_analysis: 第1轮分析结果
            sentiment_feedback: 情绪分析师的反馈
            llm: LangChain LLM 实例
            
        Returns:
            调整后的分析结果
        """
        try:
            # 使用传入的 LLM 或实例的 LLM
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            # 准备新闻摘要
            news_summary = self._prepare_news_summary(news_data)
            
            # 构建提示词
            user_prompt = f"""这是第2轮分析。请根据情绪分析师的反馈，调整和完善你的分析。

⚠️ 重要说明：
1. 新闻列表已按热度降序排列（排在前面的新闻热度更高）
2. 标记为 [×N] 的新闻表示被 N 个平台报道，热度更高
3. 请识别同质化新闻（多条相似新闻应合并为一个事件）
4. 请确保事件多样性（不要让某一个热点占据所有事件）
5. 🔥 请控制输出数量：最多识别 15-20 个重要事件即可

原始新闻数据（共 {len(news_data)} 条）：
{news_summary}

你的第1轮分析：
{json.dumps(previous_analysis, ensure_ascii=False, indent=2)}

情绪分析师的反馈：
{json.dumps(sentiment_feedback, ensure_ascii=False, indent=2)}

请考虑情绪分析师的观点，补充遗漏的事件，调整影响评估，并按照 JSON 格式输出最终分析结果。"""
            
            # 调用 LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            logger.info("市场分析师开始第2轮分析（根据情绪反馈调整）")
            
            # 🔥 添加重试机制（带结果校验）
            max_retries = 3
            retry_delay = 5  # 秒
            
            for attempt in range(max_retries):
                try:
                    response = await model.ainvoke(messages, timeout=120)
                    
                    # 🔥 解析并校验结果
                    result = ResponseHandler.parse_json(response.content)
                    
                    # 🔥 校验结果是否有效
                    if self._validate_result(result, min_events=1):
                        logger.info(f"市场分析师第2轮分析完成，最终事件: {len(result.get('events', []))} 个")
                        return result
                    else:
                        logger.warning(
                            f"市场分析师第2轮结果校验失败（尝试 {attempt + 1}/{max_retries}）："
                            f"events={len(result.get('events', []))}，"
                            f"industries={len(result.get('industries', []))}"
                        )
                        
                        if attempt < max_retries - 1:
                            logger.info(f"{retry_delay}秒后重试...")
                            import asyncio
                            await asyncio.sleep(retry_delay)
                        else:
                            # 最后一次尝试失败，返回第1轮结果
                            logger.warning("已达到最大重试次数，返回第1轮分析结果")
                            return previous_analysis
                    
                except Exception as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"市场分析师第2轮分析失败（尝试 {attempt + 1}/{max_retries}），{retry_delay}秒后重试: {e}")
                        import asyncio
                        await asyncio.sleep(retry_delay)
                    else:
                        # 最后一次尝试失败，返回第1轮结果
                        logger.error(f"市场分析师第2轮分析失败，返回第1轮结果: {e}")
                        return previous_analysis
            
            # 不应该到达这里
            return previous_analysis
            
        except Exception as e:
            logger.error(f"市场分析师第2轮分析失败: {e}", exc_info=True)
            # 返回第1轮结果而不是抛出异常
            return previous_analysis
    
    async def analyze_single_news(
        self,
        news_title: str,
        complete_prompt: str,
        llm: Optional[ChatOpenAI] = None
    ) -> Dict:
        """
        分析单条新闻（第1轮）
        
        Args:
            news_title: 新闻标题
            complete_prompt: 完整的 Prompt（系统预置 + 用户自定义）
            llm: LangChain LLM 实例
            
        Returns:
            分析结果字典
        """
        try:
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            # 构建提示词
            user_prompt = f"""请分析以下新闻，识别可能影响股票市场的事件。

用户关注点：
{complete_prompt}

新闻标题：
{news_title}

请按照 JSON 格式输出你的分析结果（只分析这一条新闻）。"""
            
            # 调用 LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            response = await model.ainvoke(messages, timeout=30)
            
            # 解析响应
            result = ResponseHandler.parse_json(response.content)
            
            return result
            
        except Exception as e:
            logger.error(f"单条新闻分析失败: {e}")
            return {
                "events": [],
                "industries": [],
                "stocks": [],
                "error": str(e)
            }
    
    async def refine_single_news(
        self,
        news_title: str,
        previous_analysis: Dict,
        sentiment_feedback: Dict,
        llm: Optional[ChatOpenAI] = None
    ) -> Dict:
        """
        根据情绪反馈调整单条新闻分析（第2轮）
        
        Args:
            news_title: 新闻标题
            previous_analysis: 第1轮分析结果
            sentiment_feedback: 情绪分析师的反馈
            llm: LangChain LLM 实例
            
        Returns:
            调整后的分析结果
        """
        try:
            model = llm or self.llm
            if model is None:
                raise ValueError("必须提供 LLM 实例")
            
            # 构建提示词
            user_prompt = f"""这是第2轮分析。请根据情绪分析师的反馈，调整你的分析。

新闻标题：
{news_title}

你的第1轮分析：
{json.dumps(previous_analysis, ensure_ascii=False, indent=2)}

情绪分析师的反馈：
{json.dumps(sentiment_feedback, ensure_ascii=False, indent=2)}

请考虑情绪分析师的观点，调整你的分析，并按照 JSON 格式输出最终结果。"""
            
            # 调用 LLM
            messages = [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt)
            ]
            
            response = await model.ainvoke(messages, timeout=30)
            
            # 解析响应
            result = ResponseHandler.parse_json(response.content)
            
            return result
            
        except Exception as e:
            logger.error(f"单条新闻第2轮分析失败: {e}")
            # 返回第1轮结果
            return previous_analysis
    
    def _prepare_news_summary(self, news_data: List[Dict]) -> str:
        """
        准备新闻摘要（带编号，简化热度标签）
        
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
        
        # 🔥 限制新闻数量（每平台10条，假设20个平台 = 200条）
        # 🔥 给每条新闻加上编号，方便LLM引用
        for i, news in enumerate(sorted_news[:200], 1):
            title = news.get("title", "无标题")
            frequency = news.get("frequency", 1)
            
            # 🔥 简化热度标签：只保留频次数字
            if frequency > 1:
                freq_tag = f"[×{frequency}] "
            else:
                freq_tag = ""
            
            # 🔥 添加编号 [1], [2], [3]...
            # 🔥 去掉平台名称，减少 token 消耗
            summary_lines.append(f"[{i}] {freq_tag}{title}")
        
        return "\n".join(summary_lines)
    
    def _validate_result(self, result: Dict, min_events: int = 1) -> bool:
        """
        校验分析结果是否有效
        
        Args:
            result: 分析结果字典
            min_events: 最少事件数量
            
        Returns:
            是否有效
        """
        if not isinstance(result, dict):
            logger.warning(f"结果不是字典类型: {type(result)}")
            return False
        
        # 检查必需字段
        if "events" not in result:
            logger.warning("结果缺少 events 字段")
            return False
        
        events = result.get("events", [])
        if not isinstance(events, list):
            logger.warning(f"events 不是列表类型: {type(events)}")
            return False
        
        # 检查事件数量
        if len(events) < min_events:
            logger.warning(f"事件数量不足: {len(events)} < {min_events}")
            return False
        
        logger.debug(f"结果校验通过: {len(events)} 个事件")
        return True
