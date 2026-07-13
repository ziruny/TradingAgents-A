"""
市场结构分析器

使用 scipy 识别局部极值，分析市场结构（高点、低点、趋势线、支撑阻力位）。

重构版本：符合专业交易员逻辑的支撑阻力位识别算法
"""

from typing import Dict, List, Optional, Tuple
import pandas as pd
import numpy as np
from scipy.signal import find_peaks, argrelextrema
from scipy.stats import linregress
from .base import BaseAnalyzer, AnalysisResult, AnalysisSignal


class MarketStructureAnalyzer(BaseAnalyzer):
    """市场结构分析器"""
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化市场结构分析器
        
        Args:
            config: 配置参数
                - peak_distance: 峰值最小距离（默认5）
                - peak_prominence: 峰值显著性（默认0.02，即2%）
                - support_resistance_tolerance: 支撑阻力位容差（默认0.01，即1%）
                - min_test_count: 最小测试次数（默认3）
                - breakthrough_threshold: 突破阈值（默认0.03，即3%）
                - recency_days: 时效性天数（默认30天）
                - max_age_days: 最大有效期（默认90天）
                - volume_threshold: 成交量放大阈值（默认2倍）
                - max_support_count: 最大支撑位数量（默认5）
                - max_resistance_count: 最大阻力位数量（默认5）
                - stage_period_days: 阶段性极值周期（默认60天）
        """
        super().__init__(config)
        self.peak_distance = config.get('peak_distance', 5) if config else 5
        self.peak_prominence = config.get('peak_prominence', 0.02) if config else 0.02
        self.sr_tolerance = config.get('support_resistance_tolerance', 0.01) if config else 0.01
        
        # 新增配置参数
        self.min_test_count = config.get('min_test_count', 3) if config else 3
        self.breakthrough_threshold = config.get('breakthrough_threshold', 0.03) if config else 0.03
        self.recency_days = config.get('recency_days', 30) if config else 30
        self.max_age_days = config.get('max_age_days', 90) if config else 90
        self.volume_threshold = config.get('volume_threshold', 2.0) if config else 2.0
        self.max_support_count = config.get('max_support_count', 5) if config else 5
        self.max_resistance_count = config.get('max_resistance_count', 5) if config else 5
        self.stage_period_days = config.get('stage_period_days', 60) if config else 60
    
    def analyze(self, data: pd.DataFrame) -> AnalysisResult:
        """
        分析市场结构
        
        Args:
            data: OHLCV数据
        
        Returns:
            AnalysisResult: 分析结果
        """
        signals = []
        key_levels = {}
        metadata = {}
        
        # 1. 识别高点和低点
        highs, lows = self._find_swing_points(data)
        metadata['swing_highs'] = highs.tolist()
        metadata['swing_lows'] = lows.tolist()
        
        # 2. 识别趋势
        trend, trend_strength = self._identify_trend(data, highs, lows)
        metadata['trend'] = trend
        metadata['trend_strength'] = trend_strength
        
        # 3. 计算趋势线
        if len(highs) >= 2 and len(lows) >= 2:
            upper_trendline = self._calculate_trendline(data, highs, 'high')
            lower_trendline = self._calculate_trendline(data, lows, 'low')
            
            # 将趋势线信息存储在 metadata 中（因为 key_levels 只接受列表）
            if upper_trendline:
                metadata['upper_trendline'] = upper_trendline
            if lower_trendline:
                metadata['lower_trendline'] = lower_trendline
        
        # 4. 识别支撑阻力位（重构版）
        support_levels, resistance_levels = self._find_support_resistance(data, highs, lows)
        key_levels['support_levels'] = support_levels
        key_levels['resistance_levels'] = resistance_levels
        
        # 5. 生成信号
        current_price = float(data['close'].iloc[-1])
        
        # 🔍 调试日志
        import logging
        logger = logging.getLogger(__name__)
        logger.info(f"📊 [市场结构] 当前价格: {current_price:.2f}")
        logger.info(f"📊 [市场结构] 支撑位: {support_levels}")
        logger.info(f"📊 [市场结构] 阻力位: {resistance_levels}")
        
        # 🔥 统一日期格式为 YYYY-MM-DD
        date_obj = data.index[-1]
        if hasattr(date_obj, 'strftime'):
            timestamp = date_obj.strftime('%Y-%m-%d')
        else:
            timestamp = str(date_obj).split()[0]
        
        # 趋势信号
        if trend == 'uptrend' and trend_strength > 0.7:
            signals.append(AnalysisSignal(
                type='buy',
                strength=trend_strength * 100,  # 转换为 0-100
                description=f'强势上升趋势（强度: {trend_strength:.2f}）',
                position=current_price,
                timestamp=timestamp
            ))
        elif trend == 'downtrend' and trend_strength > 0.7:
            signals.append(AnalysisSignal(
                type='sell',
                strength=trend_strength * 100,  # 转换为 0-100
                description=f'强势下降趋势（强度: {trend_strength:.2f}）',
                position=current_price,
                timestamp=timestamp
            ))
        
        # 支撑阻力位信号
        for level in support_levels:
            if abs(current_price - level) / current_price < 0.02:  # 价格接近支撑位（2%以内）
                signals.append(AnalysisSignal(
                    type='buy',
                    strength=70,
                    description=f'价格接近支撑位 {level:.2f}',
                    position=level,
                    timestamp=timestamp
                ))
        
        for level in resistance_levels:
            if abs(current_price - level) / current_price < 0.02:  # 价格接近阻力位（2%以内）
                signals.append(AnalysisSignal(
                    type='sell',
                    strength=70,
                    description=f'价格接近阻力位 {level:.2f}',
                    position=level,
                    timestamp=timestamp
                ))
        
        # 6. 生成摘要
        summary = self._generate_summary(trend, trend_strength, support_levels, resistance_levels, current_price)
        
        # 7. 计算置信度
        confidence = self._calculate_confidence(trend_strength, len(support_levels), len(resistance_levels))
        
        return AnalysisResult(
            theory_type='market_structure',
            signals=signals,
            summary=summary,
            key_levels=key_levels,
            metadata=metadata,
            confidence=confidence
        )
    
    def _find_swing_points(self, data: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """
        识别摆动高点和低点
        
        Args:
            data: OHLCV数据
        
        Returns:
            Tuple[np.ndarray, np.ndarray]: (高点索引, 低点索引)
        """
        high_prices = data['high'].values
        low_prices = data['low'].values
        
        # 计算显著性阈值（基于价格的百分比）
        prominence_high = np.mean(high_prices) * self.peak_prominence
        prominence_low = np.mean(low_prices) * self.peak_prominence
        
        # 识别高点
        highs, _ = find_peaks(
            high_prices,
            distance=self.peak_distance,
            prominence=prominence_high
        )
        
        # 识别低点（反转数据）
        lows, _ = find_peaks(
            -low_prices,
            distance=self.peak_distance,
            prominence=prominence_low
        )
        
        return highs, lows
    
    def _identify_trend(
        self,
        data: pd.DataFrame,
        highs: np.ndarray,
        lows: np.ndarray
    ) -> Tuple[str, float]:
        """
        识别趋势
        
        Args:
            data: OHLCV数据
            highs: 高点索引
            lows: 低点索引
        
        Returns:
            Tuple[str, float]: (趋势类型, 趋势强度)
        """
        if len(data) < 20:
            return 'neutral', 0.0
        
        # 使用收盘价计算趋势
        close_prices = data['close'].values
        x = np.arange(len(close_prices))
        
        # 线性回归
        slope, intercept, r_value, _, _ = linregress(x, close_prices)
        
        # 计算趋势强度（R²值）
        trend_strength = abs(r_value)
        
        # 判断趋势方向
        if slope > 0 and r_value > 0.5:
            trend = 'uptrend'
        elif slope < 0 and r_value > 0.5:
            trend = 'downtrend'
        else:
            trend = 'neutral'
        
        return trend, trend_strength
    
    def _calculate_trendline(
        self,
        data: pd.DataFrame,
        points: np.ndarray,
        price_type: str
    ) -> Optional[Dict]:
        """
        计算趋势线
        
        Args:
            data: OHLCV数据
            points: 关键点索引
            price_type: 价格类型（'high' 或 'low'）
        
        Returns:
            Optional[Dict]: 趋势线参数 {'slope': float, 'intercept': float}
        """
        if len(points) < 2:
            return None
        
        # 取最近的点
        recent_points = points[-min(5, len(points)):]
        
        x = recent_points
        y = data[price_type].iloc[recent_points].values
        
        # 线性回归
        slope, intercept, r_value, _, _ = linregress(x, y)
        
        # 只返回有效的趋势线（R² > 0.5）
        if abs(r_value) > 0.5:
            return {
                'slope': float(slope),
                'intercept': float(intercept),
                'r_squared': float(r_value ** 2)
            }
        
        return None
    
    def _find_support_resistance(
        self,
        data: pd.DataFrame,
        highs: np.ndarray,
        lows: np.ndarray
    ) -> Tuple[List[float], List[float]]:
        """
        识别关键支撑阻力位（重构版）
        
        符合专业交易员逻辑的策略：
        1. 历史极值（全局最高点/最低点）
        2. 阶段性极值（近期重要转折点）
        3. 多次测试的价格水平（至少3次触及但未突破）
        4. 心理价位（整数关口）
        5. 有效性验证（检查是否被突破、时效性）
        6. 成交量确认（重要价格水平伴随大成交量）
        7. 重要性评分和排序（只保留最重要的5个支撑位和5个阻力位）
        
        Args:
            data: OHLCV数据
            highs: 高点索引
            lows: 低点索引
        
        Returns:
            Tuple[List[float], List[float]]: (支撑位列表, 阻力位列表)
        """
        import logging
        logger = logging.getLogger(__name__)
        
        current_price = float(data['close'].iloc[-1])
        logger.info(f"📊 [市场结构] 当前价格: {current_price:.2f}")
        
        # 收集所有候选价格水平
        candidate_levels = []
        
        # 任务 5.2.3.1: 识别历史极值
        historical_levels = self._identify_historical_extremes(data)
        candidate_levels.extend(historical_levels)
        logger.info("📊 [市场结构] 历史极值: " + ", ".join([f"{l['price']:.2f}" for l in historical_levels]))
        
        # 任务 5.2.3.2: 识别阶段性极值
        stage_levels = self._identify_stage_extremes(data)
        candidate_levels.extend(stage_levels)
        logger.info("📊 [市场结构] 阶段性极值: " + ", ".join([f"{l['price']:.2f}" for l in stage_levels]))
        
        # 任务 5.2.3.3: 识别多次测试的价格水平
        tested_levels = self._identify_tested_levels(data, highs, lows)
        candidate_levels.extend(tested_levels)
        logger.info("📊 [市场结构] 多次测试的价格: " + ", ".join([f"{l['price']:.2f}" for l in tested_levels]))
        
        # 任务 5.2.3.4: 识别心理价位
        psychological_levels = self._identify_psychological_levels(current_price, candidate_levels)
        candidate_levels.extend(psychological_levels)
        logger.info("📊 [市场结构] 心理价位: " + ", ".join([f"{l['price']:.2f}" for l in psychological_levels]))
        
        # 任务 5.2.3.5: 有效性验证
        valid_levels = self._validate_levels(data, candidate_levels)
        logger.info(f"📊 [市场结构] 有效价格水平: {len(valid_levels)}/{len(candidate_levels)}")
        
        # 任务 5.2.3.6: 成交量确认
        volume_confirmed_levels = self._confirm_with_volume(data, valid_levels)
        logger.info(f"📊 [市场结构] 成交量确认: {len(volume_confirmed_levels)}/{len(valid_levels)}")
        
        # 任务 5.2.3.7: 重要性评分和排序
        scored_levels = self._score_and_rank_levels(data, volume_confirmed_levels, current_price)
        
        # 根据当前价格分类
        support_candidates = [l for l in scored_levels if l['price'] < current_price]
        resistance_candidates = [l for l in scored_levels if l['price'] > current_price]
        
        # 任务 5.2.3.8: 限制显示数量
        support_levels = self._limit_levels(support_candidates, self.max_support_count, reverse=True)
        resistance_levels = self._limit_levels(resistance_candidates, self.max_resistance_count, reverse=False)
        
        logger.info(f"📊 [市场结构] 最终支撑位: {support_levels}")
        logger.info(f"📊 [市场结构] 最终阻力位: {resistance_levels}")
        
        return support_levels, resistance_levels
    
    def _identify_historical_extremes(self, data: pd.DataFrame) -> List[Dict]:
        """
        任务 5.2.3.1: 识别历史极值（全局最高点/最低点）
        
        Args:
            data: OHLCV数据
        
        Returns:
            List[Dict]: 价格水平列表，每个包含 price, type, reason, base_score
        """
        levels = []
        
        # 全局最高点
        historical_high = float(data['high'].max())
        levels.append({
            'price': historical_high,
            'type': 'resistance',
            'reason': '历史最高点',
            'base_score': 100,  # 历史极值最高分
            'test_count': 1,
            'last_test_days_ago': 0,
            'volume_confirmed': False
        })
        
        # 全局最低点
        historical_low = float(data['low'].min())
        levels.append({
            'price': historical_low,
            'type': 'support',
            'reason': '历史最低点',
            'base_score': 100,
            'test_count': 1,
            'last_test_days_ago': 0,
            'volume_confirmed': False
        })
        
        return levels
    
    def _identify_stage_extremes(self, data: pd.DataFrame) -> List[Dict]:
        """
        任务 5.2.3.2: 识别阶段性极值（近期重要转折点）
        
        Args:
            data: OHLCV数据
        
        Returns:
            List[Dict]: 价格水平列表
        """
        levels = []
        
        # 近期数据（默认60天）
        recent_data = data.tail(self.stage_period_days)
        
        if len(recent_data) == 0:
            return levels
        
        # 阶段性最高点
        stage_high = float(recent_data['high'].max())
        levels.append({
            'price': stage_high,
            'type': 'resistance',
            'reason': f'近{self.stage_period_days}天最高点',
            'base_score': 80,  # 阶段性极值次高分
            'test_count': 1,
            'last_test_days_ago': 0,
            'volume_confirmed': False
        })
        
        # 阶段性最低点
        stage_low = float(recent_data['low'].min())
        levels.append({
            'price': stage_low,
            'type': 'support',
            'reason': f'近{self.stage_period_days}天最低点',
            'base_score': 80,
            'test_count': 1,
            'last_test_days_ago': 0,
            'volume_confirmed': False
        })
        
        return levels
    
    def _identify_tested_levels(
        self,
        data: pd.DataFrame,
        highs: np.ndarray,
        lows: np.ndarray
    ) -> List[Dict]:
        """
        任务 5.2.3.3: 识别多次测试的价格水平（至少3次触及但未突破）
        
        Args:
            data: OHLCV数据
            highs: 高点索引
            lows: 低点索引
        
        Returns:
            List[Dict]: 价格水平列表
        """
        levels = []
        
        # 收集高点和低点价格
        high_prices = data['high'].iloc[highs].values if len(highs) > 0 else np.array([])
        low_prices = data['low'].iloc[lows].values if len(lows) > 0 else np.array([])
        
        # 聚类高点（阻力位）
        if len(high_prices) > 0:
            clustered_highs = self._cluster_and_count_tests(high_prices, data, highs, 'high')
            for cluster in clustered_highs:
                if cluster['test_count'] >= self.min_test_count:
                    levels.append({
                        'price': cluster['price'],
                        'type': 'resistance',
                        'reason': f'被测试{cluster["test_count"]}次的阻力位',
                        'base_score': 60 + min(cluster['test_count'] * 5, 20),  # 测试次数越多分数越高
                        'test_count': cluster['test_count'],
                        'last_test_days_ago': cluster['last_test_days_ago'],
                        'volume_confirmed': False
                    })
        
        # 聚类低点（支撑位）
        if len(low_prices) > 0:
            clustered_lows = self._cluster_and_count_tests(low_prices, data, lows, 'low')
            for cluster in clustered_lows:
                if cluster['test_count'] >= self.min_test_count:
                    levels.append({
                        'price': cluster['price'],
                        'type': 'support',
                        'reason': f'被测试{cluster["test_count"]}次的支撑位',
                        'base_score': 60 + min(cluster['test_count'] * 5, 20),
                        'test_count': cluster['test_count'],
                        'last_test_days_ago': cluster['last_test_days_ago'],
                        'volume_confirmed': False
                    })
        
        return levels
    
    def _cluster_and_count_tests(
        self,
        prices: np.ndarray,
        data: pd.DataFrame,
        indices: np.ndarray,
        price_type: str
    ) -> List[Dict]:
        """
        聚类价格并统计测试次数
        
        Args:
            prices: 价格数组
            data: OHLCV数据
            indices: 价格对应的索引
            price_type: 'high' 或 'low'
        
        Returns:
            List[Dict]: 聚类结果，包含 price, test_count, last_test_days_ago
        """
        if len(prices) == 0:
            return []
        
        # 排序价格和索引
        sorted_idx = np.argsort(prices)
        sorted_prices = prices[sorted_idx]
        sorted_indices = indices[sorted_idx]
        
        # 聚类
        clusters = []
        current_cluster_prices = [sorted_prices[0]]
        current_cluster_indices = [sorted_indices[0]]
        
        for i in range(1, len(sorted_prices)):
            price = sorted_prices[i]
            idx = sorted_indices[i]
            
            # 如果价格在容差范围内，加入当前聚类
            if abs(price - current_cluster_prices[-1]) / current_cluster_prices[-1] < self.sr_tolerance:
                current_cluster_prices.append(price)
                current_cluster_indices.append(idx)
            else:
                # 保存当前聚类
                if len(current_cluster_prices) >= self.min_test_count:
                    avg_price = np.mean(current_cluster_prices)
                    last_idx = max(current_cluster_indices)
                    last_test_days_ago = len(data) - last_idx - 1
                    
                    clusters.append({
                        'price': float(avg_price),
                        'test_count': len(current_cluster_prices),
                        'last_test_days_ago': int(last_test_days_ago)
                    })
                
                # 开始新聚类
                current_cluster_prices = [price]
                current_cluster_indices = [idx]
        
        # 处理最后一个聚类
        if len(current_cluster_prices) >= self.min_test_count:
            avg_price = np.mean(current_cluster_prices)
            last_idx = max(current_cluster_indices)
            last_test_days_ago = len(data) - last_idx - 1
            
            clusters.append({
                'price': float(avg_price),
                'test_count': len(current_cluster_prices),
                'last_test_days_ago': int(last_test_days_ago)
            })
        
        return clusters
    
    def _identify_psychological_levels(
        self,
        current_price: float,
        existing_levels: List[Dict]
    ) -> List[Dict]:
        """
        任务 5.2.3.4: 识别心理价位（整数关口）
        
        Args:
            current_price: 当前价格
            existing_levels: 已识别的价格水平
        
        Returns:
            List[Dict]: 心理价位列表
        """
        levels = []
        existing_prices = {l['price'] for l in existing_levels}
        
        # 根据价格范围确定心理价位间隔
        if current_price < 10:
            # 10元以下：整数价位（5元、10元）
            intervals = [5, 10]
        elif current_price < 50:
            # 10-50元：5元的倍数（15元、20元、25元等）
            intervals = list(range(10, 55, 5))
        elif current_price < 100:
            # 50-100元：10元的倍数（60元、70元、80元等）
            intervals = list(range(50, 110, 10))
        else:
            # 100元以上：20元的倍数（120元、140元、160元等）
            intervals = list(range(100, int(current_price * 1.5), 20))
        
        # 找到当前价格附近的心理价位
        for price in intervals:
            # 跳过与现有价格水平重合的（容差范围内）
            is_duplicate = any(
                abs(price - existing_price) / existing_price < self.sr_tolerance * 2
                for existing_price in existing_prices
            )
            
            if not is_duplicate:
                # 判断是支撑还是阻力
                level_type = 'support' if price < current_price else 'resistance'
                
                levels.append({
                    'price': float(price),
                    'type': level_type,
                    'reason': f'心理价位（整数关口）',
                    'base_score': 50,  # 心理价位中等分数
                    'test_count': 0,
                    'last_test_days_ago': 0,
                    'volume_confirmed': False,
                    'is_psychological': True
                })
        
        return levels
    
    def _validate_levels(
        self,
        data: pd.DataFrame,
        candidate_levels: List[Dict]
    ) -> List[Dict]:
        """
        任务 5.2.3.5: 有效性验证（检查是否被突破、时效性）
        
        Args:
            data: OHLCV数据
            candidate_levels: 候选价格水平
        
        Returns:
            List[Dict]: 有效的价格水平
        """
        valid_levels = []
        
        for level in candidate_levels:
            price = level['price']
            level_type = level['type']
            
            # 检查是否被突破
            is_broken = self._check_breakthrough(data, price, level_type)
            
            # 检查时效性
            is_recent = level.get('last_test_days_ago', 0) <= self.max_age_days
            
            # 如果被突破，检查是否发生了角色转换（支撑变阻力，阻力变支撑）
            if is_broken:
                # 检查突破后是否又回到该水平（角色转换）
                role_reversed = self._check_role_reversal(data, price, level_type)
                if role_reversed:
                    # 角色转换，更新类型
                    level['type'] = 'support' if level_type == 'resistance' else 'resistance'
                    level['reason'] += '（角色转换）'
                    level['base_score'] *= 0.8  # 降低分数
                    valid_levels.append(level)
                else:
                    # 被突破且未回归，标记为失效
                    level['is_valid'] = False
                    # 不添加到有效列表
            else:
                # 未被突破
                if is_recent or level.get('is_psychological', False):
                    # 时效性良好或是心理价位，保留
                    level['is_valid'] = True
                    valid_levels.append(level)
                else:
                    # 时效性差，降低分数但保留
                    level['is_valid'] = True
                    level['base_score'] *= 0.5
                    valid_levels.append(level)
        
        return valid_levels
    
    def _check_breakthrough(
        self,
        data: pd.DataFrame,
        price: float,
        level_type: str
    ) -> bool:
        """
        检查价格水平是否被突破
        
        Args:
            data: OHLCV数据
            price: 价格水平
            level_type: 'support' 或 'resistance'
        
        Returns:
            bool: 是否被突破
        """
        # 获取最近的收盘价
        recent_closes = data['close'].tail(10).values
        
        if level_type == 'resistance':
            # 阻力位：收盘价高于阻力位 + 突破阈值
            breakthrough_price = price * (1 + self.breakthrough_threshold)
            return any(close > breakthrough_price for close in recent_closes)
        else:
            # 支撑位：收盘价低于支撑位 - 突破阈值
            breakthrough_price = price * (1 - self.breakthrough_threshold)
            return any(close < breakthrough_price for close in recent_closes)
    
    def _check_role_reversal(
        self,
        data: pd.DataFrame,
        price: float,
        original_type: str
    ) -> bool:
        """
        检查是否发生角色转换（支撑变阻力，阻力变支撑）
        
        Args:
            data: OHLCV数据
            price: 价格水平
            original_type: 原始类型 'support' 或 'resistance'
        
        Returns:
            bool: 是否发生角色转换
        """
        recent_data = data.tail(20)
        
        if original_type == 'resistance':
            # 原阻力位被突破后，价格回落到该水平附近（变成支撑）
            # 检查是否有价格在该水平附近获得支撑
            for i in range(len(recent_data) - 1):
                low = recent_data['low'].iloc[i]
                close = recent_data['close'].iloc[i]
                next_close = recent_data['close'].iloc[i + 1]
                
                # 价格触及该水平附近并反弹
                if abs(low - price) / price < self.sr_tolerance and next_close > close:
                    return True
        else:
            # 原支撑位被跌破后，价格反弹到该水平附近（变成阻力）
            # 检查是否有价格在该水平附近遇到阻力
            for i in range(len(recent_data) - 1):
                high = recent_data['high'].iloc[i]
                close = recent_data['close'].iloc[i]
                next_close = recent_data['close'].iloc[i + 1]
                
                # 价格触及该水平附近并回落
                if abs(high - price) / price < self.sr_tolerance and next_close < close:
                    return True
        
        return False
    
    def _confirm_with_volume(
        self,
        data: pd.DataFrame,
        levels: List[Dict]
    ) -> List[Dict]:
        """
        任务 5.2.3.6: 成交量确认（重要价格水平伴随大成交量）
        
        Args:
            data: OHLCV数据
            levels: 价格水平列表
        
        Returns:
            List[Dict]: 更新了成交量确认标志的价格水平列表
        """
        # 计算平均成交量（近20天）
        avg_volume = data['volume'].tail(20).mean()
        
        for level in levels:
            price = level['price']
            
            # 查找价格触及该水平的时间点
            tolerance = price * self.sr_tolerance
            
            if level['type'] == 'resistance':
                # 阻力位：查找高点接近该价格的K线
                touches = data[abs(data['high'] - price) < tolerance]
            else:
                # 支撑位：查找低点接近该价格的K线
                touches = data[abs(data['low'] - price) < tolerance]
            
            if len(touches) > 0:
                # 检查这些触及点的成交量
                touch_volumes = touches['volume'].values
                max_touch_volume = max(touch_volumes) if len(touch_volumes) > 0 else 0
                
                # 如果成交量放大超过阈值，标记为成交量确认
                if max_touch_volume > avg_volume * self.volume_threshold:
                    level['volume_confirmed'] = True
                    level['base_score'] += 10  # 成交量确认加分
        
        return levels
    
    def _score_and_rank_levels(
        self,
        data: pd.DataFrame,
        levels: List[Dict],
        current_price: float
    ) -> List[Dict]:
        """
        任务 5.2.3.7: 重要性评分和排序
        
        综合考虑：
        - 基础分数（历史极值、阶段性极值、测试次数）
        - 时效性（最近测试时间）
        - 成交量确认
        - 距离当前价格的远近
        
        Args:
            data: OHLCV数据
            levels: 价格水平列表
            current_price: 当前价格
        
        Returns:
            List[Dict]: 按重要性评分排序的价格水平列表
        """
        for level in levels:
            score = level['base_score']
            
            # 时效性加分
            days_ago = level.get('last_test_days_ago', 0)
            if days_ago <= self.recency_days:
                # 最近测试，加分
                recency_bonus = (self.recency_days - days_ago) / self.recency_days * 20
                score += recency_bonus
            
            # 成交量确认加分（已在 _confirm_with_volume 中加过）
            
            # 距离当前价格的远近（太远的降低分数）
            distance_ratio = abs(level['price'] - current_price) / current_price
            if distance_ratio > 0.20:  # 距离超过20%
                distance_penalty = (distance_ratio - 0.20) * 50
                score -= distance_penalty
            
            # 更新最终分数
            level['final_score'] = max(score, 0)
        
        # 按分数排序（降序）
        sorted_levels = sorted(levels, key=lambda x: x['final_score'], reverse=True)
        
        return sorted_levels
    
    def _limit_levels(
        self,
        levels: List[Dict],
        max_count: int,
        reverse: bool
    ) -> List[float]:
        """
        任务 5.2.3.8: 限制显示数量
        
        Args:
            levels: 价格水平列表（已按重要性排序）
            max_count: 最大数量
            reverse: 是否反向排序（支撑位从高到低，阻力位从低到高）
        
        Returns:
            List[float]: 价格列表
        """
        # 取前 max_count 个
        top_levels = levels[:max_count]
        
        # 提取价格
        prices = [l['price'] for l in top_levels]
        
        # 排序
        if reverse:
            prices.sort(reverse=True)  # 支撑位：从高到低
        else:
            prices.sort()  # 阻力位：从低到高
        
        return prices
    
    def _generate_summary(
        self,
        trend: str,
        trend_strength: float,
        support_levels: List[float],
        resistance_levels: List[float],
        current_price: float
    ) -> str:
        """生成分析摘要"""
        parts = []
        
        # 趋势描述
        if trend == 'uptrend':
            parts.append(f'市场处于上升趋势（强度: {trend_strength:.2f}）')
        elif trend == 'downtrend':
            parts.append(f'市场处于下降趋势（强度: {trend_strength:.2f}）')
        else:
            parts.append('市场处于震荡整理')
        
        # 支撑位描述
        if support_levels:
            nearest_support = min(support_levels, key=lambda x: abs(x - current_price) if x < current_price else float('inf'))
            if nearest_support < current_price:
                distance = (current_price - nearest_support) / current_price * 100
                parts.append(f'最近支撑位: {nearest_support:.2f}（距离 {distance:.1f}%）')
        
        # 阻力位描述
        if resistance_levels:
            nearest_resistance = min(resistance_levels, key=lambda x: abs(x - current_price) if x > current_price else float('inf'))
            if nearest_resistance > current_price:
                distance = (nearest_resistance - current_price) / current_price * 100
                parts.append(f'最近阻力位: {nearest_resistance:.2f}（距离 {distance:.1f}%）')
        
        return '；'.join(parts)
    
    def _calculate_confidence(
        self,
        trend_strength: float,
        num_support: int,
        num_resistance: int
    ) -> float:
        """
        计算置信度
        
        Args:
            trend_strength: 趋势强度
            num_support: 支撑位数量
            num_resistance: 阻力位数量
        
        Returns:
            float: 置信度（0-1）
        """
        # 基础置信度来自趋势强度
        confidence = trend_strength * 0.6
        
        # 支撑阻力位数量加分
        sr_score = min((num_support + num_resistance) / 10, 1.0) * 0.4
        confidence += sr_score
        
        return min(confidence, 1.0)
