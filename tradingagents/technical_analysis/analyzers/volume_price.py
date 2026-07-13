"""
量价关系分析器（基于TA-Lib重构）

分析成交量与价格的关系，识别量价配合信号。

量价关系是技术分析的核心，遵循以下原则：
1. 量价齐升 - 上涨趋势健康
2. 量价背离 - 趋势可能反转
3. 缩量上涨 - 上涨动能不足
4. 放量下跌 - 下跌压力大
5. 地量地价 - 可能见底
6. 天量天价 - 可能见顶

集成的TA-Lib指标：
- OBV (On Balance Volume): 累积成交量指标
- AD (Accumulation/Distribution): 累积派发指标
- MFI (Money Flow Index): 资金流量指标
- ADOSC (Chaikin A/D Oscillator): 蔡金振荡器
"""

from typing import Dict, List, Optional
import pandas as pd
import numpy as np
from datetime import datetime
import talib

from .base import BaseAnalyzer
from ..models.analysis_result import AnalysisResult, AnalysisSignal


class VolumePriceAnalyzer(BaseAnalyzer):
    """量价关系分析器"""
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化量价分析器
        
        Args:
            config: 配置参数
                - volume_ma_period: 成交量均线周期（默认20）
                - price_ma_period: 价格均线周期（默认20）
                - volume_surge_threshold: 放量阈值（默认2.0，即2倍均量）
                - volume_shrink_threshold: 缩量阈值（默认0.5，即0.5倍均量）
                - divergence_lookback: 背离回溯周期（默认10）
                - obv_enabled: 是否启用OBV指标（默认True）
                - ad_enabled: 是否启用AD指标（默认True）
                - mfi_enabled: 是否启用MFI指标（默认True）
                - mfi_period: MFI周期（默认14）
        """
        super().__init__(config)
        self.volume_ma_period = self.config.get('volume_ma_period', 20)
        self.price_ma_period = self.config.get('price_ma_period', 20)
        self.volume_surge_threshold = self.config.get('volume_surge_threshold', 2.0)
        self.volume_shrink_threshold = self.config.get('volume_shrink_threshold', 0.5)
        self.divergence_lookback = self.config.get('divergence_lookback', 10)
        
        # TA-Lib指标配置
        self.obv_enabled = self.config.get('obv_enabled', True)
        self.ad_enabled = self.config.get('ad_enabled', True)
        self.mfi_enabled = self.config.get('mfi_enabled', True)
        self.mfi_period = self.config.get('mfi_period', 14)
        self.adosc_enabled = self.config.get('adosc_enabled', True)
        self.adosc_fast_period = self.config.get('adosc_fast_period', 3)
        self.adosc_slow_period = self.config.get('adosc_slow_period', 10)
        self.cmf_enabled = self.config.get('cmf_enabled', True)
        self.cmf_period = self.config.get('cmf_period', 20)
        self.vsa_enabled = self.config.get('vsa_enabled', True)
        self.vsa_effort_threshold = self.config.get('vsa_effort_threshold', 2.0)  # 高成交量阈值
        self.vsa_result_threshold = self.config.get('vsa_result_threshold', 0.02)  # 价格变化阈值（2%）
    
    def analyze(self, data: pd.DataFrame) -> AnalysisResult:
        """
        执行量价关系分析
        
        Args:
            data: OHLCV数据
        
        Returns:
            AnalysisResult: 分析结果
        """
        if not self.validate_data(data):
            return AnalysisResult(
                theory_type='volume_price',
                signals=[],
                summary='数据不完整，无法进行量价分析',
                confidence=0.0
            )
        
        if len(data) < self.get_min_data_length():
            return AnalysisResult(
                theory_type='volume_price',
                signals=[],
                summary=f'数据不足，至少需要{self.get_min_data_length()}条数据',
                confidence=0.0
            )
        
        # 计算技术指标
        df = data.copy()
        df = self._calculate_indicators(df)
        
        # 识别量价信号
        signals = []
        
        # 1. 量价齐升/齐跌
        signals.extend(self._detect_volume_price_sync(df))
        
        # 2. 量价背离
        signals.extend(self._detect_volume_price_divergence(df))
        
        # 3. 放量/缩量
        signals.extend(self._detect_volume_anomaly(df))
        
        # 4. 地量地价/天量天价
        signals.extend(self._detect_extreme_volume_price(df))
        
        # 5. 突破放量
        signals.extend(self._detect_breakout_volume(df))
        
        # 6. OBV信号
        if self.obv_enabled and 'obv' in df.columns:
            signals.extend(self._detect_obv_signals(df))
        
        # 7. AD信号
        if self.ad_enabled and 'ad' in df.columns:
            signals.extend(self._detect_ad_signals(df))
        
        # 8. MFI信号
        if self.mfi_enabled and 'mfi' in df.columns:
            signals.extend(self._detect_mfi_signals(df))
        
        # 9. ADOSC信号
        if self.adosc_enabled and 'adosc' in df.columns:
            signals.extend(self._detect_adosc_signals(df))
        
        # 10. CMF信号
        if self.cmf_enabled and 'cmf' in df.columns:
            signals.extend(self._detect_cmf_signals(df))
        
        # 11. VSA信号
        if self.vsa_enabled:
            signals.extend(self._detect_vsa_signals(df))
        
        # 生成摘要
        summary = self._generate_summary(signals, df)
        
        # 计算置信度
        confidence = self._calculate_confidence(signals)
        
        # 提取关键水平（成交量异常的价位）
        key_levels = self._extract_key_levels(df, signals)
        
        # 元数据
        metadata = {
            'volume_ma': float(df['volume_ma'].iloc[-1]) if 'volume_ma' in df.columns else None,
            'current_volume': float(df['volume'].iloc[-1]),
            'volume_ratio': float(df['volume_ratio'].iloc[-1]) if 'volume_ratio' in df.columns else None,
            'avg_volume_20d': float(df['volume'].iloc[-20:].mean()) if len(df) >= 20 else None,
            # TA-Lib指标（最新值）
            'obv': float(df['obv'].iloc[-1]) if 'obv' in df.columns else None,
            'obv_trend': self._get_obv_trend(df) if 'obv' in df.columns else None,
            'ad': float(df['ad'].iloc[-1]) if 'ad' in df.columns else None,
            'ad_trend': self._get_ad_trend(df) if 'ad' in df.columns else None,
            'mfi': float(df['mfi'].iloc[-1]) if 'mfi' in df.columns else None,
            'mfi_status': self._get_mfi_status(df) if 'mfi' in df.columns else None,
            'adosc': float(df['adosc'].iloc[-1]) if 'adosc' in df.columns else None,
            'adosc_signal': self._get_adosc_signal(df) if 'adosc' in df.columns else None,
            'cmf': float(df['cmf'].iloc[-1]) if 'cmf' in df.columns else None,
            'cmf_signal': self._get_cmf_signal(df) if 'cmf' in df.columns else None,
            # 🔥 完整的指标历史数组（用于前端图表显示）
            # 注意：TA-Lib指标需要一定周期才能计算，前面的NaN保持为None，让前端处理
            'obv_array': [None if pd.isna(x) else float(x) for x in df['obv']] if 'obv' in df.columns else None,
            'ad_array': [None if pd.isna(x) else float(x) for x in df['ad']] if 'ad' in df.columns else None,
            'mfi_array': [None if pd.isna(x) else float(x) for x in df['mfi']] if 'mfi' in df.columns else None,
            'cmf_array': [None if pd.isna(x) else float(x) for x in df['cmf']] if 'cmf' in df.columns else None
        }
        
        return AnalysisResult(
            theory_type='volume_price',
            signals=signals,
            summary=summary,
            confidence=confidence,
            key_levels=key_levels,
            metadata=metadata
        )
    
    def _calculate_indicators(self, df: pd.DataFrame) -> pd.DataFrame:
        """计算技术指标"""
        # 成交量均线
        df['volume_ma'] = df['volume'].rolling(window=self.volume_ma_period).mean()
        
        # 价格均线
        df['price_ma'] = df['close'].rolling(window=self.price_ma_period).mean()
        
        # 成交量比率（当前成交量 / 均量）
        df['volume_ratio'] = df['volume'] / df['volume_ma']
        
        # 价格变化率
        df['price_change'] = df['close'].pct_change()
        
        # 成交量变化率
        df['volume_change'] = df['volume'].pct_change()
        
        # 成交额（价格 * 成交量）
        df['turnover'] = df['close'] * df['volume']
        
        # TA-Lib量价指标
        if self.obv_enabled:
            df = self._calculate_obv(df)
        
        if self.ad_enabled:
            df = self._calculate_ad(df)
        
        if self.mfi_enabled:
            df = self._calculate_mfi(df)
        
        if self.adosc_enabled:
            df = self._calculate_adosc(df)
        
        if self.cmf_enabled:
            df = self._calculate_cmf(df)
        
        return df
    
    def _detect_volume_price_sync(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """检测量价齐升/齐跌"""
        signals = []
        
        if len(df) < 5:
            return signals
        
        # 最近5天的数据
        recent = df.iloc[-5:]
        
        # 价格趋势
        price_trend = (recent['close'].iloc[-1] - recent['close'].iloc[0]) / recent['close'].iloc[0]
        
        # 成交量趋势
        volume_trend = (recent['volume'].iloc[-1] - recent['volume'].iloc[0]) / recent['volume'].iloc[0]
        
        # 量价齐升（看涨）
        if price_trend > 0.02 and volume_trend > 0.3:
            signals.append(AnalysisSignal(
                type='buy',
                strength=min(85.0, 70 + abs(price_trend) * 100 + abs(volume_trend) * 50),
                description=f'量价齐升：价格上涨{price_trend*100:.1f}%，成交量放大{volume_trend*100:.1f}%，上涨趋势健康',
                position=float(df['close'].iloc[-1]),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 量价齐跌（看跌）
        elif price_trend < -0.02 and volume_trend > 0.3:
            signals.append(AnalysisSignal(
                type='sell',
                strength=min(85.0, 70 + abs(price_trend) * 100 + abs(volume_trend) * 50),
                description=f'量价齐跌：价格下跌{abs(price_trend)*100:.1f}%，成交量放大{volume_trend*100:.1f}%，下跌压力大',
                position=float(df['close'].iloc[-1]),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        return signals
    
    def _detect_volume_price_divergence(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """检测量价背离"""
        signals = []
        
        if len(df) < self.divergence_lookback:
            return signals
        
        recent = df.iloc[-self.divergence_lookback:]
        
        # 价格创新高，但成交量萎缩（顶背离）
        if recent['close'].iloc[-1] == recent['close'].max():
            if recent['volume'].iloc[-1] < recent['volume'].iloc[-self.divergence_lookback:].mean() * 0.7:
                signals.append(AnalysisSignal(
                    type='sell',
                    strength=75.0,
                    description='顶背离：价格创新高但成交量萎缩，上涨动能不足，可能见顶',
                    position=float(df['close'].iloc[-1]),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        # 价格创新低，但成交量萎缩（底背离）
        if recent['close'].iloc[-1] == recent['close'].min():
            if recent['volume'].iloc[-1] < recent['volume'].iloc[-self.divergence_lookback:].mean() * 0.7:
                signals.append(AnalysisSignal(
                    type='buy',
                    strength=75.0,
                    description='底背离：价格创新低但成交量萎缩，下跌动能衰竭，可能见底',
                    position=float(df['close'].iloc[-1]),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        return signals
    
    def _detect_volume_anomaly(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """检测成交量异常（放量/缩量）"""
        signals = []
        
        if 'volume_ratio' not in df.columns or len(df) < 2:
            return signals
        
        current_ratio = df['volume_ratio'].iloc[-1]
        price_change = df['price_change'].iloc[-1]
        
        # 放量上涨
        if current_ratio > self.volume_surge_threshold and price_change > 0.02:
            signals.append(AnalysisSignal(
                type='buy',
                strength=min(80.0, 65 + current_ratio * 10),
                description=f'放量上涨：成交量是均量的{current_ratio:.1f}倍，价格上涨{price_change*100:.1f}%，买盘积极',
                position=float(df['close'].iloc[-1]),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 放量下跌
        elif current_ratio > self.volume_surge_threshold and price_change < -0.02:
            signals.append(AnalysisSignal(
                type='sell',
                strength=min(80.0, 65 + current_ratio * 10),
                description=f'放量下跌：成交量是均量的{current_ratio:.1f}倍，价格下跌{abs(price_change)*100:.1f}%，卖压沉重',
                position=float(df['close'].iloc[-1]),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 缩量上涨
        elif current_ratio < self.volume_shrink_threshold and price_change > 0.02:
            signals.append(AnalysisSignal(
                type='neutral',
                strength=60.0,
                description=f'缩量上涨：成交量仅为均量的{current_ratio:.1f}倍，上涨动能不足，需警惕回调',
                position=float(df['close'].iloc[-1]),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        return signals
    
    def _detect_extreme_volume_price(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """检测地量地价/天量天价"""
        signals = []
        
        if len(df) < 60:
            return signals
        
        # 最近60天的数据
        recent_60 = df.iloc[-60:]
        
        current_volume = df['volume'].iloc[-1]
        current_price = df['close'].iloc[-1]
        
        # 地量地价（可能见底）
        if current_volume == recent_60['volume'].min() and current_price == recent_60['close'].min():
            signals.append(AnalysisSignal(
                type='buy',
                strength=80.0,
                description='地量地价：成交量和价格均创60日新低，市场恐慌情绪释放，可能见底',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 天量天价（可能见顶）
        elif current_volume == recent_60['volume'].max() and current_price == recent_60['close'].max():
            signals.append(AnalysisSignal(
                type='sell',
                strength=80.0,
                description='天量天价：成交量和价格均创60日新高，市场过热，可能见顶',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        return signals
    
    def _detect_breakout_volume(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """检测突破放量"""
        signals = []
        
        if 'price_ma' not in df.columns or 'volume_ratio' not in df.columns:
            return signals
        
        if len(df) < 20:
            return signals
        
        current_price = df['close'].iloc[-1]
        price_ma = df['price_ma'].iloc[-1]
        volume_ratio = df['volume_ratio'].iloc[-1]
        
        # 向上突破均线且放量
        if current_price > price_ma * 1.02 and volume_ratio > 1.5:
            # 检查是否是有效突破（前一天在均线下方）
            if df['close'].iloc[-2] < df['price_ma'].iloc[-2]:
                signals.append(AnalysisSignal(
                    type='buy',
                    strength=85.0,
                    description=f'放量突破：价格突破{self.price_ma_period}日均线，成交量放大{volume_ratio:.1f}倍，突破有效',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        # 向下跌破均线且放量
        elif current_price < price_ma * 0.98 and volume_ratio > 1.5:
            # 检查是否是有效跌破（前一天在均线上方）
            if df['close'].iloc[-2] > df['price_ma'].iloc[-2]:
                signals.append(AnalysisSignal(
                    type='sell',
                    strength=85.0,
                    description=f'放量跌破：价格跌破{self.price_ma_period}日均线，成交量放大{volume_ratio:.1f}倍，跌破有效',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        return signals
    
    def _generate_summary(self, signals: List[AnalysisSignal], df: pd.DataFrame) -> str:
        """生成分析摘要"""
        if not signals:
            return '量价关系正常，未发现明显的交易信号'
        
        # 统计信号类型
        buy_signals = [s for s in signals if s.type == 'buy']
        sell_signals = [s for s in signals if s.type == 'sell']
        neutral_signals = [s for s in signals if s.type == 'neutral']
        
        # 当前量价状态
        current_volume_ratio = df['volume_ratio'].iloc[-1] if 'volume_ratio' in df.columns else 1.0
        price_change = df['price_change'].iloc[-1] if 'price_change' in df.columns else 0.0
        
        volume_status = '放量' if current_volume_ratio > 1.5 else '缩量' if current_volume_ratio < 0.7 else '正常'
        price_status = '上涨' if price_change > 0.01 else '下跌' if price_change < -0.01 else '横盘'
        
        summary_parts = [f'当前{volume_status}{price_status}']
        
        if buy_signals:
            summary_parts.append(f'检测到{len(buy_signals)}个看涨信号')
        if sell_signals:
            summary_parts.append(f'检测到{len(sell_signals)}个看跌信号')
        if neutral_signals:
            summary_parts.append(f'检测到{len(neutral_signals)}个中性信号')
        
        return '，'.join(summary_parts)
    
    def _calculate_confidence(self, signals: List[AnalysisSignal]) -> float:
        """计算置信度"""
        if not signals:
            return 0.5
        
        # 基于信号强度和数量计算置信度
        avg_strength = sum(s.strength for s in signals) / len(signals)
        signal_count_factor = min(1.0, len(signals) / 3.0)
        
        confidence = (avg_strength / 100.0) * 0.7 + signal_count_factor * 0.3
        
        return min(0.95, max(0.3, confidence))
    
    def _extract_key_levels(self, df: pd.DataFrame, signals: List[AnalysisSignal]) -> Dict[str, List[float]]:
        """提取关键水平"""
        key_levels = {
            'volume_surge_levels': [],  # 放量位置
            'volume_shrink_levels': []  # 缩量位置
        }
        
        if 'volume_ratio' not in df.columns:
            return key_levels
        
        # 找出放量的价位
        surge_mask = df['volume_ratio'] > self.volume_surge_threshold
        if surge_mask.any():
            key_levels['volume_surge_levels'] = df.loc[surge_mask, 'close'].tolist()[-5:]  # 最近5个
        
        # 找出缩量的价位
        shrink_mask = df['volume_ratio'] < self.volume_shrink_threshold
        if shrink_mask.any():
            key_levels['volume_shrink_levels'] = df.loc[shrink_mask, 'close'].tolist()[-5:]  # 最近5个
        
        return key_levels
    
    def get_min_data_length(self) -> int:
        """获取最小数据长度要求"""
        return max(60, self.volume_ma_period + 10)
    
    # ==================== TA-Lib指标计算方法 ====================
    
    def _calculate_obv(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算OBV（On Balance Volume）指标
        
        OBV是累积成交量指标，通过累加或累减成交量来反映资金流向：
        - 价格上涨日：OBV += 成交量
        - 价格下跌日：OBV -= 成交量
        - 价格不变：OBV不变
        
        Args:
            df: 包含close和volume列的DataFrame
        
        Returns:
            添加了obv列的DataFrame
        """
        try:
            df['obv'] = talib.OBV(df['close'].values, df['volume'].values)
        except Exception as e:
            # 如果TA-Lib计算失败，使用自己的实现
            obv = [0]
            for i in range(1, len(df)):
                if df['close'].iloc[i] > df['close'].iloc[i-1]:
                    obv.append(obv[-1] + df['volume'].iloc[i])
                elif df['close'].iloc[i] < df['close'].iloc[i-1]:
                    obv.append(obv[-1] - df['volume'].iloc[i])
                else:
                    obv.append(obv[-1])
            df['obv'] = obv
        
        return df
    
    def _calculate_ad(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算AD（Accumulation/Distribution）指标
        
        AD指标考虑价格在当日波动范围中的位置：
        - CLV = ((close - low) - (high - close)) / (high - low)
        - AD = 前一日AD + CLV * volume
        
        Args:
            df: 包含high, low, close, volume列的DataFrame
        
        Returns:
            添加了ad列的DataFrame
        """
        try:
            df['ad'] = talib.AD(df['high'].values, df['low'].values, 
                               df['close'].values, df['volume'].values)
        except Exception as e:
            # 如果TA-Lib计算失败，使用自己的实现
            ad = [0]
            for i in range(1, len(df)):
                high = df['high'].iloc[i]
                low = df['low'].iloc[i]
                close = df['close'].iloc[i]
                volume = df['volume'].iloc[i]
                
                if high != low:
                    clv = ((close - low) - (high - close)) / (high - low)
                else:
                    clv = 0
                
                ad.append(ad[-1] + clv * volume)
            df['ad'] = ad
        
        return df
    
    def _calculate_mfi(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算MFI（Money Flow Index）指标
        
        MFI是结合价格和成交量的RSI，范围0-100：
        - Typical Price = (high + low + close) / 3
        - Money Flow = Typical Price * volume
        - Positive Money Flow: 当日TP > 前一日TP
        - Negative Money Flow: 当日TP < 前一日TP
        - MFI = 100 - 100 / (1 + Money Flow Ratio)
        
        Args:
            df: 包含high, low, close, volume列的DataFrame
        
        Returns:
            添加了mfi列的DataFrame
        """
        try:
            df['mfi'] = talib.MFI(df['high'].values, df['low'].values, 
                                 df['close'].values, df['volume'].values, 
                                 timeperiod=self.mfi_period)
        except Exception as e:
            # 如果TA-Lib计算失败，返回NaN
            df['mfi'] = np.nan
        
        return df
    
    def _calculate_adosc(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算ADOSC（Chaikin A/D Oscillator）指标
        
        ADOSC是AD指标的振荡器版本，通过计算AD的快速EMA和慢速EMA的差值：
        - ADOSC = EMA(AD, fast_period) - EMA(AD, slow_period)
        - 默认参数：fast_period=3, slow_period=10
        
        信号解读：
        - ADOSC > 0：资金流入，看涨
        - ADOSC < 0：资金流出，看跌
        - ADOSC金叉（从负转正）：买入信号
        - ADOSC死叉（从正转负）：卖出信号
        
        Args:
            df: 包含high, low, close, volume列的DataFrame
        
        Returns:
            添加了adosc列的DataFrame
        """
        try:
            df['adosc'] = talib.ADOSC(df['high'].values, df['low'].values, 
                                     df['close'].values, df['volume'].values,
                                     fastperiod=self.adosc_fast_period,
                                     slowperiod=self.adosc_slow_period)
        except Exception as e:
            # 如果TA-Lib计算失败，返回NaN
            df['adosc'] = np.nan
        
        return df
    
    def _calculate_cmf(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算CMF（Chaikin Money Flow）指标
        
        CMF衡量一段时间内的资金流向：
        - Money Flow Multiplier = ((close - low) - (high - close)) / (high - low)
        - Money Flow Volume = Money Flow Multiplier * volume
        - CMF = sum(Money Flow Volume, period) / sum(volume, period)
        - 默认周期：20天
        
        信号解读：
        - CMF > 0：资金流入，看涨
        - CMF < 0：资金流出，看跌
        - CMF穿越0轴：趋势转换信号
        - CMF绝对值越大，资金流向越强
        
        Args:
            df: 包含high, low, close, volume列的DataFrame
        
        Returns:
            添加了cmf列的DataFrame
        """
        # 计算Money Flow Multiplier
        mf_multiplier = ((df['close'] - df['low']) - (df['high'] - df['close'])) / (df['high'] - df['low'])
        # 处理high == low的情况
        mf_multiplier = mf_multiplier.fillna(0)
        
        # 计算Money Flow Volume
        mf_volume = mf_multiplier * df['volume']
        
        # 计算CMF（滚动窗口）
        df['cmf'] = mf_volume.rolling(window=self.cmf_period).sum() / df['volume'].rolling(window=self.cmf_period).sum()
        
        return df
    
    
    # ==================== TA-Lib指标信号检测方法 ====================
    
    def _detect_obv_signals(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """
        检测OBV信号
        
        信号类型：
        1. OBV趋势确认：OBV上升+价格上升=看涨，OBV下降+价格下降=看跌
        2. OBV背离：价格创新高但OBV未创新高=顶背离（看跌）
        3. OBV背离：价格创新低但OBV未创新低=底背离（看涨）
        
        Args:
            df: 包含obv和close列的DataFrame
        
        Returns:
            信号列表
        """
        signals = []
        
        if len(df) < 20:
            return signals
        
        recent = df.iloc[-20:]
        current_obv = df['obv'].iloc[-1]
        current_price = df['close'].iloc[-1]
        
        # 计算OBV趋势（最近10天）
        obv_trend_period = min(10, len(recent))
        obv_trend = (recent['obv'].iloc[-1] - recent['obv'].iloc[-obv_trend_period]) / abs(recent['obv'].iloc[-obv_trend_period]) if recent['obv'].iloc[-obv_trend_period] != 0 else 0
        price_trend = (recent['close'].iloc[-1] - recent['close'].iloc[-obv_trend_period]) / recent['close'].iloc[-obv_trend_period]
        
        # 1. OBV趋势确认
        if obv_trend > 0.05 and price_trend > 0.02:
            signals.append(AnalysisSignal(
                type='buy',
                strength=75.0,
                description=f'OBV趋势确认：OBV上升{obv_trend*100:.1f}%，价格上涨{price_trend*100:.1f}%，资金持续流入',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        elif obv_trend < -0.05 and price_trend < -0.02:
            signals.append(AnalysisSignal(
                type='sell',
                strength=75.0,
                description=f'OBV趋势确认：OBV下降{abs(obv_trend)*100:.1f}%，价格下跌{abs(price_trend)*100:.1f}%，资金持续流出',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 2. OBV顶背离
        if current_price == recent['close'].max():
            if current_obv < recent['obv'].max():
                signals.append(AnalysisSignal(
                    type='sell',
                    strength=80.0,
                    description='OBV顶背离：价格创新高但OBV未创新高，上涨动能衰竭，可能见顶',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        # 3. OBV底背离
        if current_price == recent['close'].min():
            if current_obv > recent['obv'].min():
                signals.append(AnalysisSignal(
                    type='buy',
                    strength=80.0,
                    description='OBV底背离：价格创新低但OBV未创新低，下跌动能衰竭，可能见底',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        return signals
    
    def _detect_ad_signals(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """
        检测AD（Accumulation/Distribution）信号
        
        信号类型：
        1. AD趋势确认：AD上升+价格上升=看涨，AD下降+价格下降=看跌
        2. AD背离：价格创新高但AD未创新高=顶背离（看跌）
        3. AD背离：价格创新低但AD未创新低=底背离（看涨）
        
        Args:
            df: 包含ad和close列的DataFrame
        
        Returns:
            信号列表
        """
        signals = []
        
        if len(df) < 20:
            return signals
        
        recent = df.iloc[-20:]
        current_ad = df['ad'].iloc[-1]
        current_price = df['close'].iloc[-1]
        
        # 计算AD趋势（最近10天）
        ad_trend_period = min(10, len(recent))
        ad_trend = (recent['ad'].iloc[-1] - recent['ad'].iloc[-ad_trend_period]) / abs(recent['ad'].iloc[-ad_trend_period]) if recent['ad'].iloc[-ad_trend_period] != 0 else 0
        price_trend = (recent['close'].iloc[-1] - recent['close'].iloc[-ad_trend_period]) / recent['close'].iloc[-ad_trend_period]
        
        # 1. AD趋势确认
        if ad_trend > 0.05 and price_trend > 0.02:
            signals.append(AnalysisSignal(
                type='buy',
                strength=75.0,
                description=f'AD趋势确认：AD上升{ad_trend*100:.1f}%，价格上涨{price_trend*100:.1f}%，累积派发指标看涨',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        elif ad_trend < -0.05 and price_trend < -0.02:
            signals.append(AnalysisSignal(
                type='sell',
                strength=75.0,
                description=f'AD趋势确认：AD下降{abs(ad_trend)*100:.1f}%，价格下跌{abs(price_trend)*100:.1f}%，累积派发指标看跌',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 2. AD顶背离
        if current_price == recent['close'].max():
            if current_ad < recent['ad'].max():
                signals.append(AnalysisSignal(
                    type='sell',
                    strength=80.0,
                    description='AD顶背离：价格创新高但AD未创新高，派发压力增加，可能见顶',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        # 3. AD底背离
        if current_price == recent['close'].min():
            if current_ad > recent['ad'].min():
                signals.append(AnalysisSignal(
                    type='buy',
                    strength=80.0,
                    description='AD底背离：价格创新低但AD未创新低，累积力量增强，可能见底',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        return signals
    
    def _detect_mfi_signals(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """
        检测MFI（Money Flow Index）信号
        
        信号类型：
        1. MFI超买：MFI > 80，可能回调
        2. MFI超卖：MFI < 20，可能反弹
        3. MFI背离：价格创新高但MFI未创新高=顶背离（看跌）
        4. MFI背离：价格创新低但MFI未创新低=底背离（看涨）
        
        Args:
            df: 包含mfi和close列的DataFrame
        
        Returns:
            信号列表
        """
        signals = []
        
        if len(df) < 20 or df['mfi'].isna().iloc[-1]:
            return signals
        
        recent = df.iloc[-20:]
        current_mfi = df['mfi'].iloc[-1]
        current_price = df['close'].iloc[-1]
        
        # 1. MFI超买
        if current_mfi > 80:
            signals.append(AnalysisSignal(
                type='sell',
                strength=70.0,
                description=f'MFI超买：MFI={current_mfi:.1f}，资金流入过度，可能回调',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 2. MFI超卖
        elif current_mfi < 20:
            signals.append(AnalysisSignal(
                type='buy',
                strength=70.0,
                description=f'MFI超卖：MFI={current_mfi:.1f}，资金流出过度，可能反弹',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 3. MFI顶背离
        if current_price == recent['close'].max():
            if current_mfi < recent['mfi'].max():
                signals.append(AnalysisSignal(
                    type='sell',
                    strength=80.0,
                    description='MFI顶背离：价格创新高但MFI未创新高，资金流入减弱，可能见顶',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        # 4. MFI底背离
        if current_price == recent['close'].min():
            if current_mfi > recent['mfi'].min():
                signals.append(AnalysisSignal(
                    type='buy',
                    strength=80.0,
                    description='MFI底背离：价格创新低但MFI未创新低，资金流出减弱，可能见底',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        return signals
    
    def _detect_adosc_signals(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """
        检测ADOSC（Chaikin A/D Oscillator）信号
        
        信号类型：
        1. ADOSC金叉：ADOSC从负转正，买入信号
        2. ADOSC死叉：ADOSC从正转负，卖出信号
        3. ADOSC趋势确认：ADOSC持续为正且上升=看涨，持续为负且下降=看跌
        
        Args:
            df: 包含adosc和close列的DataFrame
        
        Returns:
            信号列表
        """
        signals = []
        
        if len(df) < 5 or df['adosc'].isna().iloc[-1]:
            return signals
        
        current_adosc = df['adosc'].iloc[-1]
        prev_adosc = df['adosc'].iloc[-2]
        current_price = df['close'].iloc[-1]
        
        # 1. ADOSC金叉（从负转正）
        if prev_adosc < 0 and current_adosc > 0:
            signals.append(AnalysisSignal(
                type='buy',
                strength=75.0,
                description='ADOSC金叉：蔡金振荡器从负转正，资金流入加速，买入信号',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 2. ADOSC死叉（从正转负）
        elif prev_adosc > 0 and current_adosc < 0:
            signals.append(AnalysisSignal(
                type='sell',
                strength=75.0,
                description='ADOSC死叉：蔡金振荡器从正转负，资金流出加速，卖出信号',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 3. ADOSC趋势确认
        if len(df) >= 10:
            recent = df.iloc[-10:]
            adosc_trend = (recent['adosc'].iloc[-1] - recent['adosc'].iloc[0]) / abs(recent['adosc'].iloc[0]) if recent['adosc'].iloc[0] != 0 else 0
            
            if current_adosc > 0 and adosc_trend > 0.2:
                signals.append(AnalysisSignal(
                    type='buy',
                    strength=70.0,
                    description=f'ADOSC趋势确认：ADOSC持续为正且上升{adosc_trend*100:.1f}%，资金流入持续增强',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
            elif current_adosc < 0 and adosc_trend < -0.2:
                signals.append(AnalysisSignal(
                    type='sell',
                    strength=70.0,
                    description=f'ADOSC趋势确认：ADOSC持续为负且下降{abs(adosc_trend)*100:.1f}%，资金流出持续增强',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        return signals
    
    def _detect_cmf_signals(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """
        检测CMF（Chaikin Money Flow）信号
        
        信号类型：
        1. CMF金叉：CMF从负转正，资金流入，买入信号
        2. CMF死叉：CMF从正转负，资金流出，卖出信号
        3. CMF强势确认：CMF持续为正且值较大（>0.1），资金流入强劲
        4. CMF弱势确认：CMF持续为负且值较小（<-0.1），资金流出强劲
        
        Args:
            df: 包含cmf和close列的DataFrame
        
        Returns:
            信号列表
        """
        signals = []
        
        if len(df) < 5 or df['cmf'].isna().iloc[-1]:
            return signals
        
        current_cmf = df['cmf'].iloc[-1]
        prev_cmf = df['cmf'].iloc[-2]
        current_price = df['close'].iloc[-1]
        
        # 1. CMF金叉（从负转正）
        if prev_cmf < 0 and current_cmf > 0:
            signals.append(AnalysisSignal(
                type='buy',
                strength=75.0,
                description='CMF金叉：蔡金资金流从负转正，资金开始流入，买入信号',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 2. CMF死叉（从正转负）
        elif prev_cmf > 0 and current_cmf < 0:
            signals.append(AnalysisSignal(
                type='sell',
                strength=75.0,
                description='CMF死叉：蔡金资金流从正转负，资金开始流出，卖出信号',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 3. CMF强势确认（持续为正且值较大）
        if current_cmf > 0.1:
            signals.append(AnalysisSignal(
                type='buy',
                strength=min(85.0, 70 + abs(current_cmf) * 100),
                description=f'CMF强势确认：CMF={current_cmf:.3f}，资金流入强劲，看涨',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 4. CMF弱势确认（持续为负且值较小）
        elif current_cmf < -0.1:
            signals.append(AnalysisSignal(
                type='sell',
                strength=min(85.0, 70 + abs(current_cmf) * 100),
                description=f'CMF弱势确认：CMF={current_cmf:.3f}，资金流出强劲，看跌',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        return signals
    
    # ==================== 辅助方法 ====================
    
    def _get_obv_trend(self, df: pd.DataFrame) -> str:
        """
        获取OBV趋势状态
        
        Args:
            df: 包含obv列的DataFrame
        
        Returns:
            '上升'、'下降'或'横盘'
        """
        if len(df) < 10:
            return '横盘'
        
        recent = df.iloc[-10:]
        obv_change = (recent['obv'].iloc[-1] - recent['obv'].iloc[0]) / abs(recent['obv'].iloc[0]) if recent['obv'].iloc[0] != 0 else 0
        
        if obv_change > 0.05:
            return '上升'
        elif obv_change < -0.05:
            return '下降'
        else:
            return '横盘'
    
    def _get_ad_trend(self, df: pd.DataFrame) -> str:
        """
        获取AD趋势状态
        
        Args:
            df: 包含ad列的DataFrame
        
        Returns:
            '上升'、'下降'或'横盘'
        """
        if len(df) < 10:
            return '横盘'
        
        recent = df.iloc[-10:]
        ad_change = (recent['ad'].iloc[-1] - recent['ad'].iloc[0]) / abs(recent['ad'].iloc[0]) if recent['ad'].iloc[0] != 0 else 0
        
        if ad_change > 0.05:
            return '上升'
        elif ad_change < -0.05:
            return '下降'
        else:
            return '横盘'
    
    def _get_mfi_status(self, df: pd.DataFrame) -> str:
        """
        获取MFI状态
        
        Args:
            df: 包含mfi列的DataFrame
        
        Returns:
            '超买'、'超卖'或'正常'
        """
        if df['mfi'].isna().iloc[-1]:
            return '正常'
        
        current_mfi = df['mfi'].iloc[-1]
        
        if current_mfi > 80:
            return '超买'
        elif current_mfi < 20:
            return '超卖'
        else:
            return '正常'
    
    def _get_adosc_signal(self, df: pd.DataFrame) -> str:
        """
        获取ADOSC信号状态
        
        Args:
            df: 包含adosc列的DataFrame
        
        Returns:
            '看涨'、'看跌'或'中性'
        """
        if df['adosc'].isna().iloc[-1] or len(df) < 2:
            return '中性'
        
        current_adosc = df['adosc'].iloc[-1]
        prev_adosc = df['adosc'].iloc[-2]
        
        # 金叉（从负转正）
        if prev_adosc < 0 and current_adosc > 0:
            return '看涨'
        # 死叉（从正转负）
        elif prev_adosc > 0 and current_adosc < 0:
            return '看跌'
        # 持续为正
        elif current_adosc > 0:
            return '看涨'
        # 持续为负
        elif current_adosc < 0:
            return '看跌'
        else:
            return '中性'
    
    def _get_cmf_signal(self, df: pd.DataFrame) -> str:
        """
        获取CMF信号状态
        
        Args:
            df: 包含cmf列的DataFrame
        
        Returns:
            '看涨'、'看跌'或'中性'
        """
        if df['cmf'].isna().iloc[-1] or len(df) < 2:
            return '中性'
        
        current_cmf = df['cmf'].iloc[-1]
        prev_cmf = df['cmf'].iloc[-2]
        
        # 金叉（从负转正）
        if prev_cmf < 0 and current_cmf > 0:
            return '看涨'
        # 死叉（从正转负）
        elif prev_cmf > 0 and current_cmf < 0:
            return '看跌'
        # 强势（CMF > 0.1）
        elif current_cmf > 0.1:
            return '看涨'
        # 弱势（CMF < -0.1）
        elif current_cmf < -0.1:
            return '看跌'
        # 持续为正
        elif current_cmf > 0:
            return '看涨'
        # 持续为负
        elif current_cmf < 0:
            return '看跌'
        else:
            return '中性'
    
    def _detect_vsa_signals(self, df: pd.DataFrame) -> List[AnalysisSignal]:
        """
        检测VSA（Volume Spread Analysis）信号
        
        VSA基于Wyckoff方法，通过分析成交量（努力）和价格变化（结果）的关系，
        识别供需失衡和主力行为。
        
        核心法则：
        1. 努力与结果：大量努力（高成交量）应产生相应的结果（大价格变化）
           - 高成交量 + 小价格变化 = 可能反转
           - 低成交量 + 大价格变化 = 趋势可能延续
        
        2. 供需失衡：
           - 供应过剩：高成交量 + 价格下跌 = 卖压
           - 需求旺盛：高成交量 + 价格上涨 = 买盘
        
        3. 主力行为：
           - 吸筹：低位 + 高成交量 + 小幅波动
           - 派发：高位 + 高成交量 + 小幅波动
           - 拉升：中位 + 放量 + 大幅上涨
           - 出货：高位 + 放量 + 大幅下跌
        
        Args:
            df: 包含OHLCV数据的DataFrame
        
        Returns:
            信号列表
        """
        signals = []
        
        if 'volume_ratio' not in df.columns or len(df) < 60:
            return signals
        
        current_volume_ratio = df['volume_ratio'].iloc[-1]
        current_price_change = df['price_change'].iloc[-1]
        current_price = df['close'].iloc[-1]
        
        # 计算价格波动幅度（spread）
        current_spread = (df['high'].iloc[-1] - df['low'].iloc[-1]) / df['close'].iloc[-1]
        
        # 判断价格位置（低位/中位/高位）
        recent_60 = df.iloc[-60:]
        price_position = self._get_price_position(df, recent_60)
        
        # ==================== 1. 努力与结果分析 ====================
        
        # 1.1 大量努力 + 小结果 = 可能反转
        if current_volume_ratio > self.vsa_effort_threshold and abs(current_price_change) < self.vsa_result_threshold:
            if current_price_change > 0:
                # 放量但涨幅小 = 上涨乏力，可能见顶
                signals.append(AnalysisSignal(
                    type='sell',
                    strength=75.0,
                    description=f'VSA努力与结果背离：成交量放大{current_volume_ratio:.1f}倍，但涨幅仅{current_price_change*100:.1f}%，上涨乏力，可能见顶',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
            else:
                # 放量但跌幅小 = 下跌受阻，可能见底
                signals.append(AnalysisSignal(
                    type='buy',
                    strength=75.0,
                    description=f'VSA努力与结果背离：成交量放大{current_volume_ratio:.1f}倍，但跌幅仅{abs(current_price_change)*100:.1f}%，下跌受阻，可能见底',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        # 1.2 小量努力 + 大结果 = 趋势可能延续
        elif current_volume_ratio < 0.7 and abs(current_price_change) > self.vsa_result_threshold * 2:
            if current_price_change > 0:
                # 缩量大涨 = 趋势延续，但需警惕
                signals.append(AnalysisSignal(
                    type='neutral',
                    strength=65.0,
                    description=f'VSA轻松上涨：成交量仅{current_volume_ratio:.1f}倍均量，但涨幅达{current_price_change*100:.1f}%，趋势延续但需警惕回调',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
            else:
                # 缩量大跌 = 恐慌性下跌，可能超跌
                signals.append(AnalysisSignal(
                    type='neutral',
                    strength=65.0,
                    description=f'VSA恐慌性下跌：成交量仅{current_volume_ratio:.1f}倍均量，但跌幅达{abs(current_price_change)*100:.1f}%，可能超跌反弹',
                    position=float(current_price),
                    timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
                ))
        
        # ==================== 2. 供需失衡识别 ====================
        
        # 2.1 供应过剩：高成交量 + 价格下跌
        if current_volume_ratio > self.vsa_effort_threshold and current_price_change < -self.vsa_result_threshold:
            signals.append(AnalysisSignal(
                type='sell',
                strength=80.0,
                description=f'VSA供应过剩：放量{current_volume_ratio:.1f}倍且下跌{abs(current_price_change)*100:.1f}%，卖压沉重',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 2.2 需求旺盛：高成交量 + 价格上涨
        elif current_volume_ratio > self.vsa_effort_threshold and current_price_change > self.vsa_result_threshold:
            signals.append(AnalysisSignal(
                type='buy',
                strength=80.0,
                description=f'VSA需求旺盛：放量{current_volume_ratio:.1f}倍且上涨{current_price_change*100:.1f}%，买盘积极',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # ==================== 3. 主力行为识别 ====================
        
        # 3.1 吸筹：低位 + 高成交量 + 小幅波动
        if (price_position == 'low' and 
            current_volume_ratio > self.vsa_effort_threshold and 
            current_spread < 0.03):  # 波动幅度小于3%
            signals.append(AnalysisSignal(
                type='buy',
                strength=85.0,
                description=f'VSA主力吸筹：低位放量{current_volume_ratio:.1f}倍，但波动幅度仅{current_spread*100:.1f}%，主力可能在吸筹',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 3.2 派发：高位 + 高成交量 + 小幅波动
        elif (price_position == 'high' and 
              current_volume_ratio > self.vsa_effort_threshold and 
              current_spread < 0.03):
            signals.append(AnalysisSignal(
                type='sell',
                strength=85.0,
                description=f'VSA主力派发：高位放量{current_volume_ratio:.1f}倍，但波动幅度仅{current_spread*100:.1f}%，主力可能在派发',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 3.3 拉升：中位 + 放量 + 大幅上涨
        elif (price_position == 'middle' and 
              current_volume_ratio > self.vsa_effort_threshold and 
              current_price_change > self.vsa_result_threshold * 1.5):
            signals.append(AnalysisSignal(
                type='buy',
                strength=80.0,
                description=f'VSA主力拉升：中位放量{current_volume_ratio:.1f}倍且大涨{current_price_change*100:.1f}%，主力可能在拉升',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        # 3.4 出货：高位 + 放量 + 大幅下跌
        elif (price_position == 'high' and 
              current_volume_ratio > self.vsa_effort_threshold and 
              current_price_change < -self.vsa_result_threshold * 1.5):
            signals.append(AnalysisSignal(
                type='sell',
                strength=85.0,
                description=f'VSA主力出货：高位放量{current_volume_ratio:.1f}倍且大跌{abs(current_price_change)*100:.1f}%，主力可能在出货',
                position=float(current_price),
                timestamp=df.index[-1].strftime('%Y-%m-%d') if isinstance(df.index[-1], pd.Timestamp) else str(df.index[-1])
            ))
        
        return signals
    
    def _get_price_position(self, df: pd.DataFrame, recent_60: pd.DataFrame) -> str:
        """
        判断当前价格在近60天的位置（低位/中位/高位）
        
        Args:
            df: 完整的DataFrame
            recent_60: 最近60天的DataFrame
        
        Returns:
            'low'（低位）、'middle'（中位）或'high'（高位）
        """
        current_price = df['close'].iloc[-1]
        price_min = recent_60['close'].min()
        price_max = recent_60['close'].max()
        
        # 计算价格在区间中的位置（0-1）
        if price_max == price_min:
            return 'middle'
        
        position = (current_price - price_min) / (price_max - price_min)
        
        if position < 0.3:
            return 'low'
        elif position > 0.7:
            return 'high'
        else:
            return 'middle'
