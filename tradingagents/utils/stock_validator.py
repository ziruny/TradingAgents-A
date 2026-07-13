#!/usr/bin/env python3
"""
股票数据预获取和验证模块
用于在分析流程开始前验证股票是否存在，并预先获取和缓存必要的数据
"""

import re
from typing import Dict, Tuple, Optional
from datetime import datetime, timedelta
import os
import json
import requests

# 导入日志模块
from tradingagents.utils.logging_manager import get_logger
logger = get_logger('stock_validator')


class StockDataPreparationResult:
    """股票数据预获取结果类"""

    def __init__(self, is_valid: bool, stock_code: str, market_type: str = "",
                 stock_name: str = "", error_message: str = "", suggestion: str = "",
                 has_historical_data: bool = False, has_basic_info: bool = False,
                 data_period_days: int = 0, cache_status: str = ""):
        self.is_valid = is_valid
        self.stock_code = stock_code
        self.market_type = market_type
        self.stock_name = stock_name
        self.error_message = error_message
        self.suggestion = suggestion
        self.has_historical_data = has_historical_data
        self.has_basic_info = has_basic_info
        self.data_period_days = data_period_days
        self.cache_status = cache_status

    def to_dict(self) -> Dict:
        """转换为字典格式"""
        return {
            'is_valid': self.is_valid,
            'stock_code': self.stock_code,
            'market_type': self.market_type,
            'stock_name': self.stock_name,
            'error_message': self.error_message,
            'suggestion': self.suggestion,
            'has_historical_data': self.has_historical_data,
            'has_basic_info': self.has_basic_info,
            'data_period_days': self.data_period_days,
            'cache_status': self.cache_status
        }


# 保持向后兼容
StockValidationResult = StockDataPreparationResult


