"""
Binance 数字货币数据提供器
提供实时价格、历史K线、24小时统计等数据
"""

import re
import requests
from typing import Optional, Dict, Any, List, Union
from datetime import datetime, date
import pandas as pd

from tradingagents.dataflows.providers.base_provider import BaseStockDataProvider
from tradingagents.utils.logging_init import get_logger

logger = get_logger("crypto.binance")


class BinanceProvider(BaseStockDataProvider):
    """
    Binance 数字货币数据提供器
    
    支持功能：
    - 实时价格查询
    - 24小时统计数据
    - 历史K线数据
    - 交易对信息
    """
    
    # Binance API 备用域名列表
    API_URLS = [
        "https://api.binance.com",
        "https://api1.binance.com",
        "https://api2.binance.com",
        "https://api3.binance.com",
        "https://data-api.binance.vision",
    ]
    
    def __init__(self):
        """初始化 Binance 提供器"""
        super().__init__("Binance")
        self.base_url = self.API_URLS[0]
        self.timeout = 8
        self.headers = {"User-Agent": "Mozilla/5.0"}
    
    async def connect(self) -> bool:
        """
        连接到 Binance API
        
        Returns:
            bool: 连接是否成功
        """
        try:
            # 测试连接
            response = requests.get(
                f"{self.base_url}/api/v3/ping",
                timeout=self.timeout,
                headers=self.headers
            )
            
            if response.status_code == 200:
                self.connected = True
                logger.info(f"✅ {self.provider_name} 连接成功")
                return True
            else:
                logger.error(f"❌ {self.provider_name} 连接失败: HTTP {response.status_code}")
                return False
                
        except Exception as e:
            logger.error(f"❌ {self.provider_name} 连接失败: {e}")
            return False
    
    def _normalize_symbol(self, symbol: str) -> str:
        """
        标准化交易对符号为 Binance 格式
        
        Args:
            symbol: 原始符号 (如: BTC-USDT, BINANCE:BTCUSDT, BTC/USDT)
            
        Returns:
            str: 标准化后的符号 (如: BTCUSDT)
        """
        s = str(symbol or "").strip().upper().replace(" ", "")
        
        # 移除交易所前缀
        if ":" in s:
            s = s.split(":", 1)[1]
        
        # 移除分隔符
        s = re.sub(r"[^A-Z0-9]", "", s)
        
        return s
    
    def _request_with_fallback(self, path: str, params: dict) -> dict:
        """
        使用备用域名进行请求
        
        Args:
            path: API 路径
            params: 请求参数
            
        Returns:
            dict: API 响应数据
            
        Raises:
            RuntimeError: 所有备用域名都失败时抛出
        """
        last_error = None
        
        for base_url in self.API_URLS:
            for attempt in range(2):  # 每个域名尝试2次
                try:
                    url = f"{base_url}{path}"
                    response = requests.get(
                        url,
                        params=params,
                        timeout=self.timeout,
                        headers=self.headers
                    )
                    
                    if response.status_code != 200:
                        raise RuntimeError(
                            f"HTTP {response.status_code}: {response.text[:200]}; "
                            f"url={url}; params={params}"
                        )
                    
                    data = response.json()
                    
                    # 检查是否为错误响应
                    if isinstance(data, dict) and ("code" in data and "msg" in data):
                        raise RuntimeError(
                            f"Binance错误响应: {data}; url={url}; params={params}"
                        )
                    
                    return data
                    
                except Exception as e:
                    last_error = e
                    logger.debug(f"请求失败 (尝试 {attempt + 1}/2): {e}")
                    continue
        
        # 所有尝试都失败
        raise RuntimeError(
            f"Binance请求失败: {last_error}; path={path}; params={params}"
        )
    
    async def get_stock_basic_info(self, symbol: str = None) -> Optional[Union[Dict[str, Any], List[Dict[str, Any]]]]:
        """
        获取交易对基础信息
        
        Args:
            symbol: 交易对符号，为空则获取所有交易对
            
        Returns:
            交易对信息字典或列表
        """
        try:
            # 获取交易所信息
            exchange_info = self._request_with_fallback("/api/v3/exchangeInfo", {})
            
            if symbol:
                # 查找特定交易对
                normalized_symbol = self._normalize_symbol(symbol)
                for s in exchange_info.get("symbols", []):
                    if s.get("symbol") == normalized_symbol:
                        return {
                            "symbol": s.get("symbol"),
                            "base_asset": s.get("baseAsset"),
                            "quote_asset": s.get("quoteAsset"),
                            "status": s.get("status"),
                            "data_source": self.provider_name.lower()
                        }
                return None
            else:
                # 返回所有交易对
                return [
                    {
                        "symbol": s.get("symbol"),
                        "base_asset": s.get("baseAsset"),
                        "quote_asset": s.get("quoteAsset"),
                        "status": s.get("status"),
                        "data_source": self.provider_name.lower()
                    }
                    for s in exchange_info.get("symbols", [])
                ]
                
        except Exception as e:
            logger.error(f"❌ 获取交易对信息失败: {e}")
            return None
    
    async def get_stock_quotes(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        获取实时行情
        
        Args:
            symbol: 交易对符号
            
        Returns:
            实时行情数据字典
        """
        try:
            normalized_symbol = self._normalize_symbol(symbol)
            
            # 获取实时价格
            price_data = self._request_with_fallback(
                "/api/v3/ticker/price",
                {"symbol": normalized_symbol}
            )
            
            # 获取24小时统计
            stats_24h = self._request_with_fallback(
                "/api/v3/ticker/24hr",
                {"symbol": normalized_symbol}
            )
            
            # 解析数据
            last_price = float(price_data.get("price")) if price_data.get("price") else None
            
            price_change_percent = None
            if stats_24h.get("priceChangePercent"):
                try:
                    price_change_percent = float(stats_24h.get("priceChangePercent"))
                except Exception:
                    pass
            
            quote_volume = None
            if stats_24h.get("quoteVolume"):
                try:
                    quote_volume = float(stats_24h.get("quoteVolume"))
                except Exception:
                    pass
            
            open_price = None
            high_price = None
            low_price = None
            
            try:
                open_price = float(stats_24h.get("openPrice")) if stats_24h.get("openPrice") else None
            except Exception:
                pass
            
            try:
                high_price = float(stats_24h.get("highPrice")) if stats_24h.get("highPrice") else None
            except Exception:
                pass
            
            try:
                low_price = float(stats_24h.get("lowPrice")) if stats_24h.get("lowPrice") else None
            except Exception:
                pass
            
            return {
                "symbol": normalized_symbol,
                "current_price": last_price,
                "open": open_price,
                "high": high_price,
                "low": low_price,
                "close": last_price,
                "pct_chg": price_change_percent,
                "volume": quote_volume,
                "timestamp": datetime.utcnow(),
                "data_source": self.provider_name.lower()
            }
            
        except Exception as e:
            logger.error(f"❌ 获取实时行情失败: {e}")
            return None
    
    async def get_historical_data(
        self,
        symbol: str,
        start_date: Union[str, date],
        end_date: Union[str, date] = None
    ) -> Optional[pd.DataFrame]:
        """
        获取历史K线数据
        
        Args:
            symbol: 交易对符号
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            历史数据DataFrame
        """
        try:
            normalized_symbol = self._normalize_symbol(symbol)
            
            # 转换日期为时间戳
            if isinstance(start_date, str):
                start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            else:
                start_dt = datetime.combine(start_date, datetime.min.time())
            
            if end_date:
                if isinstance(end_date, str):
                    end_dt = datetime.strptime(end_date, "%Y-%m-%d")
                else:
                    end_dt = datetime.combine(end_date, datetime.min.time())
            else:
                end_dt = datetime.now()
            
            start_ts = int(start_dt.timestamp() * 1000)
            end_ts = int(end_dt.timestamp() * 1000)
            
            # 获取K线数据
            klines = self._request_with_fallback(
                "/api/v3/klines",
                {
                    "symbol": normalized_symbol,
                    "interval": "1d",
                    "startTime": start_ts,
                    "endTime": end_ts,
                    "limit": 1000
                }
            )
            
            if not klines:
                return None
            
            # 转换为DataFrame
            df = pd.DataFrame(klines, columns=[
                "timestamp", "open", "high", "low", "close", "volume",
                "close_time", "quote_volume", "trades", "taker_buy_base",
                "taker_buy_quote", "ignore"
            ])
            
            # 数据类型转换
            df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms")
            df["date"] = df["timestamp"].dt.strftime("%Y-%m-%d")
            
            for col in ["open", "high", "low", "close", "volume", "quote_volume"]:
                df[col] = pd.to_numeric(df[col], errors="coerce")
            
            # 选择需要的列
            df = df[["date", "open", "high", "low", "close", "volume", "quote_volume"]]
            
            return df
            
        except Exception as e:
            logger.error(f"❌ 获取历史数据失败: {e}")
            return None
    
    def get_24h_stats(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        获取24小时统计数据（同步方法）
        
        Args:
            symbol: 交易对符号
            
        Returns:
            24小时统计数据字典
        """
        try:
            normalized_symbol = self._normalize_symbol(symbol)
            
            stats_24h = self._request_with_fallback(
                "/api/v3/ticker/24hr",
                {"symbol": normalized_symbol}
            )
            
            return {
                "symbol": normalized_symbol,
                "price_change": stats_24h.get("priceChange"),
                "price_change_percent": stats_24h.get("priceChangePercent"),
                "weighted_avg_price": stats_24h.get("weightedAvgPrice"),
                "prev_close_price": stats_24h.get("prevClosePrice"),
                "last_price": stats_24h.get("lastPrice"),
                "last_qty": stats_24h.get("lastQty"),
                "bid_price": stats_24h.get("bidPrice"),
                "ask_price": stats_24h.get("askPrice"),
                "open_price": stats_24h.get("openPrice"),
                "high_price": stats_24h.get("highPrice"),
                "low_price": stats_24h.get("lowPrice"),
                "volume": stats_24h.get("volume"),
                "quote_volume": stats_24h.get("quoteVolume"),
                "open_time": stats_24h.get("openTime"),
                "close_time": stats_24h.get("closeTime"),
                "count": stats_24h.get("count"),
                "data_source": self.provider_name.lower()
            }
            
        except Exception as e:
            logger.error(f"❌ 获取24小时统计失败: {e}")
            return None
    
    def format_market_data(self, symbol: str) -> str:
        """
        格式化市场数据为可读字符串
        
        Args:
            symbol: 交易对符号
            
        Returns:
            格式化的市场数据字符串
        """
        try:
            normalized_symbol = self._normalize_symbol(symbol)
            
            # 获取价格和统计数据
            price_data = self._request_with_fallback(
                "/api/v3/ticker/price",
                {"symbol": normalized_symbol}
            )
            
            stats_24h = self._request_with_fallback(
                "/api/v3/ticker/24hr",
                {"symbol": normalized_symbol}
            )
            
            last_price = float(price_data.get("price")) if price_data.get("price") else None
            price_change_percent = None
            quote_volume = None
            open_price = None
            high_price = None
            low_price = None
            
            if stats_24h.get("priceChangePercent"):
                try:
                    price_change_percent = float(stats_24h.get("priceChangePercent"))
                except Exception:
                    pass
            
            if stats_24h.get("quoteVolume"):
                try:
                    quote_volume = float(stats_24h.get("quoteVolume"))
                except Exception:
                    pass
            
            try:
                open_price = float(stats_24h.get("openPrice")) if stats_24h.get("openPrice") else None
            except Exception:
                pass
            
            try:
                high_price = float(stats_24h.get("highPrice")) if stats_24h.get("highPrice") else None
            except Exception:
                pass
            
            try:
                low_price = float(stats_24h.get("lowPrice")) if stats_24h.get("lowPrice") else None
            except Exception:
                pass
            
            # 确定货币单位
            currency = "USDT"
            if normalized_symbol.endswith("USDT"):
                currency = "USDT"
            elif normalized_symbol.endswith("USD"):
                currency = "USD"
            
            result = f"""## 数字货币市场数据

- 交易对: {normalized_symbol}
- 当前价格: {last_price} {currency}
- 24h涨跌幅: {price_change_percent}%
- 24h开盘价: {open_price} {currency}
- 24h最高价: {high_price} {currency}
- 24h最低价: {low_price} {currency}
- 24h成交额(计价货币): {quote_volume} {currency}
- 数据来源: {self.provider_name.lower()}
"""
            
            return result
            
        except Exception as e:
            logger.error(f"❌ 格式化市场数据失败: {e}")
            return f"## 数字货币市场数据\n获取失败: {e}"


# 便捷函数
def get_binance_provider() -> BinanceProvider:
    """获取 Binance 提供器实例"""
    return BinanceProvider()


async def get_crypto_market_data(symbol: str) -> Optional[Dict[str, Any]]:
    """
    获取数字货币市场数据（异步）
    
    Args:
        symbol: 交易对符号
        
    Returns:
        市场数据字典
    """
    provider = get_binance_provider()
    await provider.connect()
    return await provider.get_stock_quotes(symbol)


def get_crypto_market_data_sync(symbol: str) -> str:
    """
    获取数字货币市场数据（同步，格式化字符串）
    
    Args:
        symbol: 交易对符号
        
    Returns:
        格式化的市场数据字符串
    """
    provider = get_binance_provider()
    return provider.format_market_data(symbol)
