"""
蜡烛图形态分析器

使用 TA-Lib 识别 60+ 种蜡烛图形态。
"""

import logging
import pandas as pd
from typing import List
from .base import BaseAnalyzer, AnalysisResult, AnalysisSignal

logger = logging.getLogger(__name__)

try:
    import talib
    TALIB_AVAILABLE = True
except ImportError:
    TALIB_AVAILABLE = False


class CandlestickAnalyzer(BaseAnalyzer):
    """蜡烛图形态分析器（使用TA-Lib）"""
    
    # TA-Lib支持的蜡烛图形态函数
    # 格式：函数名 -> (形态名称, 默认强度)
    PATTERN_FUNCTIONS = {
        # 看跌形态（负强度）
        'CDL2CROWS': ('两只乌鸦', -80),
        'CDL3BLACKCROWS': ('三只乌鸦', -100),
        'CDLDARKCLOUDCOVER': ('乌云盖顶', -100),
        'CDLEVENINGDOJISTAR': ('黄昏十字星', -100),
        'CDLEVENINGSTAR': ('黄昏之星', -100),
        'CDLGRAVESTONEDOJI': ('墓碑十字', -80),
        'CDLHANGINGMAN': ('上吊线', -80),
        'CDLSHOOTINGSTAR': ('流星', -80),
        'CDLADVANCEBLOCK': ('前进阻挡', -80),
        'CDLSTALLEDPATTERN': ('停顿形态', -80),
        'CDLUPSIDEGAP2CROWS': ('向上跳空的两只乌鸦', -80),
        
        # 看涨形态（正强度）
        'CDL3WHITESOLDIERS': ('三个白兵', 100),
        'CDL3STARSINSOUTH': ('南方三星', 100),
        'CDLMORNINGDOJISTAR': ('早晨十字星', 100),
        'CDLMORNINGSTAR': ('早晨之星', 100),
        'CDLHAMMER': ('锤子线', 100),
        'CDLINVERTEDHAMMER': ('倒锤子', 100),
        'CDLDRAGONFLYDOJI': ('蜻蜓十字', 80),
        'CDLPIERCING': ('刺透', 100),
        'CDLCONCEALBABYSWALL': ('藏婴吞没', 100),
        'CDLHOMINGPIGEON': ('家鸽', 80),
        'CDLLADDERBOTTOM': ('梯底', 100),
        'CDLMATCHINGLOW': ('相同低价', 80),
        'CDLMATHOLD': ('铺垫', 80),
        'CDLSTICKSANDWICH': ('条形三明治', 80),
        'CDLTAKURI': ('探水竿', 80),
        'CDLUNIQUE3RIVER': ('独特三河', 80),
        
        # 中性形态（强度为0，根据上下文判断）
        'CDL3INSIDE': ('三内部', 0),
        'CDL3LINESTRIKE': ('三线打击', 0),
        'CDL3OUTSIDE': ('三外部', 0),
        'CDLABANDONEDBABY': ('弃婴', 0),
        'CDLBELTHOLD': ('捉腰带', 0),
        'CDLBREAKAWAY': ('脱离', 0),
        'CDLCLOSINGMARUBOZU': ('收盘光头光脚', 0),
        'CDLCOUNTERATTACK': ('反击', 0),
        'CDLDOJI': ('十字星', 0),
        'CDLDOJISTAR': ('十字星', 0),
        'CDLENGULFING': ('吞没', 0),  # 需要根据方向判断
        'CDLGAPSIDESIDEWHITE': ('向上跳空并列阳线', 0),
        'CDLHARAMI': ('孕线', 0),
        'CDLHARAMICROSS': ('十字孕线', 0),
        'CDLHIGHWAVE': ('高浪', 0),
        'CDLHIKKAKE': ('陷阱', 0),
        'CDLHIKKAKEMOD': ('修正陷阱', 0),
        'CDLIDENTICAL3CROWS': ('相同三乌鸦', -100),
        'CDLINNECK': ('颈内线', -80),
        'CDLKICKING': ('反冲', 0),
        'CDLKICKINGBYLENGTH': ('由较长缺影线决定的反冲', 0),
        'CDLLONGLEGGEDDOJI': ('长脚十字', 0),
        'CDLLONGLINE': ('长蜡烛', 0),
        'CDLMARUBOZU': ('光头光脚', 0),
        'CDLONNECK': ('颈上线', -80),
        'CDLRICKSHAWMAN': ('黄包车夫', 0),
        'CDLRISEFALL3METHODS': ('上升/下降三法', 0),
        'CDLSEPARATINGLINES': ('分离线', 0),
        'CDLSHORTLINE': ('短蜡烛', 0),
        'CDLSPINNINGTOP': ('纺锤', 0),
        'CDLTHRUSTING': ('插入', -80),
        'CDLTRISTAR': ('三星', 0),
        'CDLXSIDEGAP3METHODS': ('上升/下降跳空三法', 0),
    }
    
    def __init__(self, config: dict = None):
        super().__init__(config)
        self.min_strength = config.get('min_strength', 75) if config else 75  # 🔥 提高到75，只显示高质量形态
        
        if not TALIB_AVAILABLE:
            raise ImportError(
                "TA-Lib 未安装。请先安装 TA-Lib C 库，然后运行：pip install TA-Lib"
            )
    
    def analyze(self, data: pd.DataFrame) -> AnalysisResult:
        """
        分析蜡烛图形态
        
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
        
        # 遍历所有蜡烛图形态函数
        for func_name, (pattern_name, default_strength) in self.PATTERN_FUNCTIONS.items():
            try:
                # 调用TA-Lib函数
                func = getattr(talib, func_name)
                result = func(
                    data['open'].values,
                    data['high'].values,
                    data['low'].values,
                    data['close'].values
                )
                
                # 检查最近的信号（只看最近3根K线，减少噪音）
                for i in range(max(0, len(result) - 3), len(result)):
                    signal_value = result[i]
                    if signal_value != 0:
                        # 确定信号类型和强度
                        if signal_value > 0:
                            signal_type = 'buy'
                            strength = abs(default_strength) if default_strength > 0 else 50
                        else:
                            signal_type = 'sell'
                            strength = abs(default_strength) if default_strength < 0 else 50
                        
                        # 只保留强度足够的信号
                        if strength >= self.min_strength:
                            # 添加形态解释
                            explanation = self._get_pattern_explanation(func_name, pattern_name, signal_type)
                            description = f"{pattern_name} - {explanation}" if explanation else f"{pattern_name}形态"
                            
                            # 🔥 提取蜡烛图形态关键点（用于图表标注）
                            pattern_points = self._extract_candlestick_points(
                                func_name, pattern_name, i, data, signal_type
                            )
                            
                            # 🔥 调试日志
                            if pattern_points:
                                logger.info(f"✅ 蜡烛图形态 {pattern_name} 提取到 {len(pattern_points)} 个关键点")
                            else:
                                logger.warning(f"⚠️ 蜡烛图形态 {pattern_name} 没有提取到关键点")
                            
                            # 🔥 统一日期格式为 YYYY-MM-DD
                            date_obj = data.iloc[i]['date']
                            if hasattr(date_obj, 'strftime'):
                                timestamp = date_obj.strftime('%Y-%m-%d')
                            else:
                                timestamp = str(date_obj).split()[0]
                            
                            signals.append(AnalysisSignal(
                                type=signal_type,
                                strength=strength,
                                description=description,
                                position=float(data.iloc[i]['close']),
                                timestamp=timestamp,
                                pattern_points=pattern_points  # 🔥 添加形态关键点
                            ))
            except Exception as e:
                # 某个形态识别失败，继续下一个
                continue
        
        # 生成摘要
        buy_signals = [s for s in signals if s.type == 'buy']
        sell_signals = [s for s in signals if s.type == 'sell']
        
        if len(buy_signals) > len(sell_signals):
            summary = f"检测到{len(buy_signals)}个看涨形态，{len(sell_signals)}个看跌形态，整体偏多"
        elif len(sell_signals) > len(buy_signals):
            summary = f"检测到{len(sell_signals)}个看跌形态，{len(buy_signals)}个看涨形态，整体偏空"
        else:
            summary = f"检测到{len(buy_signals)}个看涨形态和{len(sell_signals)}个看跌形态，信号中性"
        
        # 计算置信度
        total_strength = sum(s.strength for s in signals)
        confidence = min(total_strength / 1000, 1.0) if signals else 0.0
        
        return AnalysisResult(
            theory_type='candlestick',
            signals=signals,
            summary=summary,
            key_levels={},
            metadata={
                'patterns_checked': len(self.PATTERN_FUNCTIONS),
                'min_strength': self.min_strength
            },
            confidence=confidence
        )
    
    def get_min_data_length(self) -> int:
        return 10  # 蜡烛图形态至少需要10根K线
    
    def _extract_candlestick_points(
        self, 
        func_name: str, 
        pattern_name: str, 
        index: int, 
        data: pd.DataFrame,
        signal_type: str
    ) -> List[dict]:
        """
        提取蜡烛图形态关键点（用于图表标注）
        
        Args:
            func_name: TA-Lib函数名
            pattern_name: 形态名称
            index: 形态所在索引
            data: OHLCV数据
            signal_type: 信号类型
        
        Returns:
            形态关键点列表
        """
        points = []
        
        try:
            # 根据形态类型提取关键点
            # 单K线形态：标注该K线
            single_candle_patterns = [
                'CDLHAMMER', 'CDLINVERTEDHAMMER', 'CDLHANGINGMAN', 
                'CDLSHOOTINGSTAR', 'CDLDOJI', 'CDLGRAVESTONEDOJI', 
                'CDLDRAGONFLYDOJI', 'CDLSPINNINGTOP', 'CDLMARUBOZU'
            ]
            
            # 双K线形态：标注两根K线
            double_candle_patterns = [
                'CDLENGULFING', 'CDLHARAMI', 'CDLHARAMICROSS', 
                'CDLPIERCING', 'CDLDARKCLOUDCOVER', 'CDL2CROWS'
            ]
            
            # 三K线形态：标注三根K线
            triple_candle_patterns = [
                'CDL3BLACKCROWS', 'CDL3WHITESOLDIERS', 'CDLMORNINGSTAR', 
                'CDLEVENINGSTAR', 'CDLMORNINGDOJISTAR', 'CDLEVENINGDOJISTAR',
                'CDL3INSIDE', 'CDL3OUTSIDE', 'CDL3LINESTRIKE'
            ]
            
            if func_name in single_candle_patterns:
                # 单K线形态：标注该K线
                points.append({
                    'name': pattern_name,
                    'index': index,
                    'price': float(data.iloc[index]['high'] if signal_type == 'buy' else data.iloc[index]['low'])
                })
            
            elif func_name in double_candle_patterns:
                # 双K线形态：标注两根K线
                if index >= 1:
                    points.append({
                        'name': f'{pattern_name}1',
                        'index': index - 1,
                        'price': float(data.iloc[index - 1]['close'])
                    })
                    points.append({
                        'name': f'{pattern_name}2',
                        'index': index,
                        'price': float(data.iloc[index]['close'])
                    })
            
            elif func_name in triple_candle_patterns:
                # 三K线形态：标注三根K线
                if index >= 2:
                    points.append({
                        'name': f'{pattern_name}1',
                        'index': index - 2,
                        'price': float(data.iloc[index - 2]['close'])
                    })
                    points.append({
                        'name': f'{pattern_name}2',
                        'index': index - 1,
                        'price': float(data.iloc[index - 1]['close'])
                    })
                    points.append({
                        'name': f'{pattern_name}3',
                        'index': index,
                        'price': float(data.iloc[index]['close'])
                    })
            
            else:
                # 其他形态：默认标注该K线
                points.append({
                    'name': pattern_name,
                    'index': index,
                    'price': float(data.iloc[index]['close'])
                })
        
        except Exception as e:
            # 提取失败，返回空列表（不影响主流程）
            pass
        
        return points
    
    def _get_pattern_explanation(self, func_name: str, pattern_name: str, signal_type: str) -> str:
        """
        获取形态的详细解释
        
        Args:
            func_name: TA-Lib函数名
            pattern_name: 形态名称
            signal_type: 信号类型
        
        Returns:
            str: 形态解释
        """
        explanations = {
            # 看跌形态
            'CDL3BLACKCROWS': '连续三根大阴线，每根开盘价在前一根实体内，收盘价创新低，强烈看跌信号',
            'CDLDARKCLOUDCOVER': '阳线后出现阴线，开盘高于前日最高，收盘深入前日实体，上涨受阻',
            'CDLEVENINGSTAR': '三根K线组合，中间为十字星，预示上涨趋势反转',
            'CDLEVENINGDOJISTAR': '黄昏之星的变体，中间为十字星，反转信号更强',
            'CDLHANGINGMAN': '小实体，长下影线，出现在上涨末期，警示见顶',
            'CDLSHOOTINGSTAR': '小实体，长上影线，出现在上涨末期，上攻受阻',
            
            # 看涨形态
            'CDL3WHITESOLDIERS': '连续三根大阳线，每根开盘价在前一根实体内，收盘价创新高，强烈看涨信号',
            'CDLMORNINGSTAR': '三根K线组合，中间为十字星，预示下跌趋势反转',
            'CDLMORNINGDOJISTAR': '早晨之星的变体，中间为十字星，反转信号更强',
            'CDLHAMMER': '小实体，长下影线，出现在下跌末期，预示见底',
            'CDLINVERTEDHAMMER': '小实体，长上影线，出现在下跌末期，试探性上攻',
            'CDLPIERCING': '阴线后出现阳线，开盘低于前日最低，收盘深入前日实体，下跌受阻',
        }
        
        signal_direction = '看跌' if signal_type == 'sell' else '看涨'
        return explanations.get(func_name, f'{pattern_name}是经典的K线形态，{signal_direction}信号')
