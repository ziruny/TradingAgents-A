"""
数据源管理器 - tradingagents 统一数据层

提供统一的数据获取接口，供 app/services 调用
支持多数据源、优先级管理、自动降级
"""

from typing import Optional, Dict, List
import pandas as pd
from datetime import datetime, timedelta
import logging
import asyncio

# 导入日志模块
from tradingagents.utils.logging_manager import get_logger
logger = get_logger('dataflows')

# 导入配置管理器
from .config_manager import get_config_manager

# 🔥 允许嵌套事件循环（修复 asyncio.run() 错误）
try:
    import nest_asyncio
    nest_asyncio.apply()
    logger.info("✅ [数据源管理器] nest_asyncio 已启用")
except ImportError:
    logger.warning("⚠️ [数据源管理器] nest_asyncio 未安装，可能会出现嵌套事件循环错误")
except Exception as e:
    logger.warning(f"⚠️ [数据源管理器] nest_asyncio 配置失败: {e}")


async def get_china_stock_list_unified_async() -> Optional[pd.DataFrame]:
    """
    获取中国A股股票列表 (异步版本)
    
    Returns:
        DataFrame: 股票列表，包含代码、名称等信息
    """
    logger.info("📊 [数据源管理器] 异步获取A股股票列表...")
    
    try:
        # 从配置管理器获取优先级列表
        config_manager = get_config_manager()
        priority_list = config_manager.get_priority_list('a_shares')
        
        # 默认优先级
        if not priority_list:
            priority_list = ['tushare', 'akshare']
            
        for provider_name in priority_list:
            # 检查数据源是否启用
            if not config_manager.is_enabled(provider_name):
                continue
            
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name} (异步)...")
                
                if provider_name == 'tushare':
                    from .providers.china.tushare import TushareProvider
                    provider = TushareProvider()
                    if await provider.connect():
                        result = await provider.get_stock_list()
                        if result:
                            return pd.DataFrame(result)
                            
                elif provider_name == 'akshare':
                    from .providers.china.akshare import AKShareProvider
                    provider = AKShareProvider()
                    if await provider.connect():
                        result = await provider.get_stock_list()
                        if result:
                            return pd.DataFrame(result)
                            
            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 异步获取股票列表失败: {e}")
                continue
                
        # 兜底：使用同步版本的逻辑
        logger.warning("⚠️ [数据源管理器] 所有异步尝试获取股票列表都失败，回退到同步逻辑")
        return get_china_stock_list_unified()
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 异步获取股票列表异常: {e}")
        return get_china_stock_list_unified()


def get_china_stock_list_unified() -> Optional[pd.DataFrame]:
    """
    获取中国A股股票列表
    
    Returns:
        DataFrame: 股票列表，包含代码、名称等信息
    """
    logger.info("📊 [数据源管理器] 获取A股股票列表...")
    
    try:
        # 从配置管理器获取优先级列表
        config_manager = get_config_manager()
        priority_list = config_manager.get_priority_list('a_shares')
        
        if priority_list:
            logger.info(f"📋 [数据源管理器] 使用数据库配置的优先级: {' > '.join(priority_list)}")
            providers = [(name, _get_provider_func(name, 'stock_list')) for name in priority_list]
        else:
            # 降级到默认优先级
            logger.info("📋 [数据源管理器] 使用默认优先级: tushare > akshare > baostock")
            providers = [
                ('tushare', _get_stock_list_from_tushare),
                ('akshare', _get_stock_list_from_akshare),
                ('baostock', _get_stock_list_from_baostock),
            ]
        
        for provider_name, provider_func in providers:
            # 检查数据源是否启用
            if not config_manager.is_enabled(provider_name):
                logger.info(f"⏭️ [数据源管理器] {provider_name} 未启用，跳过")
                continue
            
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name}...")
                df = provider_func()

                # 某些 provider 可能返回 list[dict] / dict，需要统一成 DataFrame
                if isinstance(df, list):
                    try:
                        df = pd.DataFrame(df)
                    except Exception:
                        df = None
                elif isinstance(df, dict):
                    try:
                        df = pd.DataFrame([df])
                    except Exception:
                        df = None

                if isinstance(df, pd.DataFrame) and not df.empty:
                    logger.info(f"✅ [数据源管理器] {provider_name} 获取成功: {len(df)} 条")
                    return df
                else:
                    logger.warning(f"⚠️ [数据源管理器] {provider_name} 返回空数据")
                    
            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 失败: {e}")
                continue
        
        logger.error("❌ [数据源管理器] 所有数据源都失败")
        return None
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 获取股票列表异常: {e}")
        return None


