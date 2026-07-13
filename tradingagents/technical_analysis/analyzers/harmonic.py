"""
和谐交易形态分析器

使用 pyharmonics 识别和谐交易形态（Gartley、Butterfly、Bat、Crab 等）。

pyharmonics 工作原理：
- 提供三种形态类：XABCDPattern、ABCDPattern、ABCPattern
- 通过斐波那契比率识别形态
- 返回形态的关键点和完成度
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Any
from .base import BaseAnalyzer, AnalysisResult, AnalysisSignal

try:
    from pyharmonics import XABCDPattern, ABCDPattern, ABCPattern
    PYHARMONICS_AVAILABLE = True
except ImportError:
    PYHARMONICS_AVAILABLE = False


class HarmonicAnalyzer(BaseAnalyzer):
    """和谐交易形态分析器（使用 pyharmonics）"""
    
    def __init__(self, config: dict = None):
        super().__init__(config)
        
        # 配置选项
        self.min_confidence = config.get('min_confidence', 0.7) if config else 0.7  # 最小置信度阈值
        self.max_patterns = config.get('max_patterns', 3) if config else 3  # 最多返回的形态数量
        
        if not PYHARMONICS_AVAILABLE:
            raise ImportError(
                "pyharmonics 未安装。请运行：pip install pyharmonics"
            )
    
    def analyze(self, data: pd.DataFrame) -> AnalysisResult:
        """
        分析和谐交易形态
        
        Args:
            data: OHLCV数据
        
        Returns:
            AnalysisResult: 分析结果
        """
        if not self.validate_data(data):
            raise ValueError("数据格式不正确")
        
        signals = []
        key_levels = {
            'support_levels': [],
            'resistance_levels': []
        }
        
        try:
            # 准备数据：pyharmonics 需要 high, low, close 列
            df = data[['high', 'low', 'close']].copy()
            
            # 尝试识别 XABCD 形态
            try:
                xabcd = XABCDPattern(df)
                if hasattr(xabcd, 'patterns') and xabcd.patterns:
                    for pattern in xabcd.patterns[:5]:  # 最多取5个形态
                        signal = self._create_signal_from_pattern(pattern, 'XABCD', data)
                        if signal:
                            signals.append(signal)
            except Exception as e:
                pass  # 静默失败，继续尝试其他形态
            
            # 尝试识别 ABCD 形态
            try:
                abcd = ABCDPattern(df)
                if hasattr(abcd, 'patterns') and abcd.patterns:
                    for pattern in abcd.patterns[:5]:
                        signal = self._create_signal_from_pattern(pattern, 'ABCD', data)
                        if signal:
                            signals.append(signal)
            except Exception as e:
                pass
            
            # 尝试识别 ABC 形态
            try:
                abc = ABCPattern(df)
                if hasattr(abc, 'patterns') and abc.patterns:
                    for pattern in abc.patterns[:5]:
                        signal = self._create_signal_from_pattern(pattern, 'ABC', data)
                        if signal:
                            signals.append(signal)
            except Exception as e:
                pass
            
        except Exception as e:
            # 如果所有形态识别都失败，返回空结果
            pass
        
        # 生成摘要
        if signals:
            # 只保留高置信度的信号（strength > 70）
            high_confidence_signals = [s for s in signals if s.strength >= 70]
            
            if high_confidence_signals:
                signals = high_confidence_signals[:self.max_patterns]  # 限制数量
                summary = f"识别到 {len(signals)} 个高置信度和谐交易形态"
                confidence = min(0.95, 0.7 + len(signals) * 0.08)
            else:
                # 如果没有高置信度信号，返回空结果
                signals = []
                summary = "未识别到高置信度的和谐交易形态"
                confidence = 0.3
        else:
            summary = "未识别到和谐交易形态"
            confidence = 0.3
        
        return AnalysisResult(
            theory_type='harmonic',
            signals=signals,
            key_levels=key_levels,
            summary=summary,
            confidence=confidence,
            metadata={
                'pattern_count': len(signals)
            }
        )
    
    def _create_signal_from_pattern(
        self, 
        pattern: Any, 
        pattern_type: str,
        data: pd.DataFrame
    ) -> AnalysisSignal:
        """
        从形态对象创建信号
        
        Args:
            pattern: 形态对象
            pattern_type: 形态类型（XABCD/ABCD/ABC）
            data: 原始数据
        
        Returns:
            AnalysisSignal: 信号对象，如果创建失败返回 None
        """
        try:
            # 尝试获取形态信息
            pattern_name = getattr(pattern, 'name', pattern_type)
            
            # 判断信号类型（看涨/看跌）
            signal_type = 'buy'
            if hasattr(pattern, 'direction'):
                if pattern.direction in ['bearish', 'down', 'sell']:
                    signal_type = 'sell'
            
            # 获取形态完成度
            completion = getattr(pattern, 'completion', 0.8)
            
            # 获取最后一个点的位置
            last_price = data['close'].iloc[-1]
            
            # 提取形态关键点（用于图表标注）
            pattern_points = self._extract_pattern_points(pattern, pattern_type, data)
            
            # 🔥 统一日期格式为 YYYY-MM-DD
            date_obj = data.index[-1]
            if hasattr(date_obj, 'strftime'):
                timestamp = date_obj.strftime('%Y-%m-%d')
            else:
                timestamp = str(date_obj).split()[0] if hasattr(date_obj, '__str__') else None
            
            return AnalysisSignal(
                type=signal_type,
                strength=float(completion * 100),
                description=f"{pattern_name} 形态（{pattern_type}）",
                position=float(last_price),
                timestamp=timestamp,
                pattern_points=pattern_points
            )
        except Exception as e:
            return None
    
    def _extract_pattern_points(
        self,
        pattern: Any,
        pattern_type: str,
        data: pd.DataFrame
    ) -> List[Dict[str, Any]]:
        """
        提取形态关键点
        
        Args:
            pattern: 形态对象
            pattern_type: 形态类型（XABCD/ABCD/ABC）
            data: 原始数据
        
        Returns:
            形态关键点列表，格式：[{name: 'X', index: 0, price: 10.5}, ...]
        """
        points = []
        
        try:
            # 根据形态类型提取不同的点
            if pattern_type == 'XABCD':
                # XABCD 形态有 5 个点：X, A, B, C, D
                point_names = ['X', 'A', 'B', 'C', 'D']
                for point_name in point_names:
                    if hasattr(pattern, point_name.lower()):
                        point_data = getattr(pattern, point_name.lower())
                        if isinstance(point_data, dict):
                            points.append({
                                'name': point_name,
                                'index': int(point_data.get('index', 0)),
                                'price': float(point_data.get('price', 0))
                            })
                        elif hasattr(point_data, 'index') and hasattr(point_data, 'price'):
                            points.append({
                                'name': point_name,
                                'index': int(point_data.index),
                                'price': float(point_data.price)
                            })
            
            elif pattern_type == 'ABCD':
                # ABCD 形态有 4 个点：A, B, C, D
                point_names = ['A', 'B', 'C', 'D']
                for point_name in point_names:
                    if hasattr(pattern, point_name.lower()):
                        point_data = getattr(pattern, point_name.lower())
                        if isinstance(point_data, dict):
                            points.append({
                                'name': point_name,
                                'index': int(point_data.get('index', 0)),
                                'price': float(point_data.get('price', 0))
                            })
                        elif hasattr(point_data, 'index') and hasattr(point_data, 'price'):
                            points.append({
                                'name': point_name,
                                'index': int(point_data.index),
                                'price': float(point_data.price)
                            })
            
            elif pattern_type == 'ABC':
                # ABC 形态有 3 个点：A, B, C
                point_names = ['A', 'B', 'C']
                for point_name in point_names:
                    if hasattr(pattern, point_name.lower()):
                        point_data = getattr(pattern, point_name.lower())
                        if isinstance(point_data, dict):
                            points.append({
                                'name': point_name,
                                'index': int(point_data.get('index', 0)),
                                'price': float(point_data.get('price', 0))
                            })
                        elif hasattr(point_data, 'index') and hasattr(point_data, 'price'):
                            points.append({
                                'name': point_name,
                                'index': int(point_data.index),
                                'price': float(point_data.price)
                            })
            
            # 如果没有提取到点，尝试从 points 属性获取
            if not points and hasattr(pattern, 'points'):
                pattern_points = pattern.points
                if isinstance(pattern_points, list):
                    for i, point in enumerate(pattern_points):
                        if isinstance(point, dict):
                            points.append({
                                'name': point.get('name', f'P{i}'),
                                'index': int(point.get('index', 0)),
                                'price': float(point.get('price', 0))
                            })
        
        except Exception as e:
            # 提取失败，返回空列表
            pass
        
        return points
    
    def get_min_data_length(self) -> int:
        """返回最小数据长度要求"""
        return 100  # 和谐形态需要足够的数据来识别高低点
