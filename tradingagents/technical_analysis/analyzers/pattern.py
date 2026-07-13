"""
形态识别分析器

识别经典的技术分析形态：头肩顶/底、双顶/底、三角形等。

⚠️ 测试中：此分析器正在开发和测试中，识别结果仅供参考。
算法参考：https://github.com/BennyThadikaran/stock-pattern
"""

from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np
from scipy.signal import find_peaks
from .base import BaseAnalyzer, AnalysisResult, AnalysisSignal


class PatternAnalyzer(BaseAnalyzer):
    """
    形态识别分析器
    
    ⚠️ 状态：测试中（BETA）
    
    参考算法：stock-pattern (https://github.com/BennyThadikaran/stock-pattern)
    """
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化形态识别分析器
        
        Args:
            config: 配置参数
                - min_pattern_bars: 形态最小K线数（默认30）
                - bars_left: 左侧确认K线数（默认6）
                - bars_right: 右侧确认K线数（默认6）
                - tolerance: 价格容差（默认0.015，即1.5%）
        """
        super().__init__(config)
        self.min_pattern_bars = config.get('min_pattern_bars', 30) if config else 30
        self.bars_left = config.get('bars_left', 6) if config else 6
        self.bars_right = config.get('bars_right', 6) if config else 6
        self.tolerance = config.get('tolerance', 0.015) if config else 0.015  # 降低到1.5%
    
    def analyze(self, data: pd.DataFrame) -> AnalysisResult:
        """
        识别技术形态
        
        Args:
            data: OHLCV数据
        
        Returns:
            AnalysisResult: 分析结果
        """
        signals = []
        key_levels = {}
        metadata = {}
        
        if len(data) < self.min_pattern_bars:
            return AnalysisResult(
                theory_type='pattern',
                signals=[],
                summary='数据不足，无法识别形态',
                key_levels={},
                metadata={'error': '数据不足'},
                confidence=0.0
            )
        
        # 1. 识别头肩顶/底
        hs_pattern = self._find_head_shoulders(data)
        if hs_pattern:
            metadata['head_shoulders'] = hs_pattern
            signals.append(self._create_pattern_signal(hs_pattern, data))
        
        # 2. 识别双顶/底
        double_pattern = self._find_double_top_bottom(data)
        if double_pattern:
            metadata['double_pattern'] = double_pattern
            signals.append(self._create_pattern_signal(double_pattern, data))
        
        # 3. 识别三角形
        triangle_pattern = self._find_triangle(data)
        if triangle_pattern:
            metadata['triangle'] = triangle_pattern
            signals.append(self._create_pattern_signal(triangle_pattern, data))
        
        # 4. 识别矩形（箱体）
        rectangle_pattern = self._find_rectangle(data)
        if rectangle_pattern:
            metadata['rectangle'] = rectangle_pattern
            # 🔥 修复：key_levels 必须是列表，不能是浮点数
            key_levels['rectangle_top'] = [rectangle_pattern['top']]
            key_levels['rectangle_bottom'] = [rectangle_pattern['bottom']]
        
        # 5. 生成摘要
        summary = self._generate_summary(metadata)
        
        # 6. 计算置信度
        confidence = self._calculate_confidence(signals, metadata)
        
        return AnalysisResult(
            theory_type='pattern',
            signals=signals,
            summary=summary,
            key_levels=key_levels,
            metadata=metadata,
            confidence=confidence
        )
    
    def _find_head_shoulders(self, data: pd.DataFrame) -> Optional[Dict]:
        """
        识别头肩顶/底形态
        
        Args:
            data: OHLCV数据
        
        Returns:
            Optional[Dict]: 形态信息
        """
        # 识别高点和低点
        high_prices = data['high'].values
        low_prices = data['low'].values
        
        # 头肩顶：寻找三个高点，中间的最高
        highs, _ = find_peaks(high_prices, distance=5)
        if len(highs) >= 3:
            # 检查最近的三个高点
            recent_highs = highs[-3:]
            h1, h2, h3 = high_prices[recent_highs]
            
            # 头肩顶条件：h2 > h1 且 h2 > h3，且 h1 和 h3 接近
            if h2 > h1 and h2 > h3 and abs(h1 - h3) / h1 < self.tolerance:
                # 找颈线（两个肩部之间的低点）
                neckline_idx = recent_highs[0] + np.argmin(low_prices[recent_highs[0]:recent_highs[2]])
                neckline = low_prices[neckline_idx]
                
                return {
                    'type': 'head_shoulders_top',
                    'left_shoulder': float(h1),
                    'head': float(h2),
                    'right_shoulder': float(h3),
                    'neckline': float(neckline),
                    'signal': '看跌',
                    'target': float(neckline - (h2 - neckline))  # 目标价位
                }
        
        # 头肩底：寻找三个低点，中间的最低
        lows, _ = find_peaks(-low_prices, distance=5)
        if len(lows) >= 3:
            recent_lows = lows[-3:]
            l1, l2, l3 = low_prices[recent_lows]
            
            # 头肩底条件：l2 < l1 且 l2 < l3，且 l1 和 l3 接近
            if l2 < l1 and l2 < l3 and abs(l1 - l3) / l1 < self.tolerance:
                # 找颈线
                neckline_idx = recent_lows[0] + np.argmax(high_prices[recent_lows[0]:recent_lows[2]])
                neckline = high_prices[neckline_idx]
                
                return {
                    'type': 'head_shoulders_bottom',
                    'left_shoulder': float(l1),
                    'head': float(l2),
                    'right_shoulder': float(l3),
                    'neckline': float(neckline),
                    'signal': '看涨',
                    'target': float(neckline + (neckline - l2))
                }
        
        return None
    
    def _find_double_top_bottom(self, data: pd.DataFrame) -> Optional[Dict]:
        """
        识别双顶/底形态（改进版）
        
        双顶识别条件：
        1. 两个高点价格接近（容差 < 2%）
        2. 两个高点必须是显著高点（高于前后至少10根K线）
        3. 两个高点之间有明显回调（至少回调5%）
        4. 第二个高点应该在上升趋势后期出现
        5. 两个高点之间间隔至少10根K线
        
        Args:
            data: OHLCV数据
        
        Returns:
            Optional[Dict]: 形态信息
        """
        high_prices = data['high'].values
        low_prices = data['low'].values
        close_prices = data['close'].values
        
        # 双顶：寻找两个接近的高点
        # 🔥 改进1：增加 prominence 参数，要求高点必须显著
        # prominence: 高点相对于周围的突出程度
        highs, properties = find_peaks(
            high_prices, 
            distance=10,  # 🔥 改进2：两个高点至少间隔10根K线
            prominence=high_prices.std() * 0.5  # 🔥 改进3：高点必须突出（至少0.5个标准差）
        )
        
        if len(highs) >= 2:
            # 🔥 改进4：不只看最近两个，而是找最高的两个
            # 获取所有高点的价格
            high_values = high_prices[highs]
            
            # 找出最高的两个高点
            if len(high_values) >= 2:
                # 按价格排序，取最高的两个
                sorted_indices = np.argsort(high_values)[-2:]
                top_two_indices = highs[sorted_indices]
                
                # 确保按时间顺序排列（第一个高点在前）
                if top_two_indices[0] > top_two_indices[1]:
                    top_two_indices = top_two_indices[::-1]
                
                h1_idx, h2_idx = top_two_indices
                h1, h2 = high_prices[h1_idx], high_prices[h2_idx]
                
                # 🔥 改进5：两个高点价格必须接近（容差 < 2%）
                if abs(h1 - h2) / h1 < self.tolerance:
                    # 🔥 改进6：找颈线（两个顶之间的最低点）
                    neckline_idx = h1_idx + np.argmin(low_prices[h1_idx:h2_idx])
                    neckline = low_prices[neckline_idx]
                    
                    # 🔥 改进7：检查回调幅度（至少回调5%）
                    pullback = (h1 - neckline) / h1
                    if pullback < 0.05:  # 回调不足5%，不算双顶
                        return None
                    
                    # 🔥 改进8：检查趋势（第一个高点之前应该是上升趋势）
                    # 计算第一个高点前20根K线的趋势
                    if h1_idx >= 20:
                        pre_trend = (close_prices[h1_idx] - close_prices[h1_idx - 20]) / close_prices[h1_idx - 20]
                        if pre_trend < 0:  # 如果之前是下降趋势，不算双顶
                            return None
                    
                    # 🔥 改进9：检查当前价格是否跌破颈线（确认信号）
                    current_price = close_prices[-1]
                    confirmed = current_price < neckline
                    
                    return {
                        'type': 'double_top',
                        'first_top': float(h1),
                        'second_top': float(h2),
                        'neckline': float(neckline),
                        'signal': '看跌',
                        'target': float(neckline - (h1 - neckline)),
                        'confirmed': confirmed,  # 🔥 新增：是否已确认
                        'pullback_pct': float(pullback * 100),  # 🔥 新增：回调幅度
                        # 添加索引信息（用于图表标注）
                        'first_top_index': int(h1_idx),
                        'second_top_index': int(h2_idx),
                        'neckline_index': int(neckline_idx)
                    }
        
        # 双底：寻找两个接近的低点（同样改进）
        lows, properties = find_peaks(
            -low_prices,  # 取负值来找低点
            distance=10,
            prominence=low_prices.std() * 0.5
        )
        
        if len(lows) >= 2:
            # 找出最低的两个低点
            low_values = low_prices[lows]
            
            if len(low_values) >= 2:
                # 按价格排序，取最低的两个
                sorted_indices = np.argsort(low_values)[:2]
                bottom_two_indices = lows[sorted_indices]
                
                # 确保按时间顺序排列
                if bottom_two_indices[0] > bottom_two_indices[1]:
                    bottom_two_indices = bottom_two_indices[::-1]
                
                l1_idx, l2_idx = bottom_two_indices
                l1, l2 = low_prices[l1_idx], low_prices[l2_idx]
                
                # 双底条件：两个低点接近
                if abs(l1 - l2) / l1 < self.tolerance:
                    # 找颈线
                    neckline_idx = l1_idx + np.argmax(high_prices[l1_idx:l2_idx])
                    neckline = high_prices[neckline_idx]
                    
                    # 检查反弹幅度（至少反弹5%）
                    bounce = (neckline - l1) / l1
                    if bounce < 0.05:
                        return None
                    
                    # 检查趋势（第一个低点之前应该是下降趋势）
                    if l1_idx >= 20:
                        pre_trend = (close_prices[l1_idx] - close_prices[l1_idx - 20]) / close_prices[l1_idx - 20]
                        if pre_trend > 0:  # 如果之前是上升趋势，不算双底
                            return None
                    
                    # 检查当前价格是否突破颈线
                    current_price = close_prices[-1]
                    confirmed = current_price > neckline
                    
                    return {
                        'type': 'double_bottom',
                        'first_bottom': float(l1),
                        'second_bottom': float(l2),
                        'neckline': float(neckline),
                        'signal': '看涨',
                        'target': float(neckline + (neckline - l1)),
                        'confirmed': confirmed,
                        'bounce_pct': float(bounce * 100),
                        # 添加索引信息（用于图表标注）
                        'first_bottom_index': int(l1_idx),
                        'second_bottom_index': int(l2_idx),
                        'neckline_index': int(neckline_idx)
                    }
        
        return None
    
    def _find_triangle(self, data: pd.DataFrame) -> Optional[Dict]:
        """
        识别三角形形态（上升、下降、对称）
        
        Args:
            data: OHLCV数据
        
        Returns:
            Optional[Dict]: 形态信息
        """
        if len(data) < 30:
            return None
        
        # 取最近30根K线
        recent_data = data.iloc[-30:]
        high_prices = recent_data['high'].values
        low_prices = recent_data['low'].values
        
        # 识别高点和低点
        highs, _ = find_peaks(high_prices, distance=3)
        lows, _ = find_peaks(-low_prices, distance=3)
        
        if len(highs) < 2 or len(lows) < 2:
            return None
        
        # 计算高点趋势线
        from scipy.stats import linregress
        x_highs = highs
        y_highs = high_prices[highs]
        slope_high, _, _, _, _ = linregress(x_highs, y_highs)
        
        # 计算低点趋势线
        x_lows = lows
        y_lows = low_prices[lows]
        slope_low, _, _, _, _ = linregress(x_lows, y_lows)
        
        # 判断三角形类型
        if slope_high < -0.01 and slope_low > 0.01:
            # 对称三角形：上边线下降，下边线上升
            return {
                'type': 'symmetrical_triangle',
                'signal': '中性',  # 需要突破方向确认
                'upper_slope': float(slope_high),
                'lower_slope': float(slope_low)
            }
        elif slope_high < -0.01 and abs(slope_low) < 0.01:
            # 下降三角形：上边线下降，下边线水平
            return {
                'type': 'descending_triangle',
                'signal': '看跌',
                'upper_slope': float(slope_high),
                'lower_slope': float(slope_low)
            }
        elif abs(slope_high) < 0.01 and slope_low > 0.01:
            # 上升三角形：上边线水平，下边线上升
            return {
                'type': 'ascending_triangle',
                'signal': '看涨',
                'upper_slope': float(slope_high),
                'lower_slope': float(slope_low)
            }
        
        return None
    
    def _find_rectangle(self, data: pd.DataFrame) -> Optional[Dict]:
        """
        识别矩形（箱体）形态
        
        Args:
            data: OHLCV数据
        
        Returns:
            Optional[Dict]: 形态信息
        """
        if len(data) < 20:
            return None
        
        # 取最近20根K线
        recent_data = data.iloc[-20:]
        high_prices = recent_data['high'].values
        low_prices = recent_data['low'].values
        
        # 计算高点和低点的标准差
        high_std = np.std(high_prices)
        low_std = np.std(low_prices)
        
        # 如果标准差很小，说明价格在箱体内震荡
        if high_std / np.mean(high_prices) < 0.02 and low_std / np.mean(low_prices) < 0.02:
            top = float(np.max(high_prices))
            bottom = float(np.min(low_prices))
            
            return {
                'type': 'rectangle',
                'top': top,
                'bottom': bottom,
                'signal': '中性',  # 需要突破方向确认
                'range': top - bottom
            }
        
        return None
    
    def _create_pattern_signal(self, pattern: Dict, data: pd.DataFrame) -> AnalysisSignal:
        """
        根据形态创建信号（带形态关键点）
        
        Args:
            pattern: 形态信息
            data: OHLCV数据
        
        Returns:
            AnalysisSignal: 信号
        """
        signal_type = pattern.get('signal', 'neutral')
        pattern_type = pattern.get('type', 'unknown')
        
        # 转换信号类型
        type_mapping = {
            'bullish': 'buy',
            'bearish': 'sell',
            'neutral': 'neutral'
        }
        signal_type = type_mapping.get(signal_type, 'neutral')
        
        # 信号强度（转换为 0-100）
        strength = 80 if signal_type in ['buy', 'sell'] else 50
        
        # 🔥 提取形态关键点（用于图表标注）
        pattern_points = self._extract_pattern_points(pattern, pattern_type, data)
        
        # 描述和解释
        pattern_info = {
            'head_shoulders_top': {
                'name': '头肩顶',
                'signal': '看跌',
                'explanation': '价格形成三个高点，中间最高（头部），两侧较低（肩部），是强烈的反转信号'
            },
            'head_shoulders_bottom': {
                'name': '头肩底',
                'signal': '看涨',
                'explanation': '价格形成三个低点，中间最低（头部），两侧较高（肩部），是强烈的反转信号'
            },
            'double_top': {
                'name': '双顶（M头）',
                'signal': '看跌',
                'explanation': '价格两次冲高但未能突破，形成两个相近的高点，预示上涨动能衰竭'
            },
            'double_bottom': {
                'name': '双底（W底）',
                'signal': '看涨',
                'explanation': '价格两次探底但未能跌破，形成两个相近的低点，预示下跌动能衰竭'
            },
            'ascending_triangle': {
                'name': '上升三角形',
                'signal': '看涨',
                'explanation': '价格高点持平，低点逐步抬高，买盘力量增强，通常向上突破'
            },
            'descending_triangle': {
                'name': '下降三角形',
                'signal': '看跌',
                'explanation': '价格低点持平，高点逐步降低，卖盘力量增强，通常向下突破'
            },
            'symmetrical_triangle': {
                'name': '对称三角形',
                'signal': '待突破',
                'explanation': '价格高点降低、低点抬高，多空力量均衡，等待方向选择'
            }
        }
        
        info = pattern_info.get(pattern_type, {
            'name': pattern_type,
            'signal': '未知',
            'explanation': '经典技术形态'
        })
        
        # 构建描述
        description = f"{info['name']}（{info['signal']}）- {info['explanation']}"
        
        # 目标价位
        target = pattern.get('target')
        if target:
            description += f" | 目标价位: {target:.2f}"
        
        # 🔥 统一日期格式为 YYYY-MM-DD
        date_obj = data.index[-1]
        if hasattr(date_obj, 'strftime'):
            timestamp = date_obj.strftime('%Y-%m-%d')
        else:
            timestamp = str(date_obj).split()[0]
        
        return AnalysisSignal(
            type=signal_type,
            strength=strength,
            description=description,
            position=data['close'].iloc[-1],
            timestamp=timestamp,
            pattern_points=pattern_points  # 🔥 添加形态关键点
        )
    
    def _extract_pattern_points(self, pattern: Dict, pattern_type: str, data: pd.DataFrame) -> List[Dict]:
        """
        提取形态关键点（用于图表标注）
        
        Args:
            pattern: 形态信息
            pattern_type: 形态类型
            data: OHLCV数据
        
        Returns:
            形态关键点列表，格式：[{name: '顶1', index: 0, price: 10.5}, ...]
        """
        points = []
        
        try:
            if pattern_type == 'double_top':
                # 双顶：标注两个顶部和颈线
                if 'first_top_index' in pattern and 'first_top' in pattern:
                    points.append({
                        'name': '顶1',
                        'index': int(pattern['first_top_index']),
                        'price': float(pattern['first_top'])
                    })
                if 'second_top_index' in pattern and 'second_top' in pattern:
                    points.append({
                        'name': '顶2',
                        'index': int(pattern['second_top_index']),
                        'price': float(pattern['second_top'])
                    })
                if 'neckline_index' in pattern and 'neckline' in pattern:
                    points.append({
                        'name': '颈线',
                        'index': int(pattern['neckline_index']),
                        'price': float(pattern['neckline'])
                    })
            
            elif pattern_type == 'double_bottom':
                # 双底：标注两个底部和颈线
                if 'first_bottom_index' in pattern and 'first_bottom' in pattern:
                    points.append({
                        'name': '底1',
                        'index': int(pattern['first_bottom_index']),
                        'price': float(pattern['first_bottom'])
                    })
                if 'second_bottom_index' in pattern and 'second_bottom' in pattern:
                    points.append({
                        'name': '底2',
                        'index': int(pattern['second_bottom_index']),
                        'price': float(pattern['second_bottom'])
                    })
                if 'neckline_index' in pattern and 'neckline' in pattern:
                    points.append({
                        'name': '颈线',
                        'index': int(pattern['neckline_index']),
                        'price': float(pattern['neckline'])
                    })
            
            elif pattern_type == 'rectangle':
                # 矩形：标注上下边界（使用最近的K线索引）
                last_index = len(data) - 1
                if 'top' in pattern:
                    points.append({
                        'name': '上边界',
                        'index': last_index,
                        'price': float(pattern['top'])
                    })
                if 'bottom' in pattern:
                    points.append({
                        'name': '下边界',
                        'index': last_index,
                        'price': float(pattern['bottom'])
                    })
            
            # TODO: 添加其他形态的关键点提取（头肩顶、三角形等）
            
        except Exception as e:
            # 如果提取失败，返回空列表（不影响主流程）
            pass
        
        return points
    
    def _generate_summary(self, metadata: Dict) -> str:
        """生成分析摘要"""
        # 🔥 形态类型中英文映射
        pattern_name_map = {
            'head_shoulders_top': '头肩顶',
            'head_shoulders_bottom': '头肩底',
            'head shoulders top': '头肩顶',
            'head shoulders bottom': '头肩底',
            'double_top': '双顶（M头）',
            'double_bottom': '双底（W底）',
            'double top': '双顶（M头）',
            'double bottom': '双底（W底）',
            'ascending_triangle': '上升三角形',
            'descending_triangle': '下降三角形',
            'symmetrical_triangle': '对称三角形',
            'ascending triangle': '上升三角形',
            'descending triangle': '下降三角形',
            'symmetrical triangle': '对称三角形',
            'rectangle': '矩形（箱体）'
        }
        
        parts = []
        
        if 'head_shoulders' in metadata:
            hs = metadata['head_shoulders']
            pattern_type = hs['type']
            # 先尝试直接映射，如果没有则替换下划线后再映射
            pattern_name = pattern_name_map.get(pattern_type)
            if not pattern_name:
                pattern_type_with_space = pattern_type.replace('_', ' ')
                pattern_name = pattern_name_map.get(pattern_type_with_space, pattern_type_with_space)
            parts.append(f"识别到{pattern_name}形态")
        
        if 'double_pattern' in metadata:
            dp = metadata['double_pattern']
            pattern_type = dp['type']
            pattern_name = pattern_name_map.get(pattern_type)
            if not pattern_name:
                pattern_type_with_space = pattern_type.replace('_', ' ')
                pattern_name = pattern_name_map.get(pattern_type_with_space, pattern_type_with_space)
            parts.append(f"识别到{pattern_name}形态")
        
        if 'triangle' in metadata:
            tri = metadata['triangle']
            pattern_type = tri['type']
            pattern_name = pattern_name_map.get(pattern_type)
            if not pattern_name:
                pattern_type_with_space = pattern_type.replace('_', ' ')
                pattern_name = pattern_name_map.get(pattern_type_with_space, pattern_type_with_space)
            parts.append(f"识别到{pattern_name}形态")
        
        if 'rectangle' in metadata:
            parts.append("识别到矩形（箱体）形态")
        
        if not parts:
            return "未识别到明显的技术形态"
        
        return '；'.join(parts)
    
    def _calculate_confidence(self, signals: List[AnalysisSignal], metadata: Dict) -> float:
        """
        计算置信度
        
        Args:
            signals: 信号列表
            metadata: 元数据
        
        Returns:
            float: 置信度（0-1）
        """
        if not signals:
            return 0.0
        
        # 基础置信度来自信号强度
        avg_strength = np.mean([s.strength for s in signals])
        
        # 识别到的形态越多，置信度越高
        num_patterns = len([k for k in metadata.keys() if k in ['head_shoulders', 'double_pattern', 'triangle', 'rectangle']])
        pattern_bonus = min(num_patterns * 0.1, 0.3)
        
        return min(avg_strength + pattern_bonus, 1.0)