async def get_china_daily_basic_unified_async(trade_date: str) -> Optional[pd.DataFrame]:
    """
    获取A股每日基础数据 (异步版本)
    
    Args:
        trade_date: 交易日期，格式：YYYY-MM-DD
        
    Returns:
        DataFrame: 每日基础数据
    """
    logger.info(f"📊 [数据源管理器] 异步获取每日基础数据: {trade_date}")
    
    try:
        # 从配置管理器获取优先级列表
        config_manager = get_config_manager()
        priority_list = config_manager.get_priority_list('a_shares')
        
        # 默认优先级
        if not priority_list:
            priority_list = ['tushare', 'akshare']
            
        for provider_name in priority_list:
            # 检查数据源是否启用
            if not config_manager.is_enabled(provider_name):
                continue
            
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name} (异步)...")
                
                if provider_name == 'tushare':
                    from .providers.china.tushare import TushareProvider
                    provider = TushareProvider()
                    if await provider.connect():
                        # Tushare 需要 YYYYMMDD
                        date_str = trade_date.replace('-', '')
                        df = await provider.get_daily_basic(date_str)
                        if df is not None and not df.empty:
                            return df
                            
                elif provider_name == 'akshare':
                    from .providers.china.akshare import AKShareProvider
                    provider = AKShareProvider()
                    if await provider.connect():
                        df = await provider.get_daily_basic(trade_date)
                        if df is not None and not df.empty:
                            return df
                            
            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 异步获取每日基础数据失败: {e}")
                continue
                
        # 兜底：同步版本必须用 to_thread 包裹，避免阻塞 event loop
        logger.warning("⚠️ [数据源管理器] 所有异步尝试获取每日基础数据都失败，回退到同步逻辑（to_thread）")
        return await asyncio.to_thread(get_china_daily_basic_unified, trade_date)
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 异步获取每日基础数据异常: {e}")
        return await asyncio.to_thread(get_china_daily_basic_unified, trade_date)


def get_china_daily_basic_unified(trade_date: str) -> Optional[pd.DataFrame]:
    """
    获取A股每日基础数据
    
    Args:
        trade_date: 交易日期，格式：YYYY-MM-DD
        
    Returns:
        DataFrame: 每日基础数据
    """
    logger.info(f"📊 [数据源管理器] 获取每日基础数据: {trade_date}")
    
    try:
        # 从配置管理器获取优先级列表
        config_manager = get_config_manager()
        priority_list = config_manager.get_priority_list('a_shares')
        
        if priority_list:
            providers = [(name, _get_provider_func(name, 'daily_basic')) for name in priority_list]
        else:
            # 降级到默认优先级
            providers = [
                ('tushare', _get_daily_basic_from_tushare),
                ('akshare', _get_daily_basic_from_akshare),
            ]
        
        for provider_name, provider_func in providers:
            # 检查数据源是否启用
            if not config_manager.is_enabled(provider_name):
                logger.info(f"⏭️ [数据源管理器] {provider_name} 未启用，跳过")
                continue
            
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name}...")
                df = provider_func(trade_date)
                
                if df is not None and not df.empty:
                    logger.info(f"✅ [数据源管理器] {provider_name} 获取成功: {len(df)} 条")
                    return df
                else:
                    logger.warning(f"⚠️ [数据源管理器] {provider_name} 返回空数据")
                    
            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 失败: {e}")
                continue
        
        logger.error("❌ [数据源管理器] 所有数据源都失败")
        return None
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 获取每日基础数据异常: {e}")
        return None