class StockDataPreparer:
    """股票数据预获取和验证器"""

    def __init__(self, default_period_days: int = 30):
        self.timeout_seconds = 15  # 数据获取超时时间
        self.default_period_days = default_period_days  # 默认历史数据时长（天）
    
    def prepare_stock_data(self, stock_code: str, market_type: str = "auto",
                          period_days: int = None, analysis_date: str = None) -> StockDataPreparationResult:
        """
        预获取和验证股票数据

        Args:
            stock_code: 股票代码
            market_type: 市场类型 ("a_shares", "hk_stocks", "us_stocks", "crypto", "auto")
            period_days: 历史数据时长（天），默认使用类初始化时的值
            analysis_date: 分析日期，默认为今天

        Returns:
            StockDataPreparationResult: 数据准备结果
        """
        if period_days is None:
            period_days = self.default_period_days

        if analysis_date is None:
            analysis_date = datetime.now().strftime('%Y-%m-%d')

        logger.info(f"📊 [数据准备] 开始准备股票数据: {stock_code} (市场: {market_type}, 时长: {period_days}天)")

        # 1. 基本格式验证
        format_result = self._validate_format(stock_code, market_type)
        if not format_result.is_valid:
            return format_result

        # 2. 自动检测市场类型
        if market_type == "auto":
            market_type = self._detect_market_type(stock_code)
            logger.debug(f"📊 [数据准备] 自动检测市场类型: {market_type}")

        # 3. 预获取数据并验证
        return self._prepare_data_by_market(stock_code, market_type, period_days, analysis_date)
    
    def _validate_format(self, stock_code: str, market_type: str) -> StockDataPreparationResult:
        """验证股票代码格式"""
        stock_code = stock_code.strip()
        
        if not stock_code:
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=stock_code,
                error_message="股票代码不能为空",
                suggestion="请输入有效的股票代码"
            )

        if len(stock_code) > 10:
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=stock_code,
                error_message="股票代码长度不能超过10个字符",
                suggestion="请检查股票代码格式"
            )
        
        # 根据市场类型验证格式
        if market_type == "a_shares":
            if not re.match(r'^\d{6}$', stock_code):
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type="A股",  # 使用中文显示名称
                    error_message="A股代码格式错误，应为6位数字",
                    suggestion="请输入6位数字的A股代码，如：000001、600519"
                )
        elif market_type == "hk_stocks":
            stock_code_upper = stock_code.upper()
            hk_format = re.match(r'^\d{4,5}\.HK$', stock_code_upper)
            digit_format = re.match(r'^\d{4,5}$', stock_code)

            if not (hk_format or digit_format):
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type="港股",  # 使用中文显示名称
                    error_message="港股代码格式错误",
                    suggestion="请输入4-5位数字.HK格式（如：0700.HK）或4-5位数字（如：0700）"
                )
        elif market_type == "us_stocks":
            if not re.match(r'^[A-Z]{1,5}$', stock_code.upper()):
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type="美股",  # 使用中文显示名称
                    error_message="美股代码格式错误，应为1-5位字母",
                    suggestion="请输入1-5位字母的美股代码，如：AAPL、TSLA"
                )
        elif market_type == "crypto":
            # 数字货币标的允许更灵活的格式：BTC-USD / ETH-USD / BTCUSDT / BTC 等
            # 这里只做非常宽松的校验，避免误伤；实际可用性由数据源决定。
            if not re.match(r'^[A-Z0-9\-\.]{2,15}$', stock_code.upper()):
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type="数字货币",  # 使用中文显示名称
                    error_message="数字货币代码格式错误",
                    suggestion="请输入如 BTC-USD、ETH-USD、BTCUSDT 等格式"
                )
        
        return StockDataPreparationResult(
            is_valid=True,
            stock_code=stock_code,
            market_type=market_type
        )
    
    def _detect_market_type(self, stock_code: str) -> str:
        """自动检测市场类型"""
        stock_code = stock_code.strip().upper()
        
        # A股：6位数字
        if re.match(r'^\d{6}$', stock_code):
            return "a_shares"
        
        # 港股：4-5位数字.HK 或 纯4-5位数字
        if re.match(r'^\d{4,5}\.HK$', stock_code) or re.match(r'^\d{4,5}$', stock_code):
            return "hk_stocks"
        
        # 美股：1-5位字母
        if re.match(r'^[A-Z]{1,5}$', stock_code):
            return "us_stocks"
        
        return "unknown"

    def _get_hk_network_limitation_suggestion(self) -> str:
        """获取港股网络限制的详细建议"""
        suggestions = [
            "🌐 港股数据获取受到网络API限制，这是常见的临时问题",
            "",
            "💡 解决方案：",
            "1. 等待5-10分钟后重试（API限制通常会自动解除）",
            "2. 检查网络连接是否稳定",
            "3. 如果是知名港股（如腾讯0700.HK、阿里9988.HK），代码格式通常正确",
            "4. 可以尝试使用其他时间段进行分析",
            "",
            "📋 常见港股代码格式：",
            "• 腾讯控股：0700.HK",
            "• 阿里巴巴：9988.HK",
            "• 美团：3690.HK",
            "• 小米集团：1810.HK",
            "",
            "⏰ 建议稍后重试，或联系技术支持获取帮助"
        ]
        return "\n".join(suggestions)

    def _extract_hk_stock_name(self, stock_info, stock_code: str) -> str:
        """从港股信息中提取股票名称，支持多种格式"""
        if not stock_info:
            return "未知"

        # 处理不同类型的返回值
        if isinstance(stock_info, dict):
            # 如果是字典，尝试从常见字段提取名称
            name_fields = ['name', 'longName', 'shortName', 'companyName', '公司名称', '股票名称']
            for field in name_fields:
                if field in stock_info and stock_info[field]:
                    name = str(stock_info[field]).strip()
                    if name and name != "未知":
                        return name

            # 如果字典包含有效信息但没有名称字段，使用股票代码
            if len(stock_info) > 0:
                return stock_code
            return "未知"

        # 转换为字符串处理
        stock_info_str = str(stock_info)

        # 方法1: 标准格式 "公司名称: XXX"
        if "公司名称:" in stock_info_str:
            lines = stock_info_str.split('\n')
            for line in lines:
                if "公司名称:" in line:
                    name = line.split(':')[1].strip()
                    if name and name != "未知":
                        return name

        # 方法2: Yahoo Finance格式检测
        # 日志显示: "✅ Yahoo Finance成功获取港股信息: 0700.HK -> TENCENT"
        if "Yahoo Finance成功获取港股信息" in stock_info_str:
            # 从日志中提取名称
            if " -> " in stock_info_str:
                parts = stock_info_str.split(" -> ")
                if len(parts) > 1:
                    name = parts[-1].strip()
                    if name and name != "未知":
                        return name

        # 方法3: 检查是否包含常见的公司名称关键词
        company_indicators = [
            "Limited", "Ltd", "Corporation", "Corp", "Inc", "Group",
            "Holdings", "Company", "Co", "集团", "控股", "有限公司"
        ]

        lines = stock_info_str.split('\n')
        for line in lines:
            line = line.strip()
            if any(indicator in line for indicator in company_indicators):
                # 尝试提取公司名称
                if ":" in line:
                    potential_name = line.split(':')[-1].strip()
                    if potential_name and len(potential_name) > 2:
                        return potential_name
                elif len(line) > 2 and len(line) < 100:  # 合理的公司名称长度
                    return line

        # 方法4: 如果信息看起来有效但无法解析名称，使用股票代码
        if len(stock_info_str) > 50 and "❌" not in stock_info_str:
            # 信息看起来有效，但无法解析名称，使用代码作为名称
            return stock_code

        return "未知"

    def _prepare_data_by_market(self, stock_code: str, market_type: str,
                               period_days: int, analysis_date: str) -> StockDataPreparationResult:
        """根据市场类型预获取数据"""
        # 市场类型显示名称映射
        market_display_names = {
            "a_shares": "A股",
            "hk_stocks": "港股",
            "us_stocks": "美股",
            "crypto": "数字货币"
        }
        market_display = market_display_names.get(market_type, market_type)
        
        logger.debug(f"📊 [数据准备] 开始为{market_display}股票{stock_code}准备数据")

        try:
            if market_type == "a_shares":
                return self._prepare_china_stock_data(stock_code, period_days, analysis_date)
            elif market_type == "hk_stocks":
                return self._prepare_hk_stock_data(stock_code, period_days, analysis_date)
            elif market_type == "us_stocks":
                return self._prepare_us_stock_data(stock_code, period_days, analysis_date)
            elif market_type == "crypto":
                return self._prepare_crypto_data(stock_code, period_days, analysis_date)
            else:
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type=market_display,  # 使用中文显示名称
                    error_message=f"不支持的市场类型: {market_display}",
                    suggestion="请选择有效的市场类型（A股/港股/美股/数字货币）"
                )
        except Exception as e:
            logger.error(f"❌ [数据准备] 数据准备异常: {e}")
            # 市场类型显示名称映射
            market_display_names = {
                "a_shares": "A股",
                "hk_stocks": "港股",
                "us_stocks": "美股",
                "crypto": "数字货币"
            }
            market_display = market_display_names.get(market_type, market_type)
            
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=stock_code,
                market_type=market_display,  # 使用中文显示名称
                error_message=f"数据准备过程中发生错误: {str(e)}",
                suggestion="请检查网络连接或稍后重试"
            )

    async def _prepare_data_by_market_async(self, stock_code: str, market_type: str,
                                           period_days: int, analysis_date: str) -> StockDataPreparationResult:
        """根据市场类型异步预获取数据"""
        # 市场类型显示名称映射
        market_display_names = {
            "a_shares": "A股",
            "hk_stocks": "港股",
            "us_stocks": "美股",
            "crypto": "数字货币"
        }
        market_display = market_display_names.get(market_type, market_type)
        
        logger.debug(f"📊 [数据准备-异步] 开始为{market_display}股票{stock_code}准备数据")

        try:
            if market_type == "a_shares":
                return await self._prepare_china_stock_data_async(stock_code, period_days, analysis_date)
            elif market_type == "hk_stocks":
                return self._prepare_hk_stock_data(stock_code, period_days, analysis_date)
            elif market_type == "us_stocks":
                return self._prepare_us_stock_data(stock_code, period_days, analysis_date)
            elif market_type == "crypto":
                # 在线 Finnhub 请求可能阻塞，放到线程里跑
                import asyncio
                return await asyncio.to_thread(self._prepare_crypto_data, stock_code, period_days, analysis_date)
            else:
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type=market_display,  # 使用中文显示名称
                    error_message=f"不支持的市场类型: {market_display}",
                    suggestion="请选择有效的市场类型（A股/港股/美股/数字货币）"
                )
        except Exception as e:
            logger.error(f"❌ [数据准备-异步] 数据准备异常: {e}")
            # 市场类型显示名称映射
            market_display_names = {
                "a_shares": "A股",
                "hk_stocks": "港股",
                "us_stocks": "美股",
                "crypto": "数字货币"
            }
            market_display = market_display_names.get(market_type, market_type)
            
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=stock_code,
                market_type=market_display,  # 使用中文显示名称
                error_message=f"数据准备过程中发生错误: {str(e)}",
                suggestion="请检查网络连接或稍后重试"
            )

    @staticmethod
    def _normalize_crypto_symbol_to_finnhub(raw: str) -> str:
        """将用户输入（例如 BTCUSDT）映射为 Finnhub crypto symbol（仅 BINANCE）。"""
        s = str(raw or "").strip().upper().replace(" ", "")
        if not s:
            return ""
        # 若用户已经传入 FINNHUB 的完整符号（含交易所前缀），直接使用
        if ":" in s:
            return s
        # 仅支持 BINANCE，默认拼接
        return f"BINANCE:{s}"

    @staticmethod
    def _extract_crypto_base_symbol(raw: str) -> str:
        """从 BTCUSDT / BINANCE:BTCUSDT 提取 base coin（用于关键词过滤新闻）。"""
        s = str(raw or "").strip().upper()
        if ":" in s:
            s = s.split(":", 1)[1]
        # 简单处理常见 quote
        for quote in ("USDT", "USD", "USDC", "BTC", "ETH"):
            if s.endswith(quote) and len(s) > len(quote):
                return s[: -len(quote)]
        return s

    def _finnhub_get(self, path: str, params: Dict[str, str]) -> Dict:
        token = os.getenv("FINNHUB_API_KEY")
        if not token:
            raise RuntimeError("FINNHUB_API_KEY 未配置")

        url = f"https://finnhub.io/api/v1{path}"
        p = dict(params)
        p["token"] = token

        resp = requests.get(url, params=p, timeout=self.timeout_seconds)
        if resp.status_code != 200:
            raise RuntimeError(f"Finnhub HTTP {resp.status_code}: {resp.text[:200]}")
        try:
            return resp.json()
        except Exception:
            return json.loads(resp.text)

    @staticmethod
    def _normalize_crypto_symbol_to_binance(raw: str) -> str:
        """将用户输入（例如 BTCUSDT / BINANCE:BTCUSDT）映射为 Binance 交易对（仅 BINANCE）。"""
        s = str(raw or "").strip().upper().replace(" ", "")
        if ":" in s:
            s = s.split(":", 1)[1]
        # Binance 的 symbol 通常为纯字母数字
        s = re.sub(r"[^A-Z0-9]", "", s)
        return s

    def _binance_get_klines(self, symbol: str, interval: str, start_ms: int, end_ms: int, limit: int = 1000):
        urls = [
            "https://api.binance.com/api/v3/klines",
            # Binance 官方镜像域名（某些网络环境下 api.binance.com 可能被重置/拦截）
            "https://data-api.binance.vision/api/v3/klines",
        ]
        params = {
            "symbol": symbol,
            "interval": interval,
            "startTime": start_ms,
            "endTime": end_ms,
            "limit": limit,
        }

        last_err: Exception | None = None
        for url in urls:
            # 简单重试（Connection reset by peer 常见为网络抖动/拦截）
            for _ in range(2):
                try:
                    resp = requests.get(url, params=params, timeout=self.timeout_seconds)
                    if resp.status_code != 200:
                        raise RuntimeError(f"Binance HTTP {resp.status_code}: {resp.text[:200]}")
                    return resp.json()
                except Exception as e:
                    last_err = e
                    continue

        raise RuntimeError(
            f"Binance K线接口请求失败（已尝试多个域名）: {last_err}. "
            f"可能原因：网络拦截/代理配置/公司网络限制。"
        )

    def _prepare_crypto_data(self, stock_code: str, period_days: int, analysis_date: str) -> StockDataPreparationResult:
        """获取数字货币K线+市场新闻。

        K线优先尝试 Finnhub（若权限/套餐不足导致403，则自动降级到 Binance 公共K线接口，无需 API Key）。
        新闻仍然 best-effort 走 Finnhub /news?category=crypto，失败则跳过，不中断分析。
        """
        raw = str(stock_code or "").strip().upper()
        finnhub_symbol = self._normalize_crypto_symbol_to_finnhub(raw)
        base = self._extract_crypto_base_symbol(raw)

        if not finnhub_symbol:
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=raw,
                market_type="数字货币",
                error_message="数字货币代码不能为空",
                suggestion="请输入如 BTCUSDT 的交易对"
            )

        # 时间范围：使用 analysis_date 作为 to（当天 23:59:59），from 回溯 period_days
        try:
            end_dt = datetime.strptime(analysis_date, "%Y-%m-%d")
            end_dt = end_dt.replace(hour=23, minute=59, second=59)
        except Exception:
            end_dt = datetime.now()
        start_dt = end_dt - timedelta(days=max(1, int(period_days or 30)))

        to_ts = int(end_dt.timestamp())
        from_ts = int(start_dt.timestamp())

        # 1) K线（必须成功）
        candles = None
        try:
            # 使用 60 分钟 K 线，兼顾长度与 API 次数
            candles = self._finnhub_get(
                "/crypto/candle",
                {
                    "symbol": finnhub_symbol,
                    "resolution": "60",
                    "from": str(from_ts),
                    "to": str(to_ts),
                },
            )
        except Exception as e:
            # Finnhub 免费Key可能对 crypto/candle 直接 403，无访问权限。
            msg = str(e)
            if "Finnhub HTTP 403" in msg or "don't have access" in msg.lower() or "dont have access" in msg.lower():
                try:
                    binance_symbol = self._normalize_crypto_symbol_to_binance(raw)
                    if not binance_symbol:
                        raise RuntimeError("无法解析 Binance 交易对")

                    # 60分钟K线：Binance interval=1h，时间戳为毫秒
                    klines = self._binance_get_klines(
                        symbol=binance_symbol,
                        interval="1h",
                        start_ms=from_ts * 1000,
                        end_ms=to_ts * 1000,
                        limit=1000,
                    )

                    if not isinstance(klines, list) or not klines:
                        raise RuntimeError("Binance 返回空K线")

                    # 转换为 Finnhub candle 结构，方便复用后续逻辑
                    candles = {
                        "s": "ok",
                        "t": [int(k[0] / 1000) for k in klines],
                        "o": [float(k[1]) for k in klines],
                        "h": [float(k[2]) for k in klines],
                        "l": [float(k[3]) for k in klines],
                        "c": [float(k[4]) for k in klines],
                        "v": [float(k[5]) for k in klines],
                    }
                    logger.info(f"✅ [CRYPTO] Finnhub无权限，已降级使用 Binance K线: {binance_symbol}")
                except Exception as be:
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=raw,
                        market_type="数字货币",
                        error_message=f"无法获取 {finnhub_symbol} 的K线数据: {e}; Binance降级也失败: {be}",
                        suggestion="请检查网络连接，或确认交易对是否存在（如 BTCUSDT）"
                    )
            else:
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=raw,
                    market_type="数字货币",
                    error_message=f"无法获取 {finnhub_symbol} 的K线数据: {e}",
                    suggestion="请检查网络连接或稍后重试"
                )

        status = str((candles or {}).get("s") or "").lower()
        if status != "ok" or not (candles.get("t") and candles.get("c")):
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=raw,
                market_type="数字货币",
                error_message=f"Finnhub 返回无数据: status={candles.get('s')}",
                suggestion="请确认交易对是否存在（默认 BINANCE），例如 BTCUSDT"
            )

        # 2) 新闻（允许失败，自动降级）
        news_ok = False
        news_hint = ""
        try:
            news = self._finnhub_get("/news", {"category": "crypto"})
            if isinstance(news, list) and news:
                # 关键词过滤（尽量与当前标的相关）
                keywords = {base, finnhub_symbol, raw}
                filtered = []
                for item in news:
                    text = f"{item.get('headline','')} {item.get('summary','')} {item.get('related','')}".upper()
                    if any(k and k in text for k in keywords):
                        filtered.append(item)
                    if len(filtered) >= 10:
                        break
                # 若过滤后为空，则退回取前 N 条（市场新闻）
                if not filtered:
                    filtered = news[:10]
                news_ok = True
                news_hint = f"新闻获取成功（{len(filtered)} 条）"
            else:
                news_hint = "新闻返回为空"
        except Exception as e:
            # 免费档/限流/权限都走降级
            news_hint = f"新闻获取失败（已跳过）: {e}"

        cache_status = "K线已获取; " + (news_hint or "")
        return StockDataPreparationResult(
            is_valid=True,
            stock_code=raw,
            market_type="数字货币",
            stock_name=base or raw,
            has_historical_data=True,
            has_basic_info=True,
            data_period_days=int(period_days or 30),
            cache_status=cache_status.strip()
        )

    def _prepare_china_stock_data(self, stock_code: str, period_days: int,
                                 analysis_date: str) -> StockDataPreparationResult:
        """预获取A股数据，包含数据库检查和自动同步"""
        logger.info(f"📊 [A股数据] 开始准备{stock_code}的数据 (时长: {period_days}天)")

        # 计算日期范围（使用扩展后的日期范围，与get_china_stock_data_unified保持一致）
        end_date = datetime.strptime(analysis_date, '%Y-%m-%d')

        # 获取配置的回溯天数（与get_china_stock_data_unified保持一致）
        from app.core.config import settings
        lookback_days = getattr(settings, 'MARKET_ANALYST_LOOKBACK_DAYS', 365)

        # 使用扩展后的日期范围进行数据检查和同步
        extended_start_date = end_date - timedelta(days=lookback_days)
        extended_start_date_str = extended_start_date.strftime('%Y-%m-%d')
        end_date_str = end_date.strftime('%Y-%m-%d')

        logger.info(f"📅 [A股数据] 实际数据范围: {extended_start_date_str} 到 {end_date_str} ({lookback_days}天)")

        has_historical_data = False
        has_basic_info = False
        stock_name = "未知"
        cache_status = ""
        data_synced = False

        try:
            # 1. 检查数据库中的数据是否存在和最新
            logger.debug(f"📊 [A股数据] 检查数据库中{stock_code}的数据...")
            db_check_result = self._check_database_data(stock_code, extended_start_date_str, end_date_str)

            # 2. 如果数据不存在或不是最新，自动触发同步
            if not db_check_result["has_data"] or not db_check_result["is_latest"]:
                logger.warning(f"⚠️ [A股数据] 数据库数据不完整: {db_check_result['message']}")
                logger.info(f"🔄 [A股数据] 自动触发数据同步: {stock_code}")

                # 使用扩展后的日期范围进行同步
                sync_result = self._trigger_data_sync_sync(stock_code, extended_start_date_str, end_date_str)
                if sync_result["success"]:
                    logger.info(f"✅ [A股数据] 数据同步成功: {sync_result['message']}")
                    data_synced = True
                    cache_status += "数据已同步; "
                else:
                    logger.warning(f"⚠️ [A股数据] 数据同步失败: {sync_result['message']}")
                    # 继续尝试从API获取数据
            else:
                logger.info(f"✅ [A股数据] 数据库数据检查通过: {db_check_result['message']}")
                cache_status += "数据库数据最新; "

            # 3. 获取基本信息
            logger.debug(f"📊 [A股数据] 获取{stock_code}基本信息...")
            from tradingagents.dataflows.interface import get_china_stock_info_unified

            stock_info = get_china_stock_info_unified(stock_code)

            if stock_info and "❌" not in stock_info and "未能获取" not in stock_info:
                # 解析股票名称
                if "股票名称:" in stock_info:
                    lines = stock_info.split('\n')
                    for line in lines:
                        if "股票名称:" in line:
                            stock_name = line.split(':')[1].strip()
                            break

                # 检查是否为有效的股票名称
                if stock_name != "未知" and not stock_name.startswith(f"股票{stock_code}"):
                    has_basic_info = True
                    logger.info(f"✅ [A股数据] 基本信息获取成功: {stock_code} - {stock_name}")
                    cache_status += "基本信息已缓存; "
                else:
                    logger.warning(f"⚠️ [A股数据] 基本信息无效: {stock_code}")
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=stock_code,
                        market_type="A股",
                        error_message=f"股票代码 {stock_code} 不存在或信息无效",
                        suggestion="请检查股票代码是否正确，或确认该股票是否已上市"
                    )
            else:
                logger.warning(f"⚠️ [A股数据] 无法获取基本信息: {stock_code}")
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type="A股",
                    error_message=f"无法获取股票 {stock_code} 的基本信息",
                    suggestion="请检查股票代码是否正确，或确认该股票是否已上市"
                )

            # 4. 获取历史数据（使用扩展后的日期范围）
            logger.debug(f"📊 [A股数据] 获取{stock_code}历史数据 ({extended_start_date_str} 到 {end_date_str})...")
            from tradingagents.dataflows.interface import get_china_stock_data_unified

            historical_data = get_china_stock_data_unified(stock_code, extended_start_date_str, end_date_str)

            if historical_data and "❌" not in historical_data and "获取失败" not in historical_data:
                # 更宽松的数据有效性检查
                data_indicators = [
                    "开盘价", "收盘价", "最高价", "最低价", "成交量",
                    "open", "close", "high", "low", "volume",
                    "日期", "date", "时间", "time",
                    "trade_date", "code", "symbol"  # 添加更多可能的字段
                ]

                # 放宽验证条件：只要数据长度合理且包含任意关键字段即可
                has_valid_data = (
                    len(historical_data) > 20 and  # 进一步降低长度要求
                    any(indicator in historical_data for indicator in data_indicators)
                )

                if has_valid_data:
                    has_historical_data = True
                    logger.info(f"✅ [A股数据] 历史数据获取成功: {stock_code} ({lookback_days}天)")
                    cache_status += f"历史数据已缓存({lookback_days}天); "
                else:
                    logger.warning(f"⚠️ [A股数据] 历史数据验证失败: {stock_code}")
                    logger.warning(f"🔍 [A股数据] 数据长度: {len(historical_data)}")
                    logger.warning(f"🔍 [A股数据] 数据预览: {historical_data[:300]}...")
                    
                    # 即使验证失败，如果数据不为空，也认为是有效的（降级处理）
                    if len(historical_data) > 10:
                        logger.info(f"⚠️ [A股数据] 使用降级验证，接受数据: {stock_code}")
                        has_historical_data = True
                        cache_status += f"历史数据已缓存(降级验证); "
                    else:
                        return StockDataPreparationResult(
                            is_valid=False,
                            stock_code=stock_code,
                            market_type="A股",
                            stock_name=stock_name,
                            has_basic_info=has_basic_info,
                            error_message=f"股票 {stock_code} 的历史数据无效或不足",
                            suggestion="该股票可能为新上市股票或数据源暂时不可用，请稍后重试"
                        )
            else:
                logger.warning(f"⚠️ [A股数据] 无法获取历史数据: {stock_code}")
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type="A股",
                    stock_name=stock_name,
                    has_basic_info=has_basic_info,
                    error_message=f"无法获取股票 {stock_code} 的历史数据",
                    suggestion="请检查网络连接或数据源配置，或稍后重试"
                )

            # 5. 数据准备成功
            logger.info(f"🎉 [A股数据] 数据准备完成: {stock_code} - {stock_name}")
            return StockDataPreparationResult(
                is_valid=True,
                stock_code=stock_code,
                market_type="A股",
                stock_name=stock_name,
                has_historical_data=has_historical_data,
                has_basic_info=has_basic_info,
                data_period_days=lookback_days,  # 使用实际的数据天数
                cache_status=cache_status.rstrip('; ')
            )

        except Exception as e:
            logger.error(f"❌ [A股数据] 数据准备失败: {e}")
            import traceback
            logger.debug(f"详细错误: {traceback.format_exc()}")
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=stock_code,
                market_type="A股",
                stock_name=stock_name,
                has_basic_info=has_basic_info,
                has_historical_data=has_historical_data,
                error_message=f"数据准备失败: {str(e)}",
                suggestion="请检查网络连接或数据源配置"
            )

    async def _prepare_china_stock_data_async(self, stock_code: str, period_days: int,
                                             analysis_date: str) -> StockDataPreparationResult:
        """预获取A股数据（异步版本），包含数据库检查和自动同步"""
        logger.info(f"📊 [A股数据-异步] 开始准备{stock_code}的数据 (时长: {period_days}天)")

        # 计算日期范围
        end_date = datetime.strptime(analysis_date, '%Y-%m-%d')
        from app.core.config import settings
        lookback_days = getattr(settings, 'MARKET_ANALYST_LOOKBACK_DAYS', 365)
        extended_start_date = end_date - timedelta(days=lookback_days)
        extended_start_date_str = extended_start_date.strftime('%Y-%m-%d')
        end_date_str = end_date.strftime('%Y-%m-%d')

        logger.info(f"📅 [A股数据-异步] 实际数据范围: {extended_start_date_str} 到 {end_date_str} ({lookback_days}天)")

        has_historical_data = False
        has_basic_info = False
        stock_name = "未知"
        cache_status = ""

        try:
            # 1. 检查数据库中的数据是否存在和最新
            logger.debug(f"📊 [A股数据-异步] 检查数据库中{stock_code}的数据...")
            db_check_result = self._check_database_data(stock_code, extended_start_date_str, end_date_str)

            # 2. 如果数据不存在或不是最新，自动触发同步（使用异步方法）
            if not db_check_result["has_data"] or not db_check_result["is_latest"]:
                logger.warning(f"⚠️ [A股数据-异步] 数据库数据不完整: {db_check_result['message']}")
                logger.info(f"🔄 [A股数据-异步] 自动触发数据同步: {stock_code}")

                # 🔥 使用异步方法同步数据
                sync_result = await self._trigger_data_sync_async(stock_code, extended_start_date_str, end_date_str)
                if sync_result["success"]:
                    logger.info(f"✅ [A股数据-异步] 数据同步成功: {sync_result['message']}")
                    cache_status += "数据已同步; "
                else:
                    logger.warning(f"⚠️ [A股数据-异步] 数据同步失败: {sync_result['message']}")
            else:
                logger.info(f"✅ [A股数据-异步] 数据库数据检查通过: {db_check_result['message']}")
                cache_status += "数据库数据最新; "

            # 3. 获取基本信息（同步操作）
            logger.debug(f"📊 [A股数据-异步] 获取{stock_code}基本信息...")
            from tradingagents.dataflows.interface import get_china_stock_info_unified
            stock_info = get_china_stock_info_unified(stock_code)

            if stock_info and "❌" not in stock_info and "未能获取" not in stock_info:
                if "股票名称:" in stock_info:
                    lines = stock_info.split('\n')
                    for line in lines:
                        if "股票名称:" in line:
                            stock_name = line.split(':')[1].strip()
                            break

                if stock_name != "未知" and not stock_name.startswith(f"股票{stock_code}"):
                    has_basic_info = True
                    logger.info(f"✅ [A股数据-异步] 基本信息获取成功: {stock_code} - {stock_name}")
                    cache_status += "基本信息已缓存; "

            # 4. 获取历史数据（同步操作）
            logger.debug(f"📊 [A股数据-异步] 获取{stock_code}历史数据...")
            from tradingagents.dataflows.interface import get_china_stock_data_unified
            historical_data = get_china_stock_data_unified(stock_code, extended_start_date_str, end_date_str)

            if historical_data and "❌" not in historical_data and "获取失败" not in historical_data:
                data_indicators = [
                    "开盘价", "收盘价", "最高价", "最低价", "成交量",
                    "open", "close", "high", "low", "volume",
                    "trade_date", "code", "symbol"
                ]
                has_valid_data = (
                    len(historical_data) > 20 and
                    any(indicator in historical_data for indicator in data_indicators)
                )

                if has_valid_data:
                    has_historical_data = True
                    logger.info(f"✅ [A股数据-异步] 历史数据获取成功: {stock_code}")
                    cache_status += f"历史数据已缓存({lookback_days}天); "
                else:
                    # 降级处理
                    if len(historical_data) > 10:
                        logger.info(f"⚠️ [A股数据-异步] 使用降级验证: {stock_code}")
                        has_historical_data = True
                        cache_status += f"历史数据已缓存(降级); "
                    else:
                        return StockDataPreparationResult(
                            is_valid=False,
                            stock_code=stock_code,
                            market_type="A股",
                            stock_name=stock_name,
                            has_basic_info=has_basic_info,
                            error_message=f"股票 {stock_code} 的历史数据无效或不足",
                            suggestion="该股票可能为新上市股票或数据源暂时不可用，请稍后重试"
                    )
            else:
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=stock_code,
                    market_type="A股",
                    stock_name=stock_name,
                    has_basic_info=has_basic_info,
                    error_message=f"无法获取股票 {stock_code} 的历史数据",
                    suggestion="请检查网络连接或数据源配置，或稍后重试"
                )

            # 5. 数据准备成功
            logger.info(f"🎉 [A股数据-异步] 数据准备完成: {stock_code} - {stock_name}")
            return StockDataPreparationResult(
                is_valid=True,
                stock_code=stock_code,
                market_type="A股",
                stock_name=stock_name,
                has_historical_data=has_historical_data,
                has_basic_info=has_basic_info,
                data_period_days=lookback_days,
                cache_status=cache_status.rstrip('; ')
            )

        except Exception as e:
            logger.error(f"❌ [A股数据-异步] 数据准备失败: {e}")
            import traceback
            logger.debug(f"详细错误: {traceback.format_exc()}")
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=stock_code,
                market_type="A股",
                stock_name=stock_name,
                has_basic_info=has_basic_info,
                has_historical_data=has_historical_data,
                error_message=f"数据准备失败: {str(e)}",
                suggestion="请检查网络连接或数据源配置"
            )

    def _check_database_data(self, stock_code: str, start_date: str, end_date: str) -> Dict:
        """
        检查数据库中的数据是否存在和最新

        Returns:
            Dict: {
                "has_data": bool,  # 是否有数据
                "is_latest": bool,  # 是否最新（包含最近交易日）
                "record_count": int,  # 记录数
                "latest_date": str,  # 最新数据日期
                "message": str  # 检查结果消息
            }
        """
        try:
            from tradingagents.dataflows.cache.mongodb_cache_adapter import get_mongodb_cache_adapter

            adapter = get_mongodb_cache_adapter()
            if not adapter.use_app_cache or adapter.db is None:
                return {
                    "has_data": False,
                    "is_latest": False,
                    "record_count": 0,
                    "latest_date": None,
                    "message": "MongoDB缓存未启用"
                }

            # 查询数据库中的历史数据
            df = adapter.get_historical_data(stock_code, start_date, end_date)

            if df is None or df.empty:
                return {
                    "has_data": False,
                    "is_latest": False,
                    "record_count": 0,
                    "latest_date": None,
                    "message": "数据库中没有数据"
                }

            # 检查数据量
            record_count = len(df)

            # 获取最新数据日期
            if 'trade_date' in df.columns:
                latest_date = df['trade_date'].max()
            elif 'date' in df.columns:
                latest_date = df['date'].max()
            else:
                latest_date = None

            # 检查是否包含最近的交易日
            from datetime import datetime, timedelta
            today = datetime.now()

            # 获取最近的交易日（考虑周末）
            recent_trade_date = today
            for i in range(5):  # 最多回溯5天
                check_date = today - timedelta(days=i)
                if check_date.weekday() < 5:  # 周一到周五
                    recent_trade_date = check_date
                    break

            recent_trade_date_str = recent_trade_date.strftime('%Y-%m-%d')

            # 判断数据是否最新（允许1天的延迟）
            is_latest = False
            if latest_date:
                latest_date_str = str(latest_date)[:10]  # 取前10个字符 YYYY-MM-DD
                latest_dt = datetime.strptime(latest_date_str, '%Y-%m-%d')
                days_diff = (recent_trade_date - latest_dt).days
                is_latest = days_diff <= 1  # 允许1天延迟

            message = f"找到{record_count}条记录，最新日期: {latest_date}"
            if not is_latest:
                message += f"（需要更新到{recent_trade_date_str}）"

            return {
                "has_data": True,
                "is_latest": is_latest,
                "record_count": record_count,
                "latest_date": str(latest_date) if latest_date else None,
                "message": message
            }

        except Exception as e:
            logger.error(f"❌ [数据检查] 检查数据库数据失败: {e}")
            return {
                "has_data": False,
                "is_latest": False,
                "record_count": 0,
                "latest_date": None,
                "message": f"检查失败: {str(e)}"
            }

    def _trigger_data_sync_sync(self, stock_code: str, start_date: str, end_date: str) -> Dict:
        """
        触发数据同步（同步包装器）
        在同步上下文中调用异步同步方法

        🔥 兼容 asyncio.to_thread() 调用：
        - 如果在 asyncio.to_thread() 创建的线程中运行，创建新的事件循环
        - 避免 "attached to a different loop" 错误
        """
        import asyncio

        try:
            # 🔥 检测是否有正在运行的事件循环
            # 如果有，说明我们在 asyncio.to_thread() 创建的线程中，需要创建新的事件循环
            try:
                running_loop = asyncio.get_running_loop()
                # 有正在运行的循环，说明在异步上下文中，不能使用 run_until_complete
                # 创建新的事件循环在新线程中运行
                logger.info(f"🔍 [数据同步] 检测到正在运行的事件循环，创建新事件循环")
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(
                        self._trigger_data_sync_async(stock_code, start_date, end_date)
                    )
                finally:
                    loop.close()
                    asyncio.set_event_loop(None)
            except RuntimeError:
                # 没有正在运行的循环，可以安全地获取或创建事件循环
                try:
                    loop = asyncio.get_event_loop()
                    if loop.is_closed():
                        loop = asyncio.new_event_loop()
                        asyncio.set_event_loop(loop)
                except RuntimeError:
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)

                # 调用异步方法
                return loop.run_until_complete(
                    self._trigger_data_sync_async(stock_code, start_date, end_date)
                )
        except Exception as e:
            logger.error(f"❌ [数据同步] 同步包装器失败: {e}", exc_info=True)
            return {
                "success": False,
                "message": f"同步失败: {str(e)}",
                "synced_records": 0,
                "data_source": None
            }

    async def _trigger_data_sync_async(self, stock_code: str, start_date: str, end_date: str) -> Dict:
        """
        触发数据同步（异步版本，根据数据库配置的数据源优先级）
        同步内容包括：历史数据、财务数据、实时行情

        Returns:
            Dict: {
                "success": bool,
                "message": str,
                "synced_records": int,
                "data_source": str,  # 使用的数据源
                "historical_records": int,  # 历史数据记录数
                "financial_synced": bool,  # 财务数据是否同步成功
                "realtime_synced": bool  # 实时行情是否同步成功
            }
        """
        try:
            logger.info(f"🔄 [数据同步] 开始同步{stock_code}的数据（历史+财务+实时）...")

            # 1. 从数据库获取数据源优先级
            priority_order = self._get_data_source_priority_for_sync(stock_code)
            logger.info(f"📊 [数据同步] 数据源优先级: {priority_order}")

            # 2. 按优先级尝试同步
            last_error = None
            for data_source in priority_order:
                try:
                    logger.info(f"🔄 [数据同步] 尝试使用数据源: {data_source}")

                    # BaoStock 不支持单个股票同步，跳过
                    if data_source == "baostock":
                        logger.warning(f"⚠️ [数据同步] BaoStock不支持单个股票同步，跳过")
                        last_error = f"{data_source}: 不支持单个股票同步"
                        continue

                    # 根据数据源获取对应的同步服务
                    if data_source == "tushare":
                        from app.worker.tushare_sync_service import get_tushare_sync_service
                        service = await get_tushare_sync_service()
                    elif data_source == "akshare":
                        from app.worker.akshare_sync_service import get_akshare_sync_service
                        service = await get_akshare_sync_service()
                    else:
                        logger.warning(f"⚠️ [数据同步] 不支持的数据源: {data_source}")
                        continue

                    # 初始化结果统计
                    historical_records = 0
                    financial_synced = False
                    realtime_synced = False

                    # 2.1 同步历史数据
                    logger.info(f"📊 [数据同步] 同步历史数据...")
                    hist_result = await service.sync_historical_data(
                        symbols=[stock_code],
                        start_date=start_date,
                        end_date=end_date,
                        incremental=False  # 全量同步
                    )

                    if hist_result.get("success_count", 0) > 0:
                        historical_records = hist_result.get("total_records", 0)
                        logger.info(f"✅ [数据同步] 历史数据同步成功: {historical_records}条")
                    else:
                        errors = hist_result.get("errors", [])
                        error_msg = errors[0].get("error", "未知错误") if errors else "同步失败"
                        logger.warning(f"⚠️ [数据同步] 历史数据同步失败: {error_msg}")

                    # 2.2 同步财务数据
                    logger.info(f"📊 [数据同步] 同步财务数据...")
                    try:
                        fin_result = await service.sync_financial_data(
                            symbols=[stock_code],
                            limit=20  # 获取最近20期财报（约5年）
                        )

                        if fin_result.get("success_count", 0) > 0:
                            financial_synced = True
                            logger.info(f"✅ [数据同步] 财务数据同步成功")
                        else:
                            logger.warning(f"⚠️ [数据同步] 财务数据同步失败")
                    except Exception as e:
                        logger.warning(f"⚠️ [数据同步] 财务数据同步异常: {e}")

                    # 检查同步结果（至少历史数据要成功）
                    if historical_records > 0:
                        message = f"使用{data_source}同步成功: 历史{historical_records}条"
                        if financial_synced:
                            message += ", 财务数据✓"
                        if realtime_synced:
                            message += ", 实时行情✓"

                        logger.info(f"✅ [数据同步] {message}")
                        return {
                            "success": True,
                            "message": message,
                            "synced_records": historical_records,
                            "data_source": data_source,
                            "historical_records": historical_records,
                            "financial_synced": financial_synced,
                            "realtime_synced": realtime_synced
                        }
                    else:
                        last_error = f"{data_source}: 历史数据同步失败"
                        logger.warning(f"⚠️ [数据同步] {data_source}同步失败: 历史数据为空")
                        # 继续尝试下一个数据源

                except Exception as e:
                    last_error = f"{data_source}: {str(e)}"
                    logger.warning(f"⚠️ [数据同步] {data_source}同步异常: {e}")
                    import traceback
                    logger.debug(f"详细错误: {traceback.format_exc()}")
                    # 继续尝试下一个数据源
                    continue

            # 所有数据源都失败
            message = f"所有数据源同步失败，最后错误: {last_error}"
            logger.error(f"❌ [数据同步] {message}")
            return {
                "success": False,
                "message": message,
                "synced_records": 0,
                "data_source": None,
                "historical_records": 0,
                "financial_synced": False,
                "realtime_synced": False
            }

        except Exception as e:
            logger.error(f"❌ [数据同步] 同步数据失败: {e}")
            import traceback
            logger.debug(f"详细错误: {traceback.format_exc()}")
            return {
                "success": False,
                "message": f"同步失败: {str(e)}",
                "synced_records": 0,
                "data_source": None,
                "historical_records": 0,
                "financial_synced": False,
                "realtime_synced": False
            }

    def _get_data_source_priority_for_sync(self, stock_code: str) -> list:
        """
        获取数据源优先级（用于同步）

        Returns:
            list: 数据源列表，按优先级排序 ['tushare', 'akshare', 'baostock']
        """
        try:
            from tradingagents.dataflows.cache.mongodb_cache_adapter import get_mongodb_cache_adapter

            adapter = get_mongodb_cache_adapter()
            if adapter.use_app_cache and adapter.db is not None:
                # 使用 MongoDB 适配器的方法获取优先级
                priority_order = adapter._get_data_source_priority(stock_code)
                logger.info(f"✅ [数据源优先级] 从数据库获取: {priority_order}")
                return priority_order
            else:
                logger.warning(f"⚠️ [数据源优先级] MongoDB未启用，使用默认顺序")
                return ['tushare', 'akshare', 'baostock']

        except Exception as e:
            logger.error(f"❌ [数据源优先级] 获取失败: {e}")
            # 返回默认顺序
            return ['tushare', 'akshare', 'baostock']

    def _prepare_hk_stock_data(self, stock_code: str, period_days: int,
                              analysis_date: str) -> StockDataPreparationResult:
        """预获取港股数据"""
        logger.info(f"📊 [港股数据] 开始准备{stock_code}的数据 (时长: {period_days}天)")

        # 标准化港股代码格式
        if not stock_code.upper().endswith('.HK'):
            # 移除前导0，然后补齐到4位
            clean_code = stock_code.lstrip('0') or '0'  # 如果全是0，保留一个0
            formatted_code = f"{clean_code.zfill(4)}.HK"
            logger.debug(f"🔍 [港股数据] 代码格式化: {stock_code} → {formatted_code}")
        else:
            formatted_code = stock_code.upper()

        # 计算日期范围
        end_date = datetime.strptime(analysis_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=period_days)
        start_date_str = start_date.strftime('%Y-%m-%d')
        end_date_str = end_date.strftime('%Y-%m-%d')

        logger.debug(f"📅 [港股数据] 日期范围: {start_date_str} → {end_date_str}")

        has_historical_data = False
        has_basic_info = False
        stock_name = "未知"
        cache_status = ""

        try:
            # 1. 获取基本信息
            logger.debug(f"📊 [港股数据] 获取{formatted_code}基本信息...")
            from tradingagents.dataflows.interface import get_hk_stock_info_unified

            stock_info = get_hk_stock_info_unified(formatted_code)

            if stock_info and "❌" not in stock_info and "未找到" not in stock_info:
                # 解析股票名称 - 支持多种格式
                stock_name = self._extract_hk_stock_name(stock_info, formatted_code)

                if stock_name and stock_name != "未知":
                    has_basic_info = True
                    logger.info(f"✅ [港股数据] 基本信息获取成功: {formatted_code} - {stock_name}")
                    cache_status += "基本信息已缓存; "
                else:
                    logger.warning(f"⚠️ [港股数据] 基本信息无效: {formatted_code}")
                    logger.debug(f"🔍 [港股数据] 信息内容: {stock_info[:200]}...")
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=formatted_code,
                        market_type="港股",
                        error_message=f"港股代码 {formatted_code} 不存在或信息无效",
                        suggestion="请检查港股代码是否正确，格式如：0700.HK"
                    )
            else:
                # 检查是否为网络限制问题
                network_error_indicators = [
                    "Too Many Requests", "Rate limited", "Connection aborted",
                    "Remote end closed connection", "网络连接", "超时", "限制"
                ]

                is_network_issue = any(indicator in str(stock_info) for indicator in network_error_indicators)

                if is_network_issue:
                    logger.warning(f"🌐 [港股数据] 网络限制影响: {formatted_code}")
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=formatted_code,
                        market_type="港股",
                        error_message=f"港股数据获取受到网络限制影响",
                        suggestion=self._get_hk_network_limitation_suggestion()
                    )
                else:
                    logger.warning(f"⚠️ [港股数据] 无法获取基本信息: {formatted_code}")
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=formatted_code,
                        market_type="港股",
                        error_message=f"港股代码 {formatted_code} 可能不存在或数据源暂时不可用",
                        suggestion="请检查港股代码是否正确，格式如：0700.HK，或稍后重试"
                    )

            # 2. 获取历史数据
            logger.debug(f"📊 [港股数据] 获取{formatted_code}历史数据 ({start_date_str} 到 {end_date_str})...")
            from tradingagents.dataflows.interface import get_hk_stock_data_unified

            historical_data = get_hk_stock_data_unified(formatted_code, start_date_str, end_date_str)

            if historical_data and "❌" not in historical_data and "获取失败" not in historical_data:
                # 更宽松的数据有效性检查
                data_indicators = [
                    "开盘价", "收盘价", "最高价", "最低价", "成交量",
                    "open", "close", "high", "low", "volume",
                    "日期", "date", "时间", "time"
                ]

                has_valid_data = (
                    len(historical_data) > 50 and  # 降低长度要求
                    any(indicator in historical_data for indicator in data_indicators)
                )

                if has_valid_data:
                    has_historical_data = True
                    logger.info(f"✅ [港股数据] 历史数据获取成功: {formatted_code} ({period_days}天)")
                    cache_status += f"历史数据已缓存({period_days}天); "
                else:
                    logger.warning(f"⚠️ [港股数据] 历史数据无效: {formatted_code}")
                    logger.debug(f"🔍 [港股数据] 数据内容预览: {historical_data[:200]}...")
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=formatted_code,
                        market_type="港股",
                        stock_name=stock_name,
                        has_basic_info=has_basic_info,
                        error_message=f"港股 {formatted_code} 的历史数据无效或不足",
                        suggestion="该股票可能为新上市股票或数据源暂时不可用，请稍后重试"
                    )
            else:
                # 检查是否为网络限制问题
                network_error_indicators = [
                    "Too Many Requests", "Rate limited", "Connection aborted",
                    "Remote end closed connection", "网络连接", "超时", "限制"
                ]

                is_network_issue = any(indicator in str(historical_data) for indicator in network_error_indicators)

                if is_network_issue:
                    logger.warning(f"🌐 [港股数据] 历史数据获取受网络限制: {formatted_code}")
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=formatted_code,
                        market_type="港股",
                        stock_name=stock_name,
                        has_basic_info=has_basic_info,
                        error_message=f"港股历史数据获取受到网络限制影响",
                        suggestion=self._get_hk_network_limitation_suggestion()
                    )
                else:
                    logger.warning(f"⚠️ [港股数据] 无法获取历史数据: {formatted_code}")
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=formatted_code,
                        market_type="港股",
                        stock_name=stock_name,
                        has_basic_info=has_basic_info,
                        error_message=f"无法获取港股 {formatted_code} 的历史数据",
                        suggestion="数据源可能暂时不可用，请稍后重试或联系技术支持"
                    )

            # 3. 数据准备成功
            logger.info(f"🎉 [港股数据] 数据准备完成: {formatted_code} - {stock_name}")
            return StockDataPreparationResult(
                is_valid=True,
                stock_code=formatted_code,
                market_type="港股",
                stock_name=stock_name,
                has_historical_data=has_historical_data,
                has_basic_info=has_basic_info,
                data_period_days=period_days,
                cache_status=cache_status.rstrip('; ')
            )

        except Exception as e:
            logger.error(f"❌ [港股数据] 数据准备失败: {e}")
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=formatted_code,
                market_type="港股",
                stock_name=stock_name,
                has_basic_info=has_basic_info,
                has_historical_data=has_historical_data,
                error_message=f"数据准备失败: {str(e)}",
                suggestion="请检查网络连接或数据源配置"
            )

    def _prepare_us_stock_data(self, stock_code: str, period_days: int,
                              analysis_date: str) -> StockDataPreparationResult:
        """预获取美股数据"""
        logger.info(f"📊 [美股数据] 开始准备{stock_code}的数据 (时长: {period_days}天)")

        # 标准化美股代码格式
        formatted_code = stock_code.upper()

        # 计算日期范围
        end_date = datetime.strptime(analysis_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=period_days)
        start_date_str = start_date.strftime('%Y-%m-%d')
        end_date_str = end_date.strftime('%Y-%m-%d')

        logger.debug(f"📅 [美股数据] 日期范围: {start_date_str} → {end_date_str}")

        has_historical_data = False
        has_basic_info = False
        stock_name = formatted_code  # 美股通常使用代码作为名称
        cache_status = ""

        try:
            # 1. 获取历史数据（美股通常直接通过历史数据验证股票是否存在）
            logger.debug(f"📊 [美股数据] 获取{formatted_code}历史数据 ({start_date_str} 到 {end_date_str})...")

            # 导入美股数据提供器（支持新旧路径）
            try:
                from tradingagents.dataflows.providers.us import OptimizedUSDataProvider
                provider = OptimizedUSDataProvider()
                historical_data = provider.get_stock_data(
                    formatted_code,
                    start_date_str,
                    end_date_str
                )
            except ImportError:
                from tradingagents.dataflows.providers.us.optimized import get_us_stock_data_cached
                historical_data = get_us_stock_data_cached(
                    formatted_code,
                    start_date_str,
                    end_date_str
                )

            if historical_data and "❌" not in historical_data and "错误" not in historical_data and "无法获取" not in historical_data:
                # 更宽松的数据有效性检查
                data_indicators = [
                    "开盘价", "收盘价", "最高价", "最低价", "成交量",
                    "Open", "Close", "High", "Low", "Volume",
                    "日期", "Date", "时间", "Time"
                ]

                has_valid_data = (
                    len(historical_data) > 50 and  # 降低长度要求
                    any(indicator in historical_data for indicator in data_indicators)
                )

                if has_valid_data:
                    has_historical_data = True
                    has_basic_info = True  # 美股通常不单独获取基本信息
                    logger.info(f"✅ [美股数据] 历史数据获取成功: {formatted_code} ({period_days}天)")
                    cache_status = f"历史数据已缓存({period_days}天)"

                    # 数据准备成功
                    logger.info(f"🎉 [美股数据] 数据准备完成: {formatted_code}")
                    return StockDataPreparationResult(
                        is_valid=True,
                        stock_code=formatted_code,
                        market_type="美股",
                        stock_name=stock_name,
                        has_historical_data=has_historical_data,
                        has_basic_info=has_basic_info,
                        data_period_days=period_days,
                        cache_status=cache_status
                    )
                else:
                    logger.warning(f"⚠️ [美股数据] 历史数据无效: {formatted_code}")
                    logger.debug(f"🔍 [美股数据] 数据内容预览: {historical_data[:200]}...")
                    return StockDataPreparationResult(
                        is_valid=False,
                        stock_code=formatted_code,
                        market_type="美股",
                        error_message=f"美股 {formatted_code} 的历史数据无效或不足",
                        suggestion="该股票可能为新上市股票或数据源暂时不可用，请稍后重试"
                    )
            else:
                logger.warning(f"⚠️ [美股数据] 无法获取历史数据: {formatted_code}")
                return StockDataPreparationResult(
                    is_valid=False,
                    stock_code=formatted_code,
                    market_type="美股",
                    error_message=f"美股代码 {formatted_code} 不存在或无法获取数据",
                    suggestion="请检查美股代码是否正确，如：AAPL、TSLA、MSFT"
                )

        except Exception as e:
            logger.error(f"❌ [美股数据] 数据准备失败: {e}")
            return StockDataPreparationResult(
                is_valid=False,
                stock_code=formatted_code,
                market_type="美股",
                error_message=f"数据准备失败: {str(e)}",
                suggestion="请检查网络连接或数据源配置"
            )




