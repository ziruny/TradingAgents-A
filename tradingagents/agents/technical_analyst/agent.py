"""
技术分析 AI 智能体

提供技术分析结果的 AI 解读和综合分析。
"""

import logging
from typing import Dict, Optional

from .stages.interpreter import TechnicalAnalysisInterpreter
from .stages.analyst import ComprehensiveAnalyst
from .models.ai_report import AIReport, ComprehensiveAIReport

logger = logging.getLogger(__name__)


class TechnicalAnalysisAgent:
    """技术分析 AI 智能体（独立模块）"""
    
    def __init__(
        self,
        provider: str = "",
        model_name: str = "",
        temperature: float = 0.3,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        max_tokens: int = 4096,
        timeout: int = 300,  # 🔥 增加默认超时时间到 300 秒（5分钟）
        disable_thinking: bool = False  # 🆕 是否禁用 thinking（仅 Anthropic 接口）
    ):
        """
        初始化 AI 智能体
        
        Args:
            provider: 供应商名称（deepseek, openai, google等）
            model_name: 模型名称
            temperature: 温度参数（0-1，越低越确定）
            api_key: API 密钥
            base_url: API 基础 URL
            max_tokens: 最大 token 数
            timeout: 超时时间（秒）
            disable_thinking: 是否禁用 thinking（仅 Anthropic 接口有效，快速分析推荐禁用）
        """
        self.provider = provider
        self.model_name = model_name
        self.temperature = temperature
        
        # 使用统一的 LLM 创建函数
        logger.info(f"初始化 AI 智能体，供应商: {provider}, 模型: {model_name}, 温度: {temperature}")
        
        from tradingagents.graph.trading_graph import create_llm_by_provider
        
        # 🆕 尝试从配置获取 interface_type（如果可用）
        interface_type = None
        try:
            from app.services.core.config.llm_compat import get_provider_and_url_by_model_sync
            provider_info = get_provider_and_url_by_model_sync(model_name)
            interface_type = provider_info.get('interface_type')
            logger.info(f"从配置获取到 interface_type: {interface_type}")
        except Exception as e:
            logger.warning(f"无法从配置获取 interface_type，使用旧逻辑: {e}")
        
        self.llm = create_llm_by_provider(
            provider=provider,
            model=model_name,
            backend_url=base_url or "",
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
            api_key=api_key,
            interface_type=interface_type,
            disable_thinking=True,
        )
        
        # 初始化各个阶段
        self.interpreter = TechnicalAnalysisInterpreter(self.llm)
        self.analyst = ComprehensiveAnalyst(self.llm)  # Stage 2
        # self.generator = StrategyGenerator(self.llm)   # Stage 3 - 待实现
    
    async def interpret_technical_analysis(
        self,
        technical_results: Dict
    ) -> AIReport:
        """
        Stage 1: 解读技术分析结果
        
        将技术分析结果转换为通俗易懂的自然语言报告。
        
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
        logger.info("开始 AI 解读技术分析结果...")
        return await self.interpreter.interpret(technical_results)
    
    async def comprehensive_analysis(
        self,
        technical_results: Dict,
        fundamental_data: Optional[Dict] = None,
        sentiment_data: Optional[Dict] = None,
        current_price: Optional[float] = None
    ) -> ComprehensiveAIReport:
        """
        Stage 2: 综合分析
        
        整合技术分析、基本面数据、情绪面数据，给出全面的投资建议。
        
        Args:
            technical_results: 技术分析结果（包含高级技术分析和基础指标）
            fundamental_data: 基本面数据（可选），包含市值、PE、PB等
            sentiment_data: 情绪面数据（可选），包含情绪评分、新闻摘要等
            current_price: 当前价格（可选）
        
        Returns:
            ComprehensiveAIReport: 综合分析报告
        """
        logger.info("开始 AI 综合分析...")
        return await self.analyst.analyze(
            technical_results=technical_results,
            fundamental_data=fundamental_data,
            sentiment_data=sentiment_data,
            current_price=current_price
        )
    
    # def generate_strategy(self, ...):
    #     """Stage 3: 生成策略（待实现）"""
    #     pass