async def find_latest_trade_date_unified_async() -> Optional[str]:
    """
    查找最新交易日期 (异步版本)
    
    Returns:
        str: 交易日期，格式：YYYY-MM-DD
    """
    logger.info("📊 [数据源管理器] 异步查找最新交易日期...")
    
    try:
        # 从配置管理器获取优先级列表
        config_manager = get_config_manager()
        priority_list = config_manager.get_priority_list('a_shares')
        
        # 默认优先级
        if not priority_list:
            priority_list = ['tushare', 'akshare']
            
        for provider_name in priority_list:
            # 检查数据源是否启用
            if not config_manager.is_enabled(provider_name):
                continue
            
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name} (异步)...")
                
                if provider_name == 'tushare':
                    from .providers.china.tushare import TushareProvider
                    provider = TushareProvider()
                    if await provider.connect():
                        trade_date = await provider.find_latest_trade_date()
                        if trade_date and len(trade_date) == 8:
                            trade_date = f"{trade_date[:4]}-{trade_date[4:6]}-{trade_date[6:]}"
                        if trade_date:
                            return trade_date
                            
                elif provider_name == 'akshare':
                    # AKShare 目前没有直接获取最新交易日的接口，通常返回 None
                    pass

            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 异步获取失败: {e}")
                continue
        
        # 兜底：使用同步版本的逻辑（但尽量避免）
        logger.warning("⚠️ [数据源管理器] 所有异步尝试都失败，回退到同步逻辑")
        return find_latest_trade_date_unified()
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 异步查找最新交易日期异常: {e}")
        return find_latest_trade_date_unified()


def find_latest_trade_date_unified() -> Optional[str]:
    """
    查找最新交易日期
    
    Returns:
        str: 交易日期，格式：YYYY-MM-DD
    """
    logger.info("📊 [数据源管理器] 查找最新交易日期...")
    
    try:
        # 从配置管理器获取优先级列表
        config_manager = get_config_manager()
        priority_list = config_manager.get_priority_list('a_shares')
        
        if priority_list:
            providers = [(name, _get_provider_func(name, 'latest_trade_date')) for name in priority_list]
        else:
            # 降级到默认优先级
            providers = [
                ('tushare', _find_latest_trade_date_from_tushare),
                ('akshare', _find_latest_trade_date_from_akshare),
            ]
        
        for provider_name, provider_func in providers:
            # 检查数据源是否启用
            if not config_manager.is_enabled(provider_name):
                logger.info(f"⏭️ [数据源管理器] {provider_name} 未启用，跳过")
                continue
            
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name}...")
                trade_date = provider_func()
                
                if trade_date:
                    logger.info(f"✅ [数据源管理器] {provider_name} 获取成功: {trade_date}")
                    return trade_date
                else:
                    logger.warning(f"⚠️ [数据源管理器] {provider_name} 返回空数据")
                    
            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 失败: {e}")
                continue
        
        logger.warning("⚠️ [数据源管理器] 所有数据源都失败，使用昨天日期")
        return (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 查找最新交易日期异常: {e}")
        return (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')


def get_realtime_quotes_unified() -> Optional[Dict[str, Dict]]:
    """
    获取全市场实时行情
    
    Returns:
        Dict: 实时行情字典，格式：{'000001': {'close': 10.0, 'pct_chg': 1.2, 'amount': 1.2e8}, ...}
    """
    logger.info("📊 [数据源管理器] 获取实时行情...")
    
    try:
        # 从配置管理器获取优先级列表
        config_manager = get_config_manager()
        priority_list = config_manager.get_priority_list('a_shares')
        
        if priority_list:
            providers = [(name, _get_provider_func(name, 'realtime_quotes')) for name in priority_list]
        else:
            # 降级到默认优先级（实时行情优先使用 AKShare）
            providers = [
                ('akshare', _get_realtime_quotes_from_akshare),
                ('tushare', _get_realtime_quotes_from_tushare),
            ]
        
        for provider_name, provider_func in providers:
            # 检查数据源是否启用
            if not config_manager.is_enabled(provider_name):
                logger.info(f"⏭️ [数据源管理器] {provider_name} 未启用，跳过")
                continue
            
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name}...")
                quotes = provider_func()
                
                if quotes:
                    logger.info(f"✅ [数据源管理器] {provider_name} 获取成功: {len(quotes)} 只股票")
                    return quotes
                else:
                    logger.warning(f"⚠️ [数据源管理器] {provider_name} 返回空数据")
                    
            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 失败: {e}")
                continue
        
        logger.error("❌ [数据源管理器] 所有数据源都失败")
        return None
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 获取实时行情异常: {e}")
        return None


def get_kline_unified(
    code: str,
    period: str = "day",
    limit: int = 120,
    adj: Optional[str] = None
) -> Optional[List[Dict]]:
    """
    获取K线数据
    
    Args:
        code: 股票代码
        period: 周期（day/week/month）
        limit: 数据条数
        adj: 复权类型
        
    Returns:
        List[Dict]: K线数据列表
    """
    logger.info(f"📊 [数据源管理器] 获取K线数据: {code}")
    
    try:
        # 优先级顺序：AKShare > Tushare
        providers = [
            ('akshare', _get_kline_from_akshare),
            ('tushare', _get_kline_from_tushare),
        ]
        
        for provider_name, provider_func in providers:
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name}...")
                kline_data = provider_func(code, period, limit, adj)
                
                if kline_data:
                    logger.info(f"✅ [数据源管理器] {provider_name} 获取成功: {len(kline_data)} 条")
                    return kline_data
                else:
                    logger.warning(f"⚠️ [数据源管理器] {provider_name} 返回空数据")
                    
            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 失败: {e}")
                continue
        
        logger.error("❌ [数据源管理器] 所有数据源都失败")
        return None
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 获取K线数据异常: {e}")
        return None


