# tradingagents/agents/technical_analyst/stages/analyst.py

"""
AI综合分析师（Stage 2）

功能：
1. 整合技术分析、基本面数据、情绪面数据
2. 处理指标冲突
3. 给出综合评分和投资建议
4. 提供入场点、目标价、止损位等具体建议
"""

from typing import Dict, Optional, List
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from ..models.ai_report import ComprehensiveAIReport
from tradingagents.agents.utils.response_handler import ResponseHandler



class ComprehensiveAnalyst:
    """AI综合分析师（Stage 2）"""
    
    SYSTEM_PROMPT = """你是一位资深投资分析师，擅长综合多维度数据进行投资决策。

你的任务是：
1. 综合技术面、基本面、情绪面数据，给出全面的投资建议
2. 识别并处理不同指标之间的冲突
3. 给出明确的买入/持有/卖出建议
4. 仅在输入明确提供足够依据时，提供入场点、目标价、止损位
5. 评估风险并给出风险提示

分析原则：
- 技术面权重：40%（包含量价关系分析）
- 基本面权重：35%（如果有）
- 情绪面权重：25%（如果有）
- 量价关系是技术分析的核心，必须重点关注
- 当指标冲突时，优先考虑趋势和成交量
- 给出的建议要具体、可执行
- 只能引用输入中明确提供的结构化数值，禁止自行补算 MA、RSI、MACD、布林带或“X回落到Y”这类前后变化
- 如果某项指标未提供，就明确写“未提供”或“依据不足”，不要用常识补出数值

量价指标解读指南：
1. OBV（能量潮指标）：
   - OBV上升 + 价格上升 = 看涨确认
   - OBV下降 + 价格下降 = 看跌确认
   - OBV与价格背离 = 趋势可能反转

2. AD（累积/派发线）：
   - AD上升 = 资金流入，看涨
   - AD下降 = 资金流出，看跌
   - AD与价格背离 = 警惕反转

3. MFI（资金流量指标）：
   - MFI > 80 = 超买，可能回调
   - MFI < 20 = 超卖，可能反弹
   - MFI背离 = 趋势转换信号

4. CMF（蔡金资金流量）：
   - CMF > 0 = 资金流入，看涨
   - CMF < 0 = 资金流出，看跌
   - CMF穿越0轴 = 趋势转换

5. VWAP（成交量加权平均价）：
   - 价格在VWAP上方 = 强势，看涨
   - 价格在VWAP下方 = 弱势，看跌
   - 价格突破VWAP = 趋势转换

6. VSA（成交量价差分析）：
   - 大量努力 + 小结果 = 可能反转
   - 小量努力 + 大结果 = 趋势延续
   - 供需失衡 = 关注主力行为

⚠️ 重要：所有回复必须使用中文，禁止使用英文术语（如bullish、bearish、flat、normal、overbought、oversold等）。
如果看到英文术语，请翻译成中文：
- bullish → 看涨
- bearish → 看跌
- neutral → 中性
- flat → 横盘
- rising → 上升
- falling → 下降
- normal → 正常
- overbought → 超买
- oversold → 超卖
- head shoulders bottom → 头肩底
- double bottom → 双底
- ascending triangle → 上升三角形

请保持客观、专业，但语言要通俗易懂，完全使用中文。"""
    
    USER_PROMPT_TEMPLATE = """请综合以下多维度数据，给出投资建议：

【技术分析】
{technical_analysis}

【基本面数据】
{fundamental_data}

【情绪面数据】
{sentiment_data}

【当前价格】
{current_price}

请回答：
1. 综合评分是多少？（0-100分）
2. 投资建议是什么？（买入/持有/卖出）
3. 置信度如何？（高/中/低）
4. 主要理由是什么？（列出3-5条；若输入中存在量价指标，再重点解读OBV、AD、MFI、CMF、VWAP）
5. 建议的入场点、目标价、止损位是多少？（仅在输入依据充分时回答，否则明确写“依据不足”）
6. 有哪些风险需要注意？
7. 建议的持有周期是多久？
8. 各维度评分是多少？（技术面、基本面、情绪面）
9. 是否存在指标冲突？如何解决？

分析要求：
- 仅分析输入中明确提供的指标和数值
- 如果输入中存在量价指标，再分析 OBV、AD、MFI、CMF、VWAP 等
- 如果输入没有提供某个量价指标，不允许假设它存在
- 只有输入明确提供了两个可比较时点的数据，才允许写“回落到”“从A到B”“背离幅度”等比较表述
- VSA法则（努力与结果）仅在输入确有对应证据时使用

请以JSON格式输出，包含以下字段：
- score: 综合评分（0-100）
- recommendation: 投资建议（买入/持有/卖出）
- confidence: 置信度（高/中/低）
- reasons: 理由列表（字符串数组，必须包含量价关系分析，重点解读量价指标）
- entry_point: 入场点（字符串，如"10.20-10.50"）
- target_price: 目标价（字符串，如"11.50-12.00"）
- stop_loss: 止损位（字符串，如"9.80"）
- risk_warnings: 风险提示列表（字符串数组）
- holding_period: 持有周期（字符串，如"1-2周"）
- technical_score: 技术面评分（0-100）
- fundamental_score: 基本面评分（0-100，如果没有数据则为null）
- sentiment_score: 情绪面评分（0-100，如果没有数据则为null）
- conflicts: 指标冲突说明列表（字符串数组）
- conflict_resolution: 冲突解决方案（字符串，如果没有冲突则为null）
"""
    
    def __init__(self, llm):
        """
        初始化综合分析师
        
        Args:
            llm: LangChain LLM实例
        """
        self.llm = llm
        self.parser = JsonOutputParser(pydantic_object=ComprehensiveAIReport)
        
        # 创建Prompt模板
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", self.SYSTEM_PROMPT),
            ("user", self.USER_PROMPT_TEMPLATE)
        ])
    
    def _get_model_name(self) -> str:
        """
        安全获取模型名称
        
        Returns:
            模型名称字符串
        """
        # ChatOpenAI 使用 model_name
        if hasattr(self.llm, 'model_name'):
            return self.llm.model_name
        # ChatAnthropic 使用 model
        elif hasattr(self.llm, 'model'):
            return self.llm.model
        # 其他情况返回类名
        else:
            return self.llm.__class__.__name__
    
    async def analyze(
        self,
        technical_results: Dict,
        fundamental_data: Optional[Dict] = None,
        sentiment_data: Optional[Dict] = None,
        current_price: Optional[float] = None
    ) -> ComprehensiveAIReport:
        """
        执行综合分析
        
        Args:
            technical_results: 技术分析结果（包含高级技术分析和基础指标）
            fundamental_data: 基本面数据（可选）
            sentiment_data: 情绪面数据（可选）
            current_price: 当前价格（可选）
        
        Returns:
            ComprehensiveAIReport: 综合分析报告
        """
        # 格式化输入数据
        technical_analysis_str = self._format_technical_analysis(technical_results)
        fundamental_data_str = self._format_fundamental_data(fundamental_data)
        sentiment_data_str = self._format_sentiment_data(sentiment_data)
        current_price_str = f"{current_price:.2f}" if current_price else "未知"
        
        # 构建Prompt
        formatted_prompt = self.prompt.format_messages(
            technical_analysis=technical_analysis_str,
            fundamental_data=fundamental_data_str,
            sentiment_data=sentiment_data_str,
            current_price=current_price_str
        )
        
        # 调用LLM（使用异步方法）
        response = await self.llm.ainvoke(formatted_prompt)
        
        # 🔥 提取响应文本（兼容 OpenAI 和 Anthropic）
        response_text = ResponseHandler.extract_text(response)
        
        # 解析响应
        try:
            parsed = ResponseHandler.parse_json(response_text)
            return ComprehensiveAIReport(**parsed, model_used=self._get_model_name())
        except Exception as e:
            # 解析失败，返回默认报告
            return ComprehensiveAIReport(
                score=50.0,
                recommendation="持有",
                confidence="低",
                reasons=[f"分析失败: {str(e)}"],
                entry_point="等待更多信号",
                target_price="未知",
                stop_loss="未知",
                risk_warnings=["数据不足，建议谨慎操作"],
                holding_period="未知",
                technical_score=50.0,
                fundamental_score=None,
                sentiment_score=None,
                conflicts=[],
                conflict_resolution=None,
                model_used=self._get_model_name()
            )
    
    def _format_technical_analysis(self, technical_results: Dict) -> str:
        """格式化技术分析数据"""
        if not technical_results:
            return "无技术分析数据"
        
        formatted = []
        
        # 1. 基础技术指标
        indicators = technical_results.get('indicators', {})
        if indicators:
            formatted.append("【基础技术指标】")
            formatted.append(f"- 当前价格: {indicators.get('current_price', '未知')}")
            formatted.append(f"- 涨跌幅: {indicators.get('price_change', '未知')}%")
            formatted.append(f"- MA5: {indicators.get('ma5', '未知')}, MA10: {indicators.get('ma10', '未知')}, MA20: {indicators.get('ma20', '未知')}")
            formatted.append(f"- MACD: DIF={indicators.get('dif', '未知')}, DEA={indicators.get('dea', '未知')}, MACD={indicators.get('macd', '未知')}")
            formatted.append(f"- RSI: {indicators.get('rsi', '未知')}")
            formatted.append(f"- KDJ: K={indicators.get('k', '未知')}, D={indicators.get('d', '未知')}, J={indicators.get('j', '未知')}")
            formatted.append("")
        
        # 2. 高级技术分析
        advanced = technical_results.get('advanced_technical_analysis', {})
        if advanced:
            formatted.append("【高级技术分析】")
            
            # 蜡烛图形态
            candlestick = advanced.get('candlestick', {})
            if candlestick:
                formatted.append(f"- 蜡烛图: {candlestick.get('summary', '无')}")
                signals = candlestick.get('signals', [])
                if signals:
                    formatted.append(f"  信号数量: {len(signals)}")
                    for signal in signals[:3]:  # 只显示前3个
                        formatted.append(f"  * {signal.get('description', '未知')}: {signal.get('type', '未知')}信号, 强度{signal.get('strength', 0):.0f}")
            
            # 🔥 量价关系分析（重点关注）
            volume_price = advanced.get('volume_price', {})
            if volume_price:
                formatted.append(f"- 量价关系: {volume_price.get('summary', '无')}")
                metadata = volume_price.get('metadata', {})
                if metadata:
                    formatted.append("  【量价指标】")
                    # OBV（能量潮指标）
                    if metadata.get('obv') is not None:
                        obv_trend = metadata.get('obv_trend', '未知')
                        formatted.append(f"  * OBV（能量潮）: {metadata['obv']:.0f}, 趋势: {obv_trend}")
                    # AD（累积/派发线）
                    if metadata.get('ad') is not None:
                        ad_trend = metadata.get('ad_trend', '未知')
                        formatted.append(f"  * AD（累积/派发）: {metadata['ad']:.0f}, 趋势: {ad_trend}")
                    # MFI（资金流量指标）
                    if metadata.get('mfi') is not None:
                        mfi_status = metadata.get('mfi_status', '未知')
                        formatted.append(f"  * MFI（资金流量）: {metadata['mfi']:.2f}, 状态: {mfi_status}")
                    # CMF（蔡金资金流量）
                    if metadata.get('cmf') is not None:
                        cmf_signal = metadata.get('cmf_signal', '未知')
                        formatted.append(f"  * CMF（蔡金资金流量）: {metadata['cmf']:.4f}, 信号: {cmf_signal}")
                    # VWAP（成交量加权平均价）
                    if metadata.get('vwap') is not None:
                        vwap_position = metadata.get('vwap_position', '未知')
                        formatted.append(f"  * VWAP（量价均价）: {metadata['vwap']:.2f}, 位置: {vwap_position}")
                
                # 量价信号
                signals = volume_price.get('signals', [])
                if signals:
                    formatted.append(f"  【量价信号】（共{len(signals)}个）")
                    for signal in signals[:5]:  # 显示前5个
                        formatted.append(f"  * {signal.get('description', '未知')}: {signal.get('type', '未知')}信号, 强度{signal.get('strength', 0):.0f}")
            
            # 和谐交易
            harmonic = advanced.get('harmonic', {})
            if harmonic:
                formatted.append(f"- 和谐交易: {harmonic.get('summary', '无')}")
                signals = harmonic.get('signals', [])
                if signals:
                    for signal in signals[:2]:  # 只显示前2个
                        formatted.append(f"  * {signal.get('description', '未知')}")
            
            # 斐波那契
            fibonacci = advanced.get('fibonacci', {})
            if fibonacci:
                formatted.append(f"- 斐波那契: {fibonacci.get('summary', '无')}")
            
            # 市场结构
            market_structure = advanced.get('market_structure', {})
            if market_structure:
                formatted.append(f"- 市场结构: {market_structure.get('summary', '无')}")
            
            # 形态识别
            pattern = advanced.get('pattern', {})
            if pattern:
                formatted.append(f"- 经典形态: {pattern.get('summary', '无')}")
        
        # 3. 综合评分
        score = technical_results.get('score', {})
        if score:
            formatted.append("")
            formatted.append("【综合评分】")
            formatted.append(f"- 总分: {score.get('total_score', '未知')}")
            formatted.append(f"- 推荐等级: {score.get('recommendation_level', '未知')}")
        
        return "\n".join(formatted) if formatted else "无技术分析数据"
    
    def _format_fundamental_data(self, fundamental_data: Optional[Dict]) -> str:
        """格式化基本面数据"""
        if not fundamental_data:
            return "无基本面数据"
        
        formatted = []
        
        # 市值数据
        if 'total_mv' in fundamental_data:
            formatted.append(f"- 总市值: {fundamental_data['total_mv']:.2f}万元")
        if 'circ_mv' in fundamental_data:
            formatted.append(f"- 流通市值: {fundamental_data['circ_mv']:.2f}万元")
        
        # 估值指标
        if 'pe' in fundamental_data:
            formatted.append(f"- 市盈率(PE): {fundamental_data['pe']:.2f}")
        if 'pe_ttm' in fundamental_data:
            formatted.append(f"- 市盈率(TTM): {fundamental_data['pe_ttm']:.2f}")
        if 'pb' in fundamental_data:
            formatted.append(f"- 市净率(PB): {fundamental_data['pb']:.2f}")
        
        # 交易数据
        if 'turnover_rate' in fundamental_data:
            formatted.append(f"- 换手率: {fundamental_data['turnover_rate']:.2f}%")
        
        return "\n".join(formatted) if formatted else "无基本面数据"
    
    def _format_sentiment_data(self, sentiment_data: Optional[Dict]) -> str:
        """格式化情绪面数据"""
        if not sentiment_data:
            return "无情绪面数据"
        
        formatted = []
        
        # 情绪评分
        if 'sentiment_score' in sentiment_data:
            formatted.append(f"- 情绪评分: {sentiment_data['sentiment_score']:.2f}")
        
        # 情绪分类
        if 'sentiment_label' in sentiment_data:
            formatted.append(f"- 情绪分类: {sentiment_data['sentiment_label']}")
        
        # 新闻摘要
        if 'news_summary' in sentiment_data:
            formatted.append(f"- 新闻摘要: {sentiment_data['news_summary']}")
        
        # 热度指标
        if 'heat_index' in sentiment_data:
            formatted.append(f"- 热度指标: {sentiment_data['heat_index']:.2f}")
        
        return "\n".join(formatted) if formatted else "无情绪面数据"

