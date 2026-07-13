"""
数据源优先级管理

用途：管理数据源的优先级，实现高优先级覆盖低优先级的策略
"""
from typing import Optional, Dict
import logging
from app.core.database import get_mongo_db

logger = logging.getLogger(__name__)


class DataSourcePriorityManager:
    """数据源优先级管理器"""
    
    # 缓存优先级配置（避免频繁查询数据库）
    _priority_cache: Dict[str, int] = {}
    _cache_initialized = False
    
    @classmethod
    async def get_priority(cls, data_source: str) -> int:
        """
        获取数据源的优先级
        
        Args:
            data_source: 数据源名称（小写）
            
        Returns:
            int: 优先级（数字越大优先级越高，0表示未配置）
        """
        if not data_source:
            return 0
        
        data_source = data_source.lower()
        
        # 初始化缓存
        if not cls._cache_initialized:
            await cls._load_priority_cache()
        
        # 从缓存获取
        return cls._priority_cache.get(data_source, 0)
    
    @classmethod
    async def _load_priority_cache(cls):
        """从数据库加载优先级配置到缓存"""
        try:
            db = get_mongo_db()
            
            # 查询所有数据源配置
            cursor = db.datasource_groupings.find({
                'enabled': True
            })
            
            cls._priority_cache.clear()
            
            async for doc in cursor:
                data_source_type = doc.get('data_source_type', '').lower()
                priority = doc.get('priority', 0)
                
                # 取最高优先级（如果同一个数据源有多个配置）
                if data_source_type:
                    current_priority = cls._priority_cache.get(data_source_type, 0)
                    cls._priority_cache[data_source_type] = max(current_priority, priority)
            
            cls._cache_initialized = True
            logger.info(f"✅ 优先级缓存已加载: {cls._priority_cache}")
            
        except Exception as e:
            logger.error(f"❌ 加载优先级配置失败: {e}")
            cls._cache_initialized = True  # 标记为已初始化，避免重复尝试
    
    @classmethod
    async def refresh_cache(cls):
        """刷新优先级缓存"""
        cls._cache_initialized = False
        await cls._load_priority_cache()
    
    @classmethod
    async def should_overwrite(
        cls,
        current_data_source: str,
        existing_data_source: Optional[str]
    ) -> bool:
        """
        判断是否应该覆盖已有数据
        
        策略：
        1. 如果数据库中没有数据，直接写入
        2. 如果当前数据源优先级 >= 已有数据源优先级，覆盖
        3. 如果当前数据源优先级 < 已有数据源优先级，跳过
        
        Args:
            current_data_source: 当前数据源名称
            existing_data_source: 已有数据的数据源名称（None表示数据库中没有数据）
            
        Returns:
            bool: True表示应该覆盖，False表示应该跳过
        """
        # 数据库中没有数据，直接写入
        if not existing_data_source:
            return True
        
        # 获取优先级
        current_priority = await cls.get_priority(current_data_source)
        existing_priority = await cls.get_priority(existing_data_source)
        
        # 当前优先级 >= 已有优先级，覆盖
        should_write = current_priority >= existing_priority
        
        if not should_write:
            logger.debug(
                f"⏭️ 跳过写入: {current_data_source}(优先级{current_priority}) "
                f"< {existing_data_source}(优先级{existing_priority})"
            )
        
        return should_write
    
    @classmethod
    def get_default_priority(cls, data_source: str) -> int:
        """
        获取默认优先级（当数据库配置不可用时使用）
        
        Args:
            data_source: 数据源名称
            
        Returns:
            int: 默认优先级
        """
        default_priorities = {
            'tushare': 5,
            'tushare_rtk': 5,
            'akshare': 2,
            'baostock': 1,
        }
        
        return default_priorities.get(data_source.lower(), 0)


# 同步版本（用于非异步环境）
class DataSourcePriorityManagerSync:
    """数据源优先级管理器（同步版本）"""
    
    @staticmethod
    def get_default_priority(data_source: str) -> int:
        """获取默认优先级"""
        return DataSourcePriorityManager.get_default_priority(data_source)
    
    @staticmethod
    def should_overwrite_sync(
        current_data_source: str,
        existing_data_source: Optional[str]
    ) -> bool:
        """
        判断是否应该覆盖已有数据（同步版本，使用默认优先级）
        
        Args:
            current_data_source: 当前数据源名称
            existing_data_source: 已有数据的数据源名称
            
        Returns:
            bool: True表示应该覆盖，False表示应该跳过
        """
        if not existing_data_source:
            return True
        
        current_priority = DataSourcePriorityManagerSync.get_default_priority(current_data_source)
        existing_priority = DataSourcePriorityManagerSync.get_default_priority(existing_data_source)
        
        return current_priority >= existing_priority
