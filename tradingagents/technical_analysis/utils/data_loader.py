"""
数据加载工具

从 MongoDB 加载股票数据，转换为 pandas DataFrame 格式。
"""

import pandas as pd
from typing import Optional
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorDatabase


async def load_stock_data(
    db: AsyncIOMotorDatabase,
    stock_code: str,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    min_length: int = 30
) -> Optional[pd.DataFrame]:
    """
    从 MongoDB 加载股票数据
    
    Args:
        db: MongoDB 数据库实例
        stock_code: 股票代码（6位，如 "000001"）
        start_date: 开始日期（YYYY-MM-DD）
        end_date: 结束日期（YYYY-MM-DD）
        min_length: 最小数据长度
    
    Returns:
        pd.DataFrame: OHLCV 数据，包含列：
            - date: 日期
            - open: 开盘价
            - high: 最高价
            - low: 最低价
            - close: 收盘价
            - volume: 成交量
        
        如果数据不足或加载失败，返回 None
    """
    try:
        # 构建查询条件
        # ✅ 使用正确的字段名：symbol（不是 code）
        query = {'symbol': stock_code, 'period': 'daily'}
        
        if start_date or end_date:
            query['trade_date'] = {}
            if start_date:
                query['trade_date']['$gte'] = start_date
            if end_date:
                query['trade_date']['$lte'] = end_date
        
        # 查询数据（获取复权因子用于前复权计算）
        cursor = db.stock_daily_quotes.find(query).sort('trade_date', 1)
        data = await cursor.to_list(length=None)

        if not data:
            return None

        # 转换为 DataFrame
        df = pd.DataFrame(data)

        # 前复权处理：使用 adj_factor 将原始价格调整为前复权价格
        # qfq_price[t] = raw_price[t] * adj_factor[t] / adj_factor[base]
        if 'adj_factor' in df.columns:
            # 查找范围内最新的有效 adj_factor 作为基准
            base_adj = df['adj_factor'].dropna().iloc[-1] if not df['adj_factor'].dropna().empty else 1.0
            base_adj = float(base_adj) if pd.notna(base_adj) else 1.0

            for col in ['open', 'high', 'low', 'close']:
                if col in df.columns:
                    df[col] = df[col] * df['adj_factor'].fillna(base_adj) / base_adj

        # 重命名列，统一为标准格式
        df = df.rename(columns={
            'trade_date': 'date',
            'open': 'open',
            'high': 'high',
            'low': 'low',
            'close': 'close',
            'volume': 'volume'
        })
        
        # 只保留需要的列
        required_columns = ['date', 'open', 'high', 'low', 'close', 'volume']
        df = df[required_columns]
        
        # 检查数据长度
        if len(df) < min_length:
            return None
        
        # 转换日期列为 datetime 类型
        df['date'] = pd.to_datetime(df['date'])
        
        # 设置日期为索引（但保留date列）
        df = df.set_index('date', drop=False)
        
        # 确保价格和成交量是数值类型
        for col in ['open', 'high', 'low', 'close', 'volume']:
            df[col] = pd.to_numeric(df[col], errors='coerce')
        
        # 删除包含 NaN 的行
        df = df.dropna()
        
        # 再次检查数据长度
        if len(df) < min_length:
            return None
        
        return df
        
    except Exception as e:
        # 记录错误但不抛出异常
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"加载股票 {stock_code} 数据失败: {e}")
        return None
