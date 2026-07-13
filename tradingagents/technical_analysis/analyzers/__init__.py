"""
技术分析器模块

包含各种技术分析理论的实现。
"""

from .base import BaseAnalyzer, AnalysisResult, AnalysisSignal

# 延迟导入分析器，避免在未安装依赖时报错
__all__ = [
    'BaseAnalyzer',
    'AnalysisResult',
    'AnalysisSignal',
]

# 可选导入
try:
    from .candlestick import CandlestickAnalyzer
    __all__.append('CandlestickAnalyzer')
except ImportError:
    pass

try:
    from .harmonic import HarmonicAnalyzer
    __all__.append('HarmonicAnalyzer')
except ImportError:
    pass

try:
    from .fibonacci import FibonacciAnalyzer
    __all__.append('FibonacciAnalyzer')
except ImportError:
    pass

try:
    from .market_structure import MarketStructureAnalyzer
    __all__.append('MarketStructureAnalyzer')
except ImportError:
    pass

try:
    from .pattern import PatternAnalyzer
    __all__.append('PatternAnalyzer')
except ImportError:
    pass

try:
    from .volume_price import VolumePriceAnalyzer
    __all__.append('VolumePriceAnalyzer')
except ImportError:
    pass
