"""
同步配置访问包装器
为非异步代码提供配置访问
"""
import asyncio
import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)


def _run_async(coro):
    """安全地运行异步函数"""
    try:
        # 尝试获取当前事件循环
        loop = asyncio.get_running_loop()
        # 如果有运行中的循环，不能使用 asyncio.run
        logger.warning("⚠️ 检测到运行中的事件循环，使用线程池执行异步操作")
        # 使用线程池执行（避免嵌套循环）
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(asyncio.run, coro)
            return future.result(timeout=10)
    except RuntimeError:
        # 没有运行中的事件循环，可以安全使用 asyncio.run
        return asyncio.run(coro)


def get_system_setting_sync(key: str, default: Any = None) -> Any:
    """同步获取系统设置"""
    try:
        from app.core.config_provider import get_system_setting
        return _run_async(get_system_setting(key, default))
    except Exception as e:
        logger.error(f"❌ 获取系统设置失败 {key}: {e}")
        return default


def get_system_settings_sync() -> Dict[str, Any]:
    """同步获取所有系统设置"""
    try:
        from app.core.config_provider import get_system_settings
        return _run_async(get_system_settings())
    except Exception as e:
        logger.error(f"❌ 获取系统设置失败: {e}")
        return {}


def get_data_source_config_sync(name: str) -> Optional[Dict[str, Any]]:
    """同步获取数据源配置"""
    try:
        from app.core.config_provider import get_data_source_config
        return _run_async(get_data_source_config(name))
    except Exception as e:
        logger.error(f"❌ 获取数据源配置失败 {name}: {e}")
        return None


def get_llm_config_sync(provider: str, model_name: str) -> Optional[Dict[str, Any]]:
    """同步获取LLM配置"""
    try:
        from app.core.config_provider import get_llm_config
        return _run_async(get_llm_config(provider, model_name))
    except Exception as e:
        logger.error(f"❌ 获取LLM配置失败 {provider}/{model_name}: {e}")
        return None


def get_mongodb_db_sync():
    """同步获取MongoDB数据库连接"""
    try:
        from app.core.database import get_mongo_db_sync
        return get_mongo_db_sync()
    except Exception as e:
        logger.error(f"❌ 获取MongoDB连接失败: {e}")
        return None


# 兼容旧接口
def get_data_dir_sync(default: str = './data') -> str:
    """获取数据目录"""
    return get_system_setting_sync('data_dir', default)


def get_cache_dir_sync(default: str = './data/cache') -> str:
    """获取缓存目录"""
    return get_system_setting_sync('cache_dir', default)


def get_results_dir_sync(default: str = './results') -> str:
    """获取结果目录"""
    return get_system_setting_sync('results_dir', default)


# runtime_settings 兼容接口
def get_float(env_var: str, system_key: str = None, default: float = 0.0) -> float:
    """获取浮点配置（兼容runtime_settings）"""
    # 优先从环境变量
    import os
    env_val = os.getenv(env_var)
    if env_val:
        try:
            return float(env_val)
        except:
            pass
    
    # 从系统设置
    if system_key:
        return float(get_system_setting_sync(system_key, default))
    return default


def get_int(env_var: str, system_key: str = None, default: int = 0) -> int:
    """获取整数配置（兼容runtime_settings）"""
    # 优先从环境变量
    import os
    env_val = os.getenv(env_var)
    if env_val:
        try:
            return int(env_val)
        except:
            pass
    
    # 从系统设置
    if system_key:
        return int(get_system_setting_sync(system_key, default))
    return default


def get_bool(env_var: str, system_key: str = None, default: bool = False) -> bool:
    """获取布尔配置（兼容runtime_settings）"""
    # 优先从环境变量
    import os
    env_val = os.getenv(env_var)
    if env_val:
        return str(env_val).strip().lower() in ("1", "true", "yes", "on")
    
    # 从系统设置
    if system_key:
        val = get_system_setting_sync(system_key, default)
        if isinstance(val, bool):
            return val
        return str(val).strip().lower() in ("1", "true", "yes", "on")
    return default


def get_timezone_name(default: str = "Asia/Shanghai") -> str:
    """获取时区名称"""
    import os
    # 优先从环境变量
    for env_key in ("APP_TIMEZONE", "TIMEZONE", "TA_TIMEZONE"):
        val = os.getenv(env_key)
        if val:
            return val.strip()
    
    # 从系统设置
    return get_system_setting_sync('app_timezone', default)


def use_app_cache_enabled(default: bool = False) -> bool:
    """是否启用应用缓存"""
    return get_bool("TA_USE_APP_CACHE", "ta_use_app_cache", default)


__all__ = [
    'get_system_setting_sync',
    'get_system_settings_sync',
    'get_data_source_config_sync',
    'get_llm_config_sync',
    'get_mongodb_db_sync',
    'get_data_dir_sync',
    'get_cache_dir_sync',
    'get_results_dir_sync',
    # runtime_settings兼容
    'get_float',
    'get_int', 
    'get_bool',
    'get_timezone_name',
    'use_app_cache_enabled',
]
