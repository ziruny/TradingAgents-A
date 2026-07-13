"""
数据源配置管理器

从数据库读取数据源配置（优先级、API Key、超时等），供 Provider 使用
"""

from typing import Dict, List, Optional, Any
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


class DataSourceConfigManager:
    """
    数据源配置管理器
    
    职责：
    1. 从数据库读取数据源配置
    2. 从数据库读取数据源优先级（按市场分类）
    3. 提供配置查询接口
    4. 缓存配置以提高性能
    """
    
    def __init__(self):
        """初始化配置管理器"""
        self._config_cache: Dict[str, Any] = {}
        self._priority_cache: Dict[str, List[str]] = {}  # 市场分类 -> 数据源列表（按优先级排序）
        self._cache_time: Optional[datetime] = None
        self._cache_ttl = 300  # 缓存5分钟
    
    def _is_cache_valid(self) -> bool:
        """检查缓存是否有效"""
        if not self._cache_time:
            return False
        
        elapsed = (datetime.now() - self._cache_time).total_seconds()
        return elapsed < self._cache_ttl
    
    def _load_config_from_database(self) -> Dict[str, Any]:
        """
        从数据库加载数据源配置
        
        Returns:
            Dict: 数据源配置字典，格式：
            {
                'tushare': {
                    'api_key': 'xxx',
                    'timeout': 30,
                    'enabled': True,
                    'priority': 3,
                    ...
                },
                ...
            }
        """
        try:
            from app.core.database import get_mongo_db_sync
            db = get_mongo_db_sync()
            
            # 读取激活的系统配置
            config_collection = db.system_configs
            config_data = config_collection.find_one(
                {"is_active": True},
                sort=[("version", -1)]
            )
            
            if not config_data or not config_data.get('data_source_configs'):
                logger.warning("⚠️ [配置管理器] 数据库中未找到数据源配置")
                return {}
            
            # 转换为字典格式
            config_dict = {}
            for ds_config in config_data['data_source_configs']:
                ds_name = ds_config.get('name', '').lower()
                config_dict[ds_name] = {
                    'type': ds_config.get('type'),
                    'api_key': ds_config.get('api_key'),
                    'api_secret': ds_config.get('api_secret'),
                    'endpoint': ds_config.get('endpoint'),
                    'timeout': ds_config.get('timeout', 30),
                    'rate_limit': ds_config.get('rate_limit', 100),
                    'enabled': ds_config.get('enabled', True),
                    'priority': ds_config.get('priority', 0),
                    'config_params': ds_config.get('config_params', {}),
                    'market_categories': ds_config.get('market_categories', []),
                }
            
            logger.info(f"✅ [配置管理器] 从数据库加载了 {len(config_dict)} 个数据源配置")
            return config_dict
            
        except Exception as e:
            logger.error(f"❌ [配置管理器] 从数据库加载配置失败: {e}")
            return {}
    
    def _load_priority_from_database(self) -> Dict[str, List[str]]:
        """
        从数据库加载数据源优先级（按市场分类）
        
        Returns:
            Dict: 市场分类 -> 数据源列表（按优先级排序）
            {
                'a_shares': ['tushare', 'akshare', 'baostock'],
                'us_stocks': ['finnhub', 'alpha_vantage'],
                ...
            }
        """
        try:
            from app.core.database import get_mongo_db_sync
            db = get_mongo_db_sync()
            
            # 读取数据源分组配置
            groupings_collection = db.datasource_groupings
            groupings = list(groupings_collection.find({"enabled": True}))
            
            logger.info(f"📊 [配置管理器] 从数据库读取到 {len(groupings)} 条分组配置")
            
            if not groupings:
                logger.warning("⚠️ [配置管理器] 数据库中未找到数据源分组配置")
                return {}
            
            # 按市场分类组织数据源
            priority_dict: Dict[str, List[tuple]] = {}
            for grouping in groupings:
                market_id = grouping.get('market_category_id')
                # 🔥 使用正确的字段名：data_source_type（不是 data_source_name）
                ds_name = grouping.get('data_source_type', '').lower()
                priority = grouping.get('priority', 0)
                
                if not ds_name:  # 跳过空的数据源名称
                    continue
                
                if market_id not in priority_dict:
                    priority_dict[market_id] = []
                
                priority_dict[market_id].append((ds_name, priority))
            
            # 按优先级排序（优先级高的在前）
            result = {}
            for market_id, ds_list in priority_dict.items():
                sorted_ds = sorted(ds_list, key=lambda x: x[1], reverse=True)
                result[market_id] = [ds_name for ds_name, _ in sorted_ds]
            
            logger.info(f"✅ [配置管理器] 从数据库加载了 {len(result)} 个市场的优先级配置")
            for market_id, ds_list in result.items():
                logger.info(f"   📊 {market_id}: {' > '.join(ds_list)}")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ [配置管理器] 从数据库加载优先级失败: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return {}
    
    def get_config(self, data_source: str) -> Optional[Dict[str, Any]]:
        """
        获取指定数据源的配置
        
        Args:
            data_source: 数据源名称（如 'tushare', 'akshare'）
            
        Returns:
            Dict: 数据源配置，如果不存在返回 None
        """
        # 检查缓存
        if not self._is_cache_valid():
            self._config_cache = self._load_config_from_database()
            self._cache_time = datetime.now()
        
        return self._config_cache.get(data_source.lower())
    
    def get_priority_list(self, market_category: str) -> List[str]:
        """
        获取指定市场的数据源优先级列表
        
        Args:
            market_category: 市场分类ID（如 'a_shares', 'us_stocks'）
            
        Returns:
            List[str]: 数据源列表，按优先级排序
        """
        # 强制刷新缓存（因为配置可能刚刚更新）
        if not self._priority_cache or not self._is_cache_valid():
            self._priority_cache = self._load_priority_from_database()
            self._cache_time = datetime.now()
        
        result = self._priority_cache.get(market_category, [])
        logger.info(f"📋 [配置管理器] 获取 {market_category} 优先级: {result}")
        return result
    
    def is_enabled(self, data_source: str) -> bool:
        """
        检查数据源是否启用
        
        Args:
            data_source: 数据源名称
            
        Returns:
            bool: 是否启用
        """
        # 先检查优先级列表（这是最权威的配置）
        priority_list = self.get_priority_list('a_shares')
        if data_source.lower() not in priority_list:
            logger.debug(f"🔍 [配置管理器] {data_source} 不在优先级列表中")
            return False
        
        # 再检查系统配置中的 enabled 字段
        config = self.get_config(data_source)
        if not config:
            # 如果在优先级列表中但没有详细配置，默认认为启用
            logger.debug(f"🔍 [配置管理器] {data_source} 在优先级列表中但无详细配置，默认启用")
            return True
        
        enabled = config.get('enabled', True)
        logger.debug(f"🔍 [配置管理器] {data_source} enabled={enabled}")
        return enabled
    
    def get_api_key(self, data_source: str) -> Optional[str]:
        """
        获取数据源的 API Key
        
        Args:
            data_source: 数据源名称
            
        Returns:
            str: API Key，如果不存在返回 None
        """
        config = self.get_config(data_source)
        if not config:
            return None
        
        api_key = config.get('api_key')
        # 过滤占位符
        if api_key and not api_key.startswith('your_'):
            return api_key
        
        return None
    
    def get_timeout(self, data_source: str, default: int = 30) -> int:
        """
        获取数据源的超时时间
        
        Args:
            data_source: 数据源名称
            default: 默认超时时间
            
        Returns:
            int: 超时时间（秒）
        """
        config = self.get_config(data_source)
        if not config:
            return default
        
        return config.get('timeout', default)
    
    def refresh_cache(self):
        """强制刷新缓存"""
        self._config_cache = self._load_config_from_database()
        self._priority_cache = self._load_priority_from_database()
        self._cache_time = datetime.now()
        logger.info("✅ [配置管理器] 缓存已刷新")


# 全局配置管理器实例
_config_manager: Optional[DataSourceConfigManager] = None


def get_config_manager() -> DataSourceConfigManager:
    """
    获取全局配置管理器实例
    
    Returns:
        DataSourceConfigManager: 配置管理器实例
    """
    global _config_manager
    if _config_manager is None:
        _config_manager = DataSourceConfigManager()
    return _config_manager


__all__ = ['DataSourceConfigManager', 'get_config_manager']
