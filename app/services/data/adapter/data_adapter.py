"""
数据适配层 - 将 tradingagents 数据层适配到 app/services 接口

这个模块作为过渡层，将 tradingagents/dataflows/providers/ 的数据提供器
适配到 app/services 原有接口，实现数据层统一。

职责：
1. 保持对外接口不变（兼容现有代码）
2. 内部调用 tradingagents 的统一数据层
3. 处理数据格式转换（DataFrame ↔ 文本）
4. 管理优先级配置
"""

from typing import Dict, List, Optional, Tuple
import logging
import pandas as pd
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class UnifiedDataAdapter:
    """
    统一数据适配器
    
    将 tradingagents 的数据提供器适配到 app/services 的接口
    """
    
    def __init__(self):
        """初始化适配器"""
        # 创建兼容的适配器列表（用于向后兼容）
        self.adapters = self._create_adapter_list()
        logger.info("✅ 统一数据适配器初始化完成")
    
    def _create_adapter_list(self) -> List:
        """
        创建适配器列表（向后兼容）
        
        Returns:
            List: 适配器对象列表
        """
        class AdapterProxy:
            """适配器代理类，用于向后兼容"""
            def __init__(self, name: str, priority: int):
                self.name = name
                self.priority = priority
                self._cached_availability = None
            
            def is_available(self) -> bool:
                """检查适配器是否可用"""
                # 使用缓存避免重复检查
                if self._cached_availability is not None:
                    return self._cached_availability
                
                try:
                    from tradingagents.dataflows.config_manager import get_config_manager
                    config_manager = get_config_manager()
                    
                    # 强制刷新配置缓存
                    config_manager.refresh_cache()
                    
                    # 检查是否在优先级列表中
                    priority_list = config_manager.get_priority_list('a_shares')
                    in_priority_list = self.name in priority_list
                    
                    # 检查是否启用
                    enabled = config_manager.is_enabled(self.name)
                    
                    # 只有同时满足两个条件才认为可用
                    is_available = in_priority_list and enabled
                    
                    logger.info(f"🔍 [AdapterProxy] {self.name} 可用性检查: in_priority={in_priority_list}, enabled={enabled}, available={is_available}")
                    
                    self._cached_availability = is_available
                    return is_available
                    
                except Exception as e:
                    logger.error(f"❌ [AdapterProxy] {self.name} 可用性检查失败: {e}")
                    import traceback
                    logger.debug(f"详细错误: {traceback.format_exc()}")
                    self._cached_availability = False
                    return False
            
            def get_token_source(self) -> Optional[str]:
                """获取 Token 来源（仅 Tushare）"""
                if self.name == "tushare":
                    try:
                        from tradingagents.dataflows.config_manager import get_config_manager
                        config_manager = get_config_manager()
                        api_key = config_manager.get_api_key('tushare')
                        if api_key:
                            return 'database'
                        else:
                            import os
                            if os.getenv('TUSHARE_TOKEN'):
                                return 'env'
                    except:
                        pass
                return None
        
        # 🔥 从数据库读取优先级配置，而不是写死
        priority_map = self._load_priority_map_from_database()
        
        # 创建适配器代理对象
        adapters = []
        for name, priority in priority_map.items():
            adapters.append(AdapterProxy(name, priority))
        
        # 按优先级排序（高优先级在前）
        adapters.sort(key=lambda x: x.priority, reverse=True)
        
        logger.info(f"📊 创建适配器列表: {[(a.name, a.priority) for a in adapters]}")
        
        return adapters
    
    def _load_priority_map_from_database(self) -> Dict[str, int]:
        """
        从数据库加载优先级映射
        
        Returns:
            Dict[str, int]: 数据源名称 -> 优先级
        """
        try:
            from app.core.database import get_mongo_db_sync
            db = get_mongo_db_sync()
            groupings_collection = db.datasource_groupings
            
            groupings = list(groupings_collection.find({
                "market_category_id": "a_shares",
                "enabled": True
            }))
            
            if groupings:
                priority_map = {}
                for grouping in groupings:
                    # 🔥 使用正确的字段名：data_source_type（不是 datasource_name）
                    name = grouping.get("data_source_type", "").lower()
                    priority = grouping.get("priority", 0)
                    if name:  # 只添加非空的数据源名称
                        priority_map[name] = priority
                
                logger.info(f"✅ 从数据库读取优先级配置: {priority_map}")
                
                if priority_map:
                    return priority_map
                else:
                    logger.warning("⚠️ 数据库中未找到有效的数据源配置，使用默认优先级")
                    return {
                        'tushare': 5,
                        'akshare': 2,
                        'baostock': 1
                    }
            else:
                logger.warning("⚠️ 数据库中未找到 A股市场的数据源配置，使用默认优先级")
                # 使用默认优先级
                return {
                    'tushare': 5,
                    'akshare': 2,
                    'baostock': 1
                }

        except Exception as e:
            logger.error(f"❌ 从数据库加载优先级失败: {e}，使用默认优先级")
            return {
                'tushare': 5,
                'akshare': 2,
                'baostock': 1
            }
    
    def get_available_adapters(self) -> List:
        """
        获取可用的适配器列表（保持接口兼容）
        
        Returns:
            List: 可用适配器列表
        """
        # 返回可用的适配器（已启用的）
        return [adapter for adapter in self.adapters if adapter.is_available()]
    
    def get_stock_list_unified(
        self, 
        preferred_sources: Optional[List[str]] = None
    ) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
        """
        获取股票列表
        
        Args:
            preferred_sources: 优先使用的数据源列表（暂不支持，保留接口兼容性）
            
        Returns:
            Tuple[DataFrame, source_name]: 股票列表和数据源名称
        """
        try:
            logger.info("📊 [统一适配器] 获取股票列表...")
            
            # 注意：底层函数会自动使用数据库配置的优先级
            # preferred_sources 参数在这里不起作用
            if preferred_sources:
                logger.warning(f"⚠️ [统一适配器] preferred_sources={preferred_sources} 参数暂不支持，将使用数据库配置的优先级")
            
            # 使用统一接口获取数据
            from tradingagents.dataflows.data_source_manager import get_china_stock_list_unified
            
            # 不传递 preferred_sources 参数（底层函数不支持）
            df = get_china_stock_list_unified()
            
            if df is not None and not df.empty:
                logger.info(f"✅ [统一适配器] 获取股票列表成功: {len(df)} 条")
                # 返回 "unified" 表示使用了统一接口（按数据库优先级）
                return df, "unified"
            else:
                logger.warning("⚠️ [统一适配器] 股票列表为空")
                return None, None
                
        except Exception as e:
            logger.error(f"❌ [统一适配器] 获取股票列表失败: {e}")
            return None, None
    
    def get_daily_basic_unified(
        self, 
        trade_date: str,
        preferred_sources: Optional[List[str]] = None
    ) -> Tuple[Optional[pd.DataFrame], Optional[str]]:
        """
        获取每日基础数据
        
        Args:
            trade_date: 交易日期（YYYYMMDD格式）
            preferred_sources: 优先使用的数据源列表（暂不支持，保留接口兼容性）
            
        Returns:
            Tuple[DataFrame, source_name]: 每日基础数据和数据源名称
        """
        try:
            logger.info(f"📊 [统一适配器] 获取每日基础数据: {trade_date}")
            
            # 注意：底层函数会自动使用数据库配置的优先级
            if preferred_sources:
                logger.warning(f"⚠️ [统一适配器] preferred_sources={preferred_sources} 参数暂不支持，将使用数据库配置的优先级")
            
            # 转换日期格式：YYYYMMDD -> YYYY-MM-DD
            if len(trade_date) == 8:
                formatted_date = f"{trade_date[:4]}-{trade_date[4:6]}-{trade_date[6:]}"
            else:
                formatted_date = trade_date
            
            # 调用 tradingagents 的数据接口
            from tradingagents.dataflows.data_source_manager import get_china_daily_basic_unified
            
            # 不传递 preferred_sources 参数（底层函数不支持）
            df = get_china_daily_basic_unified(formatted_date)
            
            if df is not None and not df.empty:
                logger.info(f"✅ [统一适配器] 获取每日基础数据成功: {len(df)} 条")
                return df, "unified"
            else:
                logger.warning("⚠️ [统一适配器] 每日基础数据为空")
                return None, None
                
        except Exception as e:
            logger.error(f"❌ [统一适配器] 获取每日基础数据失败: {e}")
            return None, None
    
    def find_latest_trade_date_unified(
        self,
        preferred_sources: Optional[List[str]] = None
    ) -> Optional[str]:
        """
        查找最新交易日期
        
        Args:
            preferred_sources: 优先使用的数据源列表（暂不支持，保留接口兼容性）
            
        Returns:
            str: 交易日期（YYYYMMDD格式）
        """
        try:
            logger.info("📊 [统一适配器] 查找最新交易日期...")
            
            # 注意：底层函数会自动使用数据库配置的优先级
            if preferred_sources:
                logger.warning(f"⚠️ [统一适配器] preferred_sources={preferred_sources} 参数暂不支持，将使用数据库配置的优先级")
            
            # 调用 tradingagents 的数据接口
            from tradingagents.dataflows.data_source_manager import find_latest_trade_date_unified
            
            # 不传递 preferred_sources 参数（底层函数不支持）
            trade_date = find_latest_trade_date_unified()
            
            if trade_date:
                # 转换日期格式：YYYY-MM-DD -> YYYYMMDD
                if '-' in trade_date:
                    trade_date = trade_date.replace('-', '')
                logger.info(f"✅ [统一适配器] 最新交易日期: {trade_date}")
                return trade_date
            else:
                logger.warning("⚠️ [统一适配器] 未找到最新交易日期，使用昨天")
                return (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
                
        except Exception as e:
            logger.error(f"❌ [统一适配器] 查找最新交易日期失败: {e}")
            return (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
    
    __all__ = ["UnifiedDataAdapter"]
