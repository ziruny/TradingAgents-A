# 数字货币数据提供器

## 概述

本模块提供数字货币市场数据的统一接口，继承自 `BaseStockDataProvider`，支持优先级策略和自动降级机制。

## 功能特性

- 实时价格查询和24小时统计数据
- 历史K线数据获取
- 多域名备用机制（5个备用域名）
- 自动重试和错误处理

## 使用方法

### 基础使用

```python
from tradingagents.dataflows.providers.crypto.binance import BinanceProvider

# 创建提供器实例
provider = BinanceProvider()
await provider.connect()

# 获取实时行情
quotes = await provider.get_stock_quotes("BTCUSDT")

# 获取历史数据
historical = await provider.get_historical_data("BTCUSDT", "2025-01-01", "2025-01-22")
```

### 便捷函数（推荐）

```python
from tradingagents.dataflows.providers.crypto.binance import get_crypto_market_data_sync

# 同步获取格式化的市场数据
market_data = get_crypto_market_data_sync("BTCUSDT")
```

## 支持的交易对格式

支持多种格式，自动标准化为 `BTCUSDT`：
- `BTCUSDT`、`BTC-USDT`、`BTC/USDT`、`BTC_USDT`、`BINANCE:BTCUSDT`

## 数据格式

```python
# 实时行情
{
    "symbol": "BTCUSDT",
    "current_price": 42000.50,
    "open": 41500.00,
    "high": 42500.00,
    "low": 41000.00,
    "pct_chg": 1.21,
    "volume": 1234567890.00,
    "timestamp": "2025-01-22T10:30:00",
    "data_source": "binance"
}
```

## 扩展其他交易所

创建新的提供器类继承 `BaseStockDataProvider`，实现必需方法，然后在 `__init__.py` 中导出即可。

## 注意事项

- 连接超时会自动尝试备用域名
- API限流会记录警告日志
- 交易对不存在返回 None
- 建议实现缓存机制提高性能