def get_news_unified(
    code: str,
    days: int = 2,
    limit: int = 50,
    include_announcements: bool = True
) -> Optional[List[Dict]]:
    """
    获取新闻和公告
    
    Args:
        code: 股票代码
        days: 查询天数
        limit: 数据条数
        include_announcements: 是否包含公告
        
    Returns:
        List[Dict]: 新闻列表
    """
    logger.info(f"📊 [数据源管理器] 获取新闻: {code}")
    
    try:
        # 优先级顺序：AKShare > Tushare
        providers = [
            ('akshare', _get_news_from_akshare),
            ('tushare', _get_news_from_tushare),
        ]
        
        for provider_name, provider_func in providers:
            try:
                logger.info(f"🔄 [数据源管理器] 尝试使用 {provider_name}...")
                news_data = provider_func(code, days, limit, include_announcements)
                
                if news_data:
                    logger.info(f"✅ [数据源管理器] {provider_name} 获取成功: {len(news_data)} 条")
                    return news_data
                else:
                    logger.warning(f"⚠️ [数据源管理器] {provider_name} 返回空数据")
                    
            except Exception as e:
                logger.warning(f"⚠️ [数据源管理器] {provider_name} 失败: {e}")
                continue
        
        logger.error("❌ [数据源管理器] 所有数据源都失败")
        return None
        
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 获取新闻异常: {e}")
        return None


def get_china_stock_data_unified(
    ticker: str,
    start_date: str,
    end_date: str
) -> str:
    """
    获取中国A股历史数据并格式化为字符串
    
    Args:
        ticker: 股票代码
        start_date: 开始日期，格式：YYYY-MM-DD
        end_date: 结束日期，格式：YYYY-MM-DD
        
    Returns:
        str: 格式化的股票数据字符串
    """
    logger.info(f"📊 [数据源管理器] 获取历史数据: {ticker} ({start_date} ~ {end_date})")
    
    try:
        # 使用 optimized_china_data 模块获取数据
        from .optimized_china_data import get_china_stock_data_cached
        
        result = get_china_stock_data_cached(ticker, start_date, end_date)
        
        if result and "❌" not in result:
            logger.info(f"✅ [数据源管理器] 历史数据获取成功: {ticker}")
            return result
        else:
            logger.warning(f"⚠️ [数据源管理器] 历史数据获取失败: {ticker}")
            return result or f"❌ 无法获取股票 {ticker} 的历史数据"
            
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 获取历史数据异常: {e}")
        import traceback
        logger.debug(f"详细错误: {traceback.format_exc()}")
        return f"❌ 获取股票 {ticker} 的历史数据失败: {e}"


# ==================== 辅助函数 ====================

