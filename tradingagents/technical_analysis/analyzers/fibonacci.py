"""
斐波那契分析器

计算斐波那契回调位和扩展位。
"""

import pandas as pd
import numpy as np
from typing import List, Tuple, Optional
from .base import BaseAnalyzer, AnalysisResult, AnalysisSignal


class FibonacciAnalyzer(BaseAnalyzer):
    """斐波那契分析器"""
    
    # 斐波那契回调比率
    RETRACEMENT_LEVELS = [0.236, 0.382, 0.5, 0.618, 0.786]
    
    # 斐波那契扩展比率
    EXTENSION_LEVELS = [1.272, 1.618, 2.618]
    
    def __init__(self, config: dict = None):
        super().__init__(config)
        self.lookback_period = config.get('lookback_period', 50) if config else 50
    
    def analyze(self, data: pd.DataFrame) -> AnalysisResult:
        """
        分析斐波那契回调和扩展
        
        Args:
            data: OHLCV数据
        
        Returns:
            AnalysisResult: 分析结果
        """
        if not self.validate_data(data):
            raise ValueError("数据格式不正确")
        
        if len(data) < self.get_min_data_length():
            raise ValueError(f"数据长度不足，至少需要{self.get_min_data_length()}条")
        
        signals = []
        key_levels = {'retracement_levels': [], 'extension_levels': []}
        
        # 只分析最近的数据
        recent_data = data.tail(self.lookback_period)
        
        # 找到最近的波段高点和低点
        swing_high, swing_low, swing_high_idx, swing_low_idx = self._find_swing_points(recent_data)
        
        if swing_high is None or swing_low is None:
            return AnalysisResult(
                theory_type='fibonacci',
                signals=[],
                summary="未找到明显的波段高低点",
                key_levels={},
                metadata={},
                confidence=0.0
            )
        
        # 🔥 判断趋势方向（高点在前还是低点在前）
        is_uptrend = swing_low_idx < swing_high_idx  # 低点在前，高点在后 = 上涨趋势
        
        # 计算回调位和扩展位
        retracement_levels = self._calculate_retracement(swing_high, swing_low)
        extension_levels = self._calculate_extension(swing_high, swing_low)
        
        # 🔥 计算比率映射（用于前端显示标签）
        retracement_ratios = {level: ratio for level, ratio in zip(retracement_levels, self.RETRACEMENT_LEVELS)}
        extension_ratios = {level: ratio for level, ratio in zip(extension_levels, self.EXTENSION_LEVELS)}
        
        key_levels['retracement_levels'] = retracement_levels
        key_levels['extension_levels'] = extension_levels
        
        # 获取当前价格
        current_price = float(data.iloc[-1]['close'])
        
        # 分析当前价格位置
        price_analysis = self._analyze_price_position(
            current_price,
            swing_high,
            swing_low,
            retracement_levels,
            extension_levels,
            retracement_ratios
        )
        
        # 生成信号
        if price_analysis['near_level']:
            # 🔥 统一日期格式为 YYYY-MM-DD
            date_obj = data.iloc[-1]['date']
            if hasattr(date_obj, 'strftime'):
                timestamp = date_obj.strftime('%Y-%m-%d')
            else:
                timestamp = str(date_obj).split()[0]
            
            signals.append(AnalysisSignal(
                type='neutral',
                strength=70,
                description=f"当前价格接近{price_analysis['level_name']}",
                position=current_price,
                timestamp=timestamp
            ))
        
        # 生成摘要
        summary = self._generate_summary(
            current_price,
            swing_high,
            swing_low,
            price_analysis,
            is_uptrend
        )
        
        # 计算置信度
        confidence = 0.7 if price_analysis['near_level'] else 0.5
        
        # 🔥 获取波段高低点的日期（使用 .loc 而不是 .iloc）
        try:
            swing_high_date_obj = recent_data.loc[swing_high_idx, 'date']
            swing_low_date_obj = recent_data.loc[swing_low_idx, 'date']
            
            # 格式化日期
            if hasattr(swing_high_date_obj, 'strftime'):
                swing_high_date = swing_high_date_obj.strftime('%Y-%m-%d')
            else:
                swing_high_date = str(swing_high_date_obj).split()[0]
            
            if hasattr(swing_low_date_obj, 'strftime'):
                swing_low_date = swing_low_date_obj.strftime('%Y-%m-%d')
            else:
                swing_low_date = str(swing_low_date_obj).split()[0]
        except Exception as e:
            # 如果获取日期失败，使用空字符串
            import logging
            logger = logging.getLogger(__name__)
            logger.warning(f"获取波段日期失败: {e}")
            swing_high_date = ""
            swing_low_date = ""
        
        return AnalysisResult(
            theory_type='fibonacci',
            signals=signals,
            summary=summary,
            key_levels=key_levels,
            metadata={
                'swing_high': float(swing_high),
                'swing_low': float(swing_low),
                'swing_high_date': swing_high_date,
                'swing_low_date': swing_low_date,
                'current_price': float(current_price),
                'lookback_period': self.lookback_period,
                'is_uptrend': is_uptrend,
                # 🔥 比率映射（用于前端显示标签）
                'retracement_ratios': {str(k): v for k, v in retracement_ratios.items()},
                'extension_ratios': {str(k): v for k, v in extension_ratios.items()}
            },
            confidence=confidence
        )
    
    def _find_swing_points(
        self,
        data: pd.DataFrame
    ) -> Tuple[Optional[float], Optional[float], Optional[int], Optional[int]]:
        """
        找到波段高点和低点
        
        Returns:
            (swing_high, swing_low, high_idx, low_idx)
        """
        try:
            # 找到最高点和最低点
            high_idx = data['high'].idxmax()
            low_idx = data['low'].idxmin()
            
            swing_high = float(data.loc[high_idx, 'high'])
            swing_low = float(data.loc[low_idx, 'low'])
            
            return swing_high, swing_low, high_idx, low_idx
        except Exception:
            return None, None, None, None
    
    def _calculate_retracement(
        self,
        swing_high: float,
        swing_low: float
    ) -> List[float]:
        """计算斐波那契回调位"""
        diff = swing_high - swing_low
        levels = []
        
        for ratio in self.RETRACEMENT_LEVELS:
            level = swing_high - (diff * ratio)
            levels.append(round(level, 2))
        
        return sorted(levels, reverse=True)
    
    def _calculate_extension(
        self,
        swing_high: float,
        swing_low: float
    ) -> List[float]:
        """计算斐波那契扩展位"""
        diff = swing_high - swing_low
        levels = []
        
        for ratio in self.EXTENSION_LEVELS:
            level = swing_high + (diff * (ratio - 1))
            levels.append(round(level, 2))
        
        return sorted(levels)
    
    def _analyze_price_position(
        self,
        current_price: float,
        swing_high: float,
        swing_low: float,
        retracement_levels: List[float],
        extension_levels: List[float],
        retracement_ratios: dict
    ) -> dict:
        """分析当前价格位置"""
        # 定义"接近"的阈值（价格波动的1%）
        threshold = (swing_high - swing_low) * 0.01
        
        # 检查是否接近回调位
        for level in retracement_levels:
            if abs(current_price - level) < threshold:
                ratio = retracement_ratios.get(level, 0)
                return {
                    'near_level': True,
                    'level_type': 'retracement',
                    'level_value': level,
                    'level_name': f"{ratio:.3f}回调位 ({level:.2f})"
                }
        
        # 检查是否接近扩展位
        for level in extension_levels:
            if abs(current_price - level) < threshold:
                # 扩展位的比率需要从 EXTENSION_LEVELS 中查找
                idx = extension_levels.index(level)
                if idx < len(self.EXTENSION_LEVELS):
                    ratio = self.EXTENSION_LEVELS[idx]
                    return {
                        'near_level': True,
                        'level_type': 'extension',
                        'level_value': level,
                        'level_name': f"{ratio:.3f}扩展位 ({level:.2f})"
                    }
        
        return {
            'near_level': False,
            'level_type': None,
            'level_value': None,
            'level_name': None
        }
    
    def _generate_summary(
        self,
        current_price: float,
        swing_high: float,
        swing_low: float,
        price_analysis: dict,
        is_uptrend: bool
    ) -> str:
        """生成分析摘要"""
        trend_text = "上涨趋势" if is_uptrend else "下跌趋势"
        
        if price_analysis['near_level']:
            return f"当前处于{trend_text}，价格接近{price_analysis['level_name']}"
        else:
            # 判断价格在哪个区间
            if current_price > swing_high:
                return f"当前处于{trend_text}，价格已突破波段高点 ({swing_high:.2f})，可能继续上涨"
            elif current_price < swing_low:
                return f"当前处于{trend_text}，价格已跌破波段低点 ({swing_low:.2f})，可能继续下跌"
            else:
                # 计算价格在波段中的位置
                position = (current_price - swing_low) / (swing_high - swing_low)
                if position > 0.618:
                    return f"当前处于{trend_text}，价格位于波段上方，接近高点区域"
                elif position < 0.382:
                    return f"当前处于{trend_text}，价格位于波段下方，接近低点区域"
                else:
                    return f"当前处于{trend_text}，价格位于波段中部"
    
    def get_min_data_length(self) -> int:
        return 30  # 至少需要30条数据来识别波段
