"""
技术分析器基类

定义所有技术分析器的统一接口。
"""

from abc import ABC, abstractmethod
from typing import Dict, Optional
import pandas as pd

from ..models.analysis_result import AnalysisResult, AnalysisSignal


class BaseAnalyzer(ABC):
    """技术分析器基类"""
    
    def __init__(self, config: Optional[Dict] = None):
        """
        初始化分析器
        
        Args:
            config: 配置参数
        """
        self.config = config or {}
        self.name = self.__class__.__name__
    
    @abstractmethod
    def analyze(self, data: pd.DataFrame) -> AnalysisResult:
        """
        执行分析
        
        Args:
            data: OHLCV数据，包含列：
                - date: 日期
                - open: 开盘价
                - high: 最高价
                - low: 最低价
                - close: 收盘价
                - volume: 成交量
        
        Returns:
            AnalysisResult: 分析结果
        """
        pass
    
    def validate_data(self, data: pd.DataFrame) -> bool:
        """
        验证数据完整性
        
        Args:
            data: OHLCV数据
        
        Returns:
            bool: 数据是否有效
        """
        required_columns = ['date', 'open', 'high', 'low', 'close', 'volume']
        
        # 检查必需列是否存在
        if not all(col in data.columns for col in required_columns):
            return False
        
        # 检查数据是否为空
        if len(data) == 0:
            return False
        
        # 检查是否有空值
        if data[required_columns].isnull().any().any():
            return False
        
        return True
    
    def get_min_data_length(self) -> int:
        """
        获取最小数据长度要求
        
        Returns:
            int: 最小数据条数
        """
        return 30  # 默认需要至少30条数据
