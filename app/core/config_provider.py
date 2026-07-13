"""
统一配置提供者 - 从MongoDB读取所有配置
所有配置的唯一数据源
"""
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class ConfigProvider:
    """配置提供者单例 - 从MongoDB读取配置"""
    
    _instance = None
    _lock = asyncio.Lock()
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
            
        self._cache: Optional[Dict[str, Any]] = None
        self._cache_time: Optional[datetime] = None
        self._cache_ttl = timedelta(minutes=5)
        self._initialized = True
        logger.info("✅ ConfigProvider 初始化完成")
    
    async def _load_from_mongodb(self) -> Dict[str, Any]:
        """从MongoDB加载配置"""
        from app.core.database import get_mongo_db
        db = get_mongo_db()
        
        config = await db.system_configs.find_one(
            {"is_active": True},
            sort=[("version", -1)]
        )
        
        if not config:
            logger.error("❌ MongoDB中未找到激活的系统配置")
            raise RuntimeError("MongoDB中未找到激活的系统配置，请先运行 mongo-init.js 初始化数据库")
        
        logger.debug("✅ 从MongoDB加载配置成功")
        return config
    
    async def _get_config(self) -> Dict[str, Any]:
        """获取配置（带缓存）"""
        now = datetime.now()
        
        # 检查缓存
        if self._cache and self._cache_time:
            if now - self._cache_time < self._cache_ttl:
                return self._cache
        
        # 加载配置
        async with self._lock:
            # 双重检查
            if self._cache and self._cache_time:
                if now - self._cache_time < self._cache_ttl:
                    return self._cache
            
            config = await self._load_from_mongodb()
            self._cache = config
            self._cache_time = now
            return config
    
    async def get_llm_configs(self) -> List[Dict[str, Any]]:
        """获取所有LLM配置"""
        config = await self._get_config()
        return config.get('llm_configs', [])
    
    async def get_llm_config(self, provider: str, model_name: str) -> Optional[Dict[str, Any]]:
        """获取指定LLM配置"""
        configs = await self.get_llm_configs()
        for cfg in configs:
            if cfg.get('provider') == provider and cfg.get('model_name') == model_name:
                return cfg
        return None
    
    async def get_data_source_configs(self) -> List[Dict[str, Any]]:
        """获取所有数据源配置"""
        config = await self._get_config()
        return config.get('data_source_configs', [])
    
    async def get_data_source_config(self, name: str) -> Optional[Dict[str, Any]]:
        """获取指定数据源配置"""
        configs = await self.get_data_source_configs()
        for cfg in configs:
            if cfg.get('name', '').lower() == name.lower() or cfg.get('type', '').lower() == name.lower():
                return cfg
        return None
    
    async def get_system_settings(self) -> Dict[str, Any]:
        """获取系统设置"""
        config = await self._get_config()
        return config.get('system_settings', {})
    
    async def get_system_setting(self, key: str, default: Any = None) -> Any:
        """获取指定系统设置"""
        settings = await self.get_system_settings()
        return settings.get(key, default)
    
    def invalidate_cache(self):
        """使缓存失效"""
        self._cache = None
        self._cache_time = None
        logger.info("🔄 配置缓存已失效")


# 全局单例
provider = ConfigProvider()


# 便捷函数
async def get_llm_config(provider_name: str, model_name: str) -> Optional[Dict[str, Any]]:
    """获取LLM配置"""
    return await provider.get_llm_config(provider_name, model_name)


async def get_data_source_config(name: str) -> Optional[Dict[str, Any]]:
    """获取数据源配置"""
    return await provider.get_data_source_config(name)


async def get_system_setting(key: str, default: Any = None) -> Any:
    """获取系统设置"""
    return await provider.get_system_setting(key, default)


async def get_system_settings() -> Dict[str, Any]:
    """获取所有系统设置"""
    return await provider.get_system_settings()
