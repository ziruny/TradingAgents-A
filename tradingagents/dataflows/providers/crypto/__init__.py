"""
数字货币数据提供器
包含 Binance 等数字货币交易所数据源
"""

# 导入 Binance 提供器
try:
    from .binance import BinanceProvider
    BINANCE_AVAILABLE = True
except ImportError:
    BinanceProvider = None
    BINANCE_AVAILABLE = False

# 默认使用 Binance 提供器
DefaultCryptoProvider = BinanceProvider

__all__ = [
    'BinanceProvider',
    'BINANCE_AVAILABLE',
    'DefaultCryptoProvider',
]