def _get_provider_func(provider_name: str, func_type: str):
    """
    动态获取 Provider 函数
    
    Args:
        provider_name: 数据源名称（如 'tushare', 'akshare'）
        func_type: 函数类型（如 'stock_list', 'daily_basic'）
        
    Returns:
        callable: Provider 函数
    """
    # 函数映射表
    func_map = {
        'tushare': {
            'stock_list': _get_stock_list_from_tushare,
            'daily_basic': _get_daily_basic_from_tushare,
            'latest_trade_date': _find_latest_trade_date_from_tushare,
            'realtime_quotes': _get_realtime_quotes_from_tushare,
            'kline': _get_kline_from_tushare,
            'news': _get_news_from_tushare,
        },
        'akshare': {
            'stock_list': _get_stock_list_from_akshare,
            'daily_basic': _get_daily_basic_from_akshare,
            'latest_trade_date': _find_latest_trade_date_from_akshare,
            'realtime_quotes': _get_realtime_quotes_from_akshare,
            'kline': _get_kline_from_akshare,
            'news': _get_news_from_akshare,
        },
        'baostock': {
            'stock_list': _get_stock_list_from_baostock,
        },
    }
    
    provider_funcs = func_map.get(provider_name.lower(), {})
    return provider_funcs.get(func_type, lambda *args, **kwargs: None)


# ==================== 私有函数：具体数据源实现 ====================

def _get_stock_list_from_tushare() -> Optional[pd.DataFrame]:
    """从Tushare获取股票列表"""
    try:
        import asyncio
        from .providers.china.tushare import TushareProvider
        provider = TushareProvider()
        
        # 🔥 先连接，再获取数据
        connected = provider.connect_sync()
        if not connected:
            logger.warning("⚠️ Tushare 连接失败")
            return None
        
        # 使用同步方法获取数据
        df = provider.get_stock_list_sync()
        
        if df is not None and not df.empty:
            logger.info(f"✅ Tushare 获取股票列表成功: {len(df)} 条")
            return df
        else:
            logger.warning("⚠️ Tushare 返回空数据")
            return None
            
    except Exception as e:
        logger.error(f"❌ Tushare获取股票列表失败: {e}")
        import traceback
        logger.debug(f"详细错误: {traceback.format_exc()}")
        return None


def _get_stock_list_from_akshare() -> Optional[pd.DataFrame]:
    """从AKShare获取股票列表"""
    try:
        import asyncio
        from .providers.china.akshare import AKShareProvider
        provider = AKShareProvider()
        
        # 🔥 先连接，再获取数据
        connected = asyncio.run(provider.connect())
        if not connected:
            logger.warning("⚠️ AKShare 连接失败")
            return None
        
        # 同步调用异步方法
        result = asyncio.run(provider.get_stock_list())
        # Provider 返回 List[Dict]，需要转换为 DataFrame
        if result and isinstance(result, list):
            logger.info(f"✅ AKShare 获取股票列表成功: {len(result)} 条")
            return pd.DataFrame(result)
        else:
            logger.warning("⚠️ AKShare 返回空数据")
            return None
    except Exception as e:
        logger.error(f"❌ AKShare获取股票列表失败: {e}")
        import traceback
        logger.debug(f"详细错误: {traceback.format_exc()}")
        return None


def _get_stock_list_from_baostock() -> Optional[pd.DataFrame]:
    """从BaoStock获取股票列表"""
    try:
        import asyncio
        from .providers.china.baostock import BaoStockProvider
        provider = BaoStockProvider()
        
        # 🔥 先连接，再获取数据
        connected = asyncio.run(provider.connect())
        if not connected:
            logger.warning("⚠️ BaoStock 连接失败")
            return None
        
        # 同步调用异步方法
        result = asyncio.run(provider.get_stock_list())
        # Provider 返回 List[Dict]，需要转换为 DataFrame
        if result and isinstance(result, list):
            logger.info(f"✅ BaoStock 获取股票列表成功: {len(result)} 条")
            return pd.DataFrame(result)
        else:
            logger.warning("⚠️ BaoStock 返回空数据")
            return None
    except Exception as e:
        logger.error(f"❌ BaoStock获取股票列表失败: {e}")
        import traceback
        logger.debug(f"详细错误: {traceback.format_exc()}")
        return None


