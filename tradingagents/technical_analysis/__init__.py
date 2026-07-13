"""
技术分析框架

提供多种技术分析理论的实现：
- 日本蜡烛图技术（Candlestick Patterns）
- 和谐交易理论（Harmonic Patterns）
- 形态识别（Chart Patterns）
- 斐波那契分析（Fibonacci Analysis）
- 市场结构分析（Market Structure）
- 缠论（Chan Theory）- 可选

支持 AI 智能体解读技术分析结果。
"""

from .engine import TechnicalAnalysisEngine

__all__ = ['TechnicalAnalysisEngine']
