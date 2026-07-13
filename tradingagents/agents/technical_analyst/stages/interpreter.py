"""
技术分析解读器（Stage 1）

将技术分析结果转换为通俗易懂的自然语言报告。
"""

import json
import logging
from typing import Dict, List
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser

from ..models.ai_report import AIReport, AISignalExplanation
from ..prompts.interpreter_prompts import INTERPRETER_SYSTEM_PROMPT, INTERPRETER_USER_PROMPT
from tradingagents.agents.utils.response_handler import ResponseHandler

logger = logging.getLogger(__name__)


class TechnicalAnalysisInterpreter:
    """技术分析解读器（Stage 1）"""
    
    def __init__(self, llm):
        """
        初始化解读器
        
        Args:
            llm: LangChain LLM 实例
        """
        self.llm = llm
        self.parser = JsonOutputParser(pydantic_object=AIReport)
        
        # 创建 Prompt 模板
        self.prompt = ChatPromptTemplate.from_messages([
            ("system", INTERPRETER_SYSTEM_PROMPT),
            ("user", INTERPRETER_USER_PROMPT)
        ])
    
    async def interpret(self, technical_results: Dict) -> AIReport:
        """
        解读技术分析结果
        
        Args:
            technical_results: 技术分析结果字典，格式：
                {
                    'candlestick': AnalysisResult,
                    'harmonic': AnalysisResult,
                    'fibonacci': AnalysisResult,
                    'market_structure': AnalysisResult,
                    'pattern': AnalysisResult
                }
        
        Returns:
            AIReport: AI 解读报告
        """
        try:
            # 格式化输入数据
            candlestick_signals = self._format_signals(
                technical_results.get('candlestick')
            )
            harmonic_signals = self._format_signals(
                technical_results.get('harmonic')
            )
            fibonacci_signals = self._format_signals(
                technical_results.get('fibonacci')
            )
            market_structure_signals = self._format_signals(
                technical_results.get('market_structure')
            )
            pattern_signals = self._format_signals(
                technical_results.get('pattern')
            )
            
            # 构建 Prompt
            formatted_prompt = self.prompt.format_messages(
                candlestick_signals=candlestick_signals,
                harmonic_signals=harmonic_signals,
                fibonacci_signals=fibonacci_signals,
                market_structure_signals=market_structure_signals,
                pattern_signals=pattern_signals
            )
            
            # 调用 LLM（使用异步方法）
            logger.info("调用 LLM 进行技术分析解读...")
            response = await self.llm.ainvoke(formatted_prompt)
            
            # 解析响应（使用统一工具类）
            try:
                # 使用 ResponseHandler 解析 JSON
                parsed = ResponseHandler.parse_json(response.content)
                
                # 获取模型名称
                model_name = getattr(self.llm, 'model_name', 'unknown')
                
                return AIReport(**parsed, model_used=model_name)
                
            except json.JSONDecodeError as e:
                logger.error(f"JSON 解析失败: {e}")
                logger.error(f"原始响应: {ResponseHandler.extract_text(response)}")
                
                # 返回默认报告
                return self._create_fallback_report(
                    f"AI 解析失败: {str(e)}",
                    technical_results
                )
        
        except Exception as e:
            logger.error(f"技术分析解读失败: {e}", exc_info=True)
            return self._create_fallback_report(
                f"解读失败: {str(e)}",
                technical_results
            )
    
    def _format_signals(self, result) -> str:
        """
        格式化分析结果
        
        Args:
            result: AnalysisResult 对象或 None
        
        Returns:
            str: 格式化的信号描述
        """
        if result is None:
            return "无数据"
        
        # 如果是字典，转换为对象
        if isinstance(result, dict):
            signals = result.get('signals', [])
            summary = result.get('summary', '')
        else:
            signals = result.signals
            summary = result.summary
        
        if not signals and not summary:
            return "无信号"
        
        formatted = []
        
        # 添加摘要
        if summary:
            formatted.append(f"摘要: {summary}")
        
        # 添加信号（最多5个）
        if signals:
            formatted.append("\n信号:")
            for i, signal in enumerate(signals[:5], 1):
                if isinstance(signal, dict):
                    signal_type = signal.get('type', '未知')
                    description = signal.get('description', '未知')
                    strength = signal.get('strength', 0)
                else:
                    # AnalysisSignal 是 Pydantic 模型，字段名是 type 不是 signal_type
                    signal_type = signal.type
                    description = signal.description
                    strength = signal.strength
                
                formatted.append(
                    f"  {i}. {description} ({signal_type}, 强度: {strength:.0f})"
                )
        
        return "\n".join(formatted) if formatted else "无信号"
    
    def _create_fallback_report(
        self,
        error_message: str,
        technical_results: Dict
    ) -> AIReport:
        """
        创建降级报告（当 AI 解读失败时）
        
        Args:
            error_message: 错误信息
            technical_results: 技术分析结果
        
        Returns:
            AIReport: 降级报告
        """
        # 统计信号
        bullish_count = 0
        bearish_count = 0
        
        for result in technical_results.values():
            if result is None:
                continue
            
            signals = result.signals if hasattr(result, 'signals') else result.get('signals', [])
            for signal in signals:
                # AnalysisSignal 是 Pydantic 模型，字段名是 type 不是 signal_type
                if isinstance(signal, dict):
                    signal_type = signal.get('type', '')
                else:
                    signal_type = signal.type
                
                if signal_type in ['bullish', 'buy']:
                    bullish_count += 1
                elif signal_type in ['bearish', 'sell']:
                    bearish_count += 1
        
        # 判断趋势
        if bullish_count > bearish_count:
            trend = "上涨"
        elif bearish_count > bullish_count:
            trend = "下跌"
        else:
            trend = "震荡"
        
        # 收集关键位置
        support_levels = []
        resistance_levels = []
        
        for result in technical_results.values():
            if result is None:
                continue
            
            key_levels = result.key_levels if hasattr(result, 'key_levels') else result.get('key_levels', {})
            if isinstance(key_levels, dict):
                support_levels.extend(key_levels.get('support_levels', []))
                support_levels.extend(key_levels.get('support', []))
                resistance_levels.extend(key_levels.get('resistance_levels', []))
                resistance_levels.extend(key_levels.get('resistance', []))
        
        return AIReport(
            summary=f"技术分析完成，检测到 {bullish_count} 个看涨信号和 {bearish_count} 个看跌信号。（注：{error_message}）",
            signals=[],
            trend=trend,
            key_levels={
                'support': list(set(support_levels))[:5],
                'resistance': list(set(resistance_levels))[:5]
            },
            beginner_advice="建议结合其他信息综合判断，谨慎操作。",
            model_used="fallback"
        )
