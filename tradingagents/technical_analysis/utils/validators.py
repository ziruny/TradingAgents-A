"""
数据验证工具
"""

import pandas as pd
from typing import List


def validate_ohlcv_data(data: pd.DataFrame, required_columns: List[str] = None) -> bool:
    """
    验证 OHLCV 数据的完整性
    
    Args:
        data: 数据 DataFrame
        required_columns: 必需的列名列表
    
    Returns:
        bool: 数据是否有效
    """
    if required_columns is None:
        required_columns = ['date', 'open', 'high', 'low', 'close', 'volume']
    
    # 检查必需列是否存在
    if not all(col in data.columns for col in required_columns):
        missing_cols = [col for col in required_columns if col not in data.columns]
        raise ValueError(f"缺少必需的列: {missing_cols}")
    
    # 检查数据是否为空
    if len(data) == 0:
        raise ValueError("数据为空")
    
    # 检查是否有空值
    null_cols = data[required_columns].columns[data[required_columns].isnull().any()].tolist()
    if null_cols:
        raise ValueError(f"以下列包含空值: {null_cols}")
    
    # 检查价格数据的合理性
    if (data['high'] < data['low']).any():
        raise ValueError("存在最高价低于最低价的数据")
    
    if (data['high'] < data['open']).any() or (data['high'] < data['close']).any():
        raise ValueError("存在最高价低于开盘价或收盘价的数据")
    
    if (data['low'] > data['open']).any() or (data['low'] > data['close']).any():
        raise ValueError("存在最低价高于开盘价或收盘价的数据")
    
    # 检查成交量是否为负数
    if (data['volume'] < 0).any():
        raise ValueError("存在负数成交量")
    
    return True