def _get_daily_basic_from_tushare(trade_date: str) -> Optional[pd.DataFrame]:
    """从Tushare获取每日基础数据"""
    try:
        import asyncio
        from .providers.china.tushare import TushareProvider
        provider = TushareProvider()
        
        # 🔥 先连接，再获取数据
        connected = provider.connect_sync()
        if not connected:
            logger.warning("⚠️ Tushare 连接失败")
            return None
        
        # 转换日期格式
        date_str = trade_date.replace('-', '')
        return asyncio.run(provider.get_daily_basic(date_str))
    except Exception as e:
        logger.error(f"Tushare获取每日基础数据失败: {e}")
        return None


def _get_daily_basic_from_akshare(trade_date: str) -> Optional[pd.DataFrame]:
    """从AKShare获取每日基础数据"""
    try:
        import asyncio
        from .providers.china.akshare import AKShareProvider
        provider = AKShareProvider()
        
        # 🔥 先连接，再获取数据
        connected = asyncio.run(provider.connect())
        if not connected:
            logger.warning("⚠️ AKShare 连接失败")
            return None
        
        return asyncio.run(provider.get_daily_basic(trade_date))
    except Exception as e:
        logger.error(f"AKShare获取每日基础数据失败: {e}")
        return None


def _find_latest_trade_date_from_tushare() -> Optional[str]:
    """从Tushare查找最新交易日期"""
    try:
        import asyncio
        from .providers.china.tushare import TushareProvider
        provider = TushareProvider()
        
        # 🔥 先连接，再获取数据
        connected = provider.connect_sync()
        if not connected:
            logger.warning("⚠️ Tushare 连接失败")
            return None
        
        date_str = asyncio.run(provider.find_latest_trade_date())
        if date_str and len(date_str) == 8:
            # 转换格式：YYYYMMDD -> YYYY-MM-DD
            return f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
        return date_str
    except Exception as e:
        logger.error(f"Tushare查找最新交易日期失败: {e}")
        return None


def _find_latest_trade_date_from_akshare() -> Optional[str]:
    """从AKShare查找最新交易日期"""
    try:
        import asyncio
        from .providers.china.akshare import AKShareProvider
        provider = AKShareProvider()
        # AKShare Provider 没有 find_latest_trade_date 方法
        # 使用其他方式获取
        return None
    except Exception as e:
        logger.error(f"AKShare查找最新交易日期失败: {e}")
        return None


def _get_realtime_quotes_from_akshare() -> Optional[Dict]:
    """从AKShare获取实时行情"""
    try:
        import asyncio
        from .providers.china.akshare import AKShareProvider
        provider = AKShareProvider()
        
        # 🔥 先连接，再获取数据
        connected = asyncio.run(provider.connect())
        if not connected:
            logger.warning("⚠️ AKShare 连接失败")
            return None
        
        return asyncio.run(provider.get_realtime_quotes())
    except Exception as e:
        logger.error(f"AKShare获取实时行情失败: {e}")
        return None


def _get_realtime_quotes_from_tushare() -> Optional[Dict]:
    """从Tushare获取实时行情"""
    try:
        import asyncio
        from .providers.china.tushare import TushareProvider
        provider = TushareProvider()
        
        # 🔥 先连接，再获取数据
        connected = provider.connect_sync()
        if not connected:
            logger.warning("⚠️ Tushare 连接失败")
            return None
        
        return asyncio.run(provider.get_realtime_quotes())
    except Exception as e:
        logger.error(f"Tushare获取实时行情失败: {e}")
        return None


def _get_kline_from_akshare(code: str, period: str, limit: int, adj: Optional[str]) -> Optional[List[Dict]]:
    """从AKShare获取K线数据"""
    try:
        import asyncio
        from .providers.china.akshare import AKShareProvider
        provider = AKShareProvider()
        
        # 🔥 先连接，再获取数据
        connected = asyncio.run(provider.connect())
        if not connected:
            logger.warning("⚠️ AKShare 连接失败")
            return None
        
        return asyncio.run(provider.get_kline(code, period, limit, adj))
    except Exception as e:
        logger.error(f"AKShare获取K线数据失败: {e}")
        return None