# 全局数据准备器实例
_stock_preparer = None

def get_stock_preparer(default_period_days: int = 30) -> StockDataPreparer:
    """获取股票数据准备器实例（单例模式）"""
    global _stock_preparer
    if _stock_preparer is None:
        _stock_preparer = StockDataPreparer(default_period_days)
    return _stock_preparer


def prepare_stock_data(stock_code: str, market_type: str = "auto",
                      period_days: int = None, analysis_date: str = None) -> StockDataPreparationResult:
    """
    便捷函数：预获取和验证股票数据

    Args:
        stock_code: 股票代码
        market_type: 市场类型 ("A股", "港股", "美股", "auto")
        period_days: 历史数据时长（天），默认30天
        analysis_date: 分析日期，默认为今天

    Returns:
        StockDataPreparationResult: 数据准备结果
    """
    preparer = get_stock_preparer()
    return preparer.prepare_stock_data(stock_code, market_type, period_days, analysis_date)


def is_stock_data_ready(stock_code: str, market_type: str = "auto",
                       period_days: int = None, analysis_date: str = None) -> bool:
    """
    便捷函数：检查股票数据是否准备就绪

    Args:
        stock_code: 股票代码
        market_type: 市场类型 ("A股", "港股", "美股", "auto")
        period_days: 历史数据时长（天），默认30天
        analysis_date: 分析日期，默认为今天

    Returns:
        bool: 数据是否准备就绪
    """
    result = prepare_stock_data(stock_code, market_type, period_days, analysis_date)
    return result.is_valid


