"""
技术分析引擎

协调各个技术分析器，提供统一的分析接口。
"""

from typing import Dict, List, Optional
import pandas as pd
from .analyzers.base import BaseAnalyzer, AnalysisResult


class TechnicalAnalysisEngine:
    """技术分析引擎（协调器）"""
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化技术分析引擎
        
        Args:
            config: 配置参数，格式：
                {
                    'enabled_analyzers': ['candlestick', 'harmonic', ...],
                    'analyzer_configs': {
                        'candlestick': {...},
                        'harmonic': {...}
                    }
                }
        """
        self.config = config or {}
        self.analyzers: Dict[str, BaseAnalyzer] = {}
        
        # 初始化分析器
        self._init_analyzers()
    
    def _init_analyzers(self):
        """初始化所有启用的分析器"""
        enabled = self.config.get('enabled_analyzers', [])
        analyzer_configs = self.config.get('analyzer_configs', {})
        
        # 分析器映射（延迟导入，避免循环依赖）
        analyzer_classes = {}
        
        # 只导入已启用的分析器
        if 'candlestick' in enabled:
            try:
                from .analyzers.candlestick import CandlestickAnalyzer
                analyzer_classes['candlestick'] = CandlestickAnalyzer
            except ImportError:
                pass
        
        if 'harmonic' in enabled:
            try:
                from .analyzers.harmonic import HarmonicAnalyzer
                analyzer_classes['harmonic'] = HarmonicAnalyzer
            except ImportError:
                pass
        
        if 'fibonacci' in enabled:
            try:
                from .analyzers.fibonacci import FibonacciAnalyzer
                analyzer_classes['fibonacci'] = FibonacciAnalyzer
            except ImportError:
                pass
        
        if 'market_structure' in enabled:
            try:
                from .analyzers.market_structure import MarketStructureAnalyzer
                analyzer_classes['market_structure'] = MarketStructureAnalyzer
            except ImportError:
                pass
        
        if 'pattern' in enabled:
            try:
                from .analyzers.pattern import PatternAnalyzer
                analyzer_classes['pattern'] = PatternAnalyzer
            except ImportError:
                pass
        
        if 'volume_price' in enabled:
            try:
                from .analyzers.volume_price import VolumePriceAnalyzer
                analyzer_classes['volume_price'] = VolumePriceAnalyzer
            except ImportError:
                pass
        
        # 初始化分析器实例
        for analyzer_name in enabled:
            if analyzer_name in analyzer_classes:
                analyzer_config = analyzer_configs.get(analyzer_name, {})
                self.analyzers[analyzer_name] = analyzer_classes[analyzer_name](analyzer_config)
    
    def analyze(
        self,
        data: pd.DataFrame,
        analyzers: Optional[List[str]] = None,
        analyzer_configs: Optional[Dict] = None  # 🔥 添加分析器配置参数
    ) -> Dict[str, AnalysisResult]:
        """
        执行技术分析
        
        Args:
            data: OHLCV数据
            analyzers: 要使用的分析器列表，None表示使用所有启用的分析器
            analyzer_configs: 分析器配置参数，格式：{'volume_price': {'vwap_period': 20}}
        
        Returns:
            Dict[str, AnalysisResult]: 分析结果字典，key为分析器名称
        """
        results = {}
        
        # 确定要使用的分析器
        analyzers_to_use = analyzers or list(self.analyzers.keys())
        
        # 执行分析
        for analyzer_name in analyzers_to_use:
            if analyzer_name not in self.analyzers:
                continue
            
            try:
                analyzer = self.analyzers[analyzer_name]
                
                # 🔥 如果有配置参数，临时更新分析器的配置
                if analyzer_configs and analyzer_name in analyzer_configs:
                    # 保存原始配置
                    original_config = analyzer.config.copy()
                    # 更新配置字典
                    analyzer.config.update(analyzer_configs[analyzer_name])
                    
                    # 🔥 同时更新实例变量（重要！）
                    for key, value in analyzer_configs[analyzer_name].items():
                        if hasattr(analyzer, key):
                            setattr(analyzer, key, value)
                    
                    # 执行分析
                    result = analyzer.analyze(data)
                    
                    # 恢复原始配置字典
                    analyzer.config = original_config
                    
                    # 🔥 恢复原始实例变量
                    for key in analyzer_configs[analyzer_name].keys():
                        if hasattr(analyzer, key) and key in original_config:
                            setattr(analyzer, key, original_config[key])
                else:
                    # 使用默认配置执行分析
                    result = analyzer.analyze(data)
                
                results[analyzer_name] = result
            except Exception as e:
                # 某个分析器失败，记录错误但继续其他分析器
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"分析器 {analyzer_name} 执行失败: {e}")
                
                # 返回错误结果
                results[analyzer_name] = AnalysisResult(
                    theory_type=analyzer_name,
                    signals=[],
                    summary=f"分析失败: {str(e)}",
                    key_levels={},
                    metadata={'error': str(e)},
                    confidence=0.0
                )
        
        return results
    
    def get_available_analyzers(self) -> List[str]:
        """获取可用的分析器列表"""
        return list(self.analyzers.keys())
    
    def add_analyzer(self, name: str, analyzer: BaseAnalyzer):
        """
        动态添加分析器
        
        Args:
            name: 分析器名称
            analyzer: 分析器实例
        """
        self.analyzers[name] = analyzer
    
    def remove_analyzer(self, name: str):
        """
        移除分析器
        
        Args:
            name: 分析器名称
        """
        if name in self.analyzers:
            del self.analyzers[name]