def _get_kline_from_tushare(code: str, period: str, limit: int, adj: Optional[str]) -> Optional[List[Dict]]:
    """从Tushare获取K线数据"""
    try:
        import asyncio
        from .providers.china.tushare import TushareProvider
        provider = TushareProvider()
        
        # 🔥 先连接，再获取数据
        connected = provider.connect_sync()
        if not connected:
            logger.warning("⚠️ Tushare 连接失败")
            return None
        
        return asyncio.run(provider.get_kline(code, period, limit, adj))
    except Exception as e:
        logger.error(f"Tushare获取K线数据失败: {e}")
        return None


def _get_news_from_akshare(code: str, days: int, limit: int, include_announcements: bool) -> Optional[List[Dict]]:
    """从AKShare获取新闻"""
    try:
        import asyncio
        from .providers.china.akshare import AKShareProvider
        provider = AKShareProvider()
        
        # 🔥 先连接，再获取数据
        connected = asyncio.run(provider.connect())
        if not connected:
            logger.warning("⚠️ AKShare 连接失败")
            return None
        
        return asyncio.run(provider.get_news(code, days, limit, include_announcements))
    except Exception as e:
        logger.error(f"AKShare获取新闻失败: {e}")
        return None


def _get_news_from_tushare(code: str, days: int, limit: int, include_announcements: bool) -> Optional[List[Dict]]:
    """从Tushare获取新闻"""
    try:
        import asyncio
        from .providers.china.tushare import TushareProvider
        provider = TushareProvider()
        
        # 🔥 先连接，再获取数据
        connected = provider.connect_sync()
        if not connected:
            logger.warning("⚠️ Tushare 连接失败")
            return None
        
        return asyncio.run(provider.get_news(code, days, limit, include_announcements))
    except Exception as e:
        logger.error(f"Tushare获取新闻失败: {e}")
        return None


def get_china_stock_info_unified(ticker: str) -> dict:
    """
    获取中国A股基本信息
    
    Args:
        ticker: 股票代码
        
    Returns:
        dict: 股票基本信息字典，包含 name, code, market 等字段
    """
    logger.info(f"📊 [数据源管理器] 获取股票信息: {ticker}")
    
    try:
        # 从 MongoDB 获取股票基本信息
        from .cache.app_adapter import get_mongodb_client
        
        client = get_mongodb_client()
        if client:
            db = client.get_database('tradingagents')
            
            # 优先从 stock_list 集合获取
            stock_list_collection = db.stock_list
            stock_info = stock_list_collection.find_one({
                '$or': [
                    {'code': ticker},
                    {'symbol': ticker}
                ]
            })
            
            if stock_info:
                logger.info(f"✅ [数据源管理器] 从stock_list获取股票信息成功: {ticker}")
                return {
                    'code': stock_info.get('code', ticker),
                    'name': stock_info.get('name', ''),
                    'market': stock_info.get('market', 'CN'),
                    'full_symbol': stock_info.get('full_symbol', f"{ticker}.SZ"),
                    'industry': stock_info.get('industry', ''),
                    'area': stock_info.get('area', ''),
                    'list_date': stock_info.get('list_date', ''),
                    'source': 'stock_list'
                }
            
            # 如果 stock_list 中没有，尝试从 stock_daily_quotes 获取
            quotes_collection = db.stock_daily_quotes
            quote = quotes_collection.find_one(
                {'symbol': ticker},  # 🔥 A股统一使用 symbol 字段
                sort=[('trade_date', -1)]
            )
            
            if quote:
                logger.info(f"✅ [数据源管理器] 从stock_daily_quotes获取股票信息成功: {ticker}")
                # 从行情数据中提取基本信息
                return {
                    'code': quote.get('symbol', ticker),
                    'name': '',  # 行情数据中通常没有名称
                    'market': quote.get('market', 'CN'),
                    'full_symbol': quote.get('full_symbol', f"{ticker}.SZ"),
                    'source': 'stock_daily_quotes'
                }
        
        # 如果 MongoDB 中都没有，返回默认值
        logger.warning(f"⚠️ [数据源管理器] MongoDB中未找到股票信息: {ticker}，返回默认值")
        return {
            'code': ticker,
            'name': '',
            'market': 'CN',
            'full_symbol': f"{ticker}.SZ",
            'source': 'default'
        }
            
    except Exception as e:
        logger.error(f"❌ [数据源管理器] 获取股票信息异常: {e}")
        import traceback
        logger.debug(f"详细错误: {traceback.format_exc()}")
        return {
            'code': ticker,
            'name': '',
            'market': 'CN',
            'full_symbol': f"{ticker}.SZ",
            'source': 'error'
        }