def get_stock_preparation_message(stock_code: str, market_type: str = "auto",
                                 period_days: int = None, analysis_date: str = None) -> str:
    """
    便捷函数：获取股票数据准备消息

    Args:
        stock_code: 股票代码
        market_type: 市场类型 ("A股", "港股", "美股", "auto")
        period_days: 历史数据时长（天），默认30天
        analysis_date: 分析日期，默认为今天

    Returns:
        str: 数据准备消息
    """
    result = prepare_stock_data(stock_code, market_type, period_days, analysis_date)

    if result.is_valid:
        return f"✅ 数据准备成功: {result.stock_code} ({result.market_type}) - {result.stock_name}\n📊 {result.cache_status}"
    else:
        return f"❌ 数据准备失败: {result.error_message}\n💡 建议: {result.suggestion}"


async def prepare_stock_data_async(stock_code: str, market_type: str = "auto",
                                   period_days: int = None, analysis_date: str = None) -> StockDataPreparationResult:
    """
    异步版本：预获取和验证股票数据

    🔥 专门用于 FastAPI 异步上下文，避免事件循环冲突

    Args:
        stock_code: 股票代码
        market_type: 市场类型 ("A股", "港股", "美股", "auto")
        period_days: 历史数据时长（天），默认30天
        analysis_date: 分析日期，默认为今天

    Returns:
        StockDataPreparationResult: 数据准备结果
    """
    preparer = get_stock_preparer()

    # 使用异步版本的内部方法
    if period_days is None:
        period_days = preparer.default_period_days

    if analysis_date is None:
        from datetime import datetime
        analysis_date = datetime.now().strftime('%Y-%m-%d')

    logger.info(f"📊 [数据准备-异步] 开始准备股票数据: {stock_code} (市场: {market_type}, 时长: {period_days}天)")

    # 1. 基本格式验证（同步操作）
    format_result = preparer._validate_format(stock_code, market_type)
    if not format_result.is_valid:
        return format_result

    # 2. 自动检测市场类型
    if market_type == "auto":
        market_type = preparer._detect_market_type(stock_code)
        logger.debug(f"📊 [数据准备-异步] 自动检测市场类型: {market_type}")

    # 3. 预获取数据并验证（使用异步版本）
    return await preparer._prepare_data_by_market_async(stock_code, market_type, period_days, analysis_date)


# 保持向后兼容的别名
StockValidator = StockDataPreparer
get_stock_validator = get_stock_preparer
validate_stock_exists = prepare_stock_data
is_stock_valid = is_stock_data_ready
get_stock_validation_message = get_stock_preparation_message