__all__ = [
    'get_china_stock_list_unified',
    'get_china_daily_basic_unified',
    'find_latest_trade_date_unified',
    'get_realtime_quotes_unified',
    'get_kline_unified',
    'get_news_unified',
    'get_china_stock_data_unified',  # 获取历史数据并格式化
    'get_china_stock_info_unified',  # 获取股票基本信息
    # 向后兼容的导出
    'get_data_source_manager',
    'DataSourceManager',
    'ChinaDataSource',
]


# ==================== 向后兼容层 ====================

class ChinaDataSource:
    """中国股票数据源枚举（向后兼容）"""
    MONGODB = "mongodb"
    TUSHARE = "tushare"
    AKSHARE = "akshare"
    BAOSTOCK = "baostock"


class DataSourceManager:
    """
    数据源管理器（向后兼容）
    
    这是一个兼容层，将旧的 API 映射到新的统一接口
    """
    
    def __init__(self):
        """初始化数据源管理器"""
        from .config_manager import get_config_manager
        self.config_manager = get_config_manager()
        logger.info("📊 [兼容层] DataSourceManager 初始化")
        
        # 创建虚拟的 adapter 对象用于兼容旧API
        self._init_adapters()
    
    def _init_adapters(self):
        """初始化虚拟的 adapter 列表"""
        # 创建虚拟的 adapter 对象
        class VirtualAdapter:
            def __init__(self, name: str, priority: int):
                self.name = name
                self.priority = priority
                self._available = None
            
            def is_available(self) -> bool:
                """检查数据源是否可用"""
                if self._available is None:
                    # 从配置管理器获取状态
                    from .config_manager import get_config_manager
                    config_mgr = get_config_manager()
                    sources = config_mgr.get_priority_list('a_shares')
                    self._available = self.name in sources
                return self._available
        
        # 创建虚拟 adapter 列表
        self.adapters = [
            VirtualAdapter('tushare', 3),
            VirtualAdapter('akshare', 3),
            VirtualAdapter('baostock', 1),
        ]
    
    def get_available_adapters(self):
        """获取可用的数据源适配器"""
        return [adapter for adapter in self.adapters if adapter.is_available()]
    
    def get_stock_list(self) -> Optional[pd.DataFrame]:
        """获取股票列表"""
        return get_china_stock_list_unified()
    
    def get_stock_info(self, code: str) -> Optional[Dict]:
        """获取股票信息"""
        # 从股票列表中查找
        df = get_china_stock_list_unified()
        if df is not None and not df.empty:
            result = df[df['code'] == code]
            if not result.empty:
                return result.iloc[0].to_dict()
        return None
    
    def get_daily_basic(self, trade_date: str) -> Optional[pd.DataFrame]:
        """获取每日基础数据"""
        return get_china_daily_basic_unified(trade_date)
    
    def find_latest_trade_date(self) -> Optional[str]:
        """查找最新交易日期"""
        return find_latest_trade_date_unified()
    
    def get_realtime_quotes(self) -> Optional[Dict]:
        """获取实时行情"""
        return get_realtime_quotes_unified()
    
    def get_kline(self, code: str, period: str = "day", limit: int = 120, adj: Optional[str] = None) -> Optional[List[Dict]]:
        """获取K线数据"""
        return get_kline_unified(code, period, limit, adj)
    
    def get_news(self, code: str, days: int = 2, limit: int = 50, include_announcements: bool = True) -> Optional[List[Dict]]:
        """获取新闻数据"""
        return get_news_unified(code, days, limit, include_announcements)


# 全局单例
_data_source_manager: Optional[DataSourceManager] = None


def get_data_source_manager() -> DataSourceManager:
    """
    获取数据源管理器实例（向后兼容）
    
    Returns:
        DataSourceManager: 数据源管理器实例
    """
    global _data_source_manager
    if _data_source_manager is None:
        _data_source_manager = DataSourceManager()
    return _data_source_manager
