"""
配置管理服务 - Facade 模式
统一入口，委托给子服务处理
"""

import logging
from typing import List, Optional, Dict, Any

from .llm_config_service import LLMConfigService
from .datasource_config_service import DatasourceConfigService
from .system_config_service import SystemConfigService

logger = logging.getLogger(__name__)


class ConfigService:
    """配置服务统一入口（Facade 模式）"""

    def __init__(self, db_manager=None):
        # 初始化子服务
        self.llm = LLMConfigService(db_manager)
        self.datasource = DatasourceConfigService(db_manager)
        self.system = SystemConfigService(db_manager)
        self.db_manager = db_manager

    async def _get_db(self):
        """获取数据库连接（委托给子服务）"""
        return await self.llm._get_db()

    # ==================== LLM 配置方法（委托给 LLMConfigService）====================
    
    async def get_llm_providers(self, *args, **kwargs):
        """获取所有大模型厂家"""
        return await self.llm.get_llm_providers(*args, **kwargs)
    
    async def add_llm_provider(self, *args, **kwargs):
        """添加大模型厂家"""
        return await self.llm.add_llm_provider(*args, **kwargs)
    
    async def update_llm_provider(self, *args, **kwargs):
        """更新大模型厂家"""
        return await self.llm.update_llm_provider(*args, **kwargs)
    
    async def delete_llm_provider(self, *args, **kwargs):
        """删除大模型厂家"""
        return await self.llm.delete_llm_provider(*args, **kwargs)
    
    async def toggle_llm_provider(self, *args, **kwargs):
        """切换大模型厂家状态"""
        return await self.llm.toggle_llm_provider(*args, **kwargs)
    
    async def init_aggregator_providers(self, *args, **kwargs):
        """初始化聚合渠道厂家配置"""
        return await self.llm.init_aggregator_providers(*args, **kwargs)
    
    async def migrate_env_to_providers(self, *args, **kwargs):
        """将环境变量配置迁移到厂家管理"""
        return await self.llm.migrate_env_to_providers(*args, **kwargs)
    
    async def test_provider_api(self, *args, **kwargs):
        """测试厂家API密钥"""
        return await self.llm.test_provider_api(*args, **kwargs)
    
    async def fetch_provider_models(self, *args, **kwargs):
        """从厂家 API 获取模型列表"""
        return await self.llm.fetch_provider_models(*args, **kwargs)
    
    async def update_llm_config(self, *args, **kwargs):
        """更新大模型配置"""
        return await self.llm.update_llm_config(*args, **kwargs)
    
    async def test_llm_config(self, *args, **kwargs):
        """测试大模型配置"""
        return await self.llm.test_llm_config(*args, **kwargs)
    
    async def delete_llm_config(self, *args, **kwargs):
        """删除大模型配置"""
        return await self.llm.delete_llm_config(*args, **kwargs)
    
    async def set_default_llm(self, *args, **kwargs):
        """设置默认大模型"""
        return await self.llm.set_default_llm(*args, **kwargs)
    
    async def get_model_catalog(self, *args, **kwargs):
        """获取所有模型目录"""
        return await self.llm.get_model_catalog(*args, **kwargs)
    
    async def get_provider_models(self, *args, **kwargs):
        """获取指定厂家的模型目录"""
        return await self.llm.get_provider_models(*args, **kwargs)
    
    async def save_model_catalog(self, *args, **kwargs):
        """保存或更新模型目录"""
        return await self.llm.save_model_catalog(*args, **kwargs)
    
    async def delete_model_catalog(self, *args, **kwargs):
        """删除模型目录"""
        return await self.llm.delete_model_catalog(*args, **kwargs)
    
    async def init_default_model_catalog(self, *args, **kwargs):
        """初始化默认模型目录"""
        return await self.llm.init_default_model_catalog(*args, **kwargs)
    
    async def get_available_models(self, *args, **kwargs):
        """获取可用的模型列表"""
        return await self.llm.get_available_models(*args, **kwargs)

    # ==================== 数据源配置方法（委托给 DatasourceConfigService）====================
    
    async def get_market_categories(self, *args, **kwargs):
        """获取所有市场分类"""
        return await self.datasource.get_market_categories(*args, **kwargs)
    
    async def add_market_category(self, *args, **kwargs):
        """添加市场分类"""
        return await self.datasource.add_market_category(*args, **kwargs)
    
    async def update_market_category(self, *args, **kwargs):
        """更新市场分类"""
        return await self.datasource.update_market_category(*args, **kwargs)
    
    async def delete_market_category(self, *args, **kwargs):
        """删除市场分类"""
        return await self.datasource.delete_market_category(*args, **kwargs)
    
    async def get_datasource_groupings(self, *args, **kwargs):
        """获取所有数据源分组关系"""
        return await self.datasource.get_datasource_groupings(*args, **kwargs)
    
    async def add_datasource_to_category(self, *args, **kwargs):
        """将数据源添加到分类"""
        return await self.datasource.add_datasource_to_category(*args, **kwargs)
    
    async def remove_datasource_from_category(self, *args, **kwargs):
        """从分类中移除数据源"""
        return await self.datasource.remove_datasource_from_category(*args, **kwargs)
    
    async def update_datasource_grouping(self, *args, **kwargs):
        """更新数据源分组关系"""
        return await self.datasource.update_datasource_grouping(*args, **kwargs)
    
    async def update_category_datasource_order(self, *args, **kwargs):
        """更新分类中数据源的排序"""
        return await self.datasource.update_category_datasource_order(*args, **kwargs)
    
    async def test_data_source_config(self, *args, **kwargs):
        """测试数据源配置"""
        return await self.datasource.test_data_source_config(*args, **kwargs)
    
    async def set_default_data_source(self, *args, **kwargs):
        """设置默认数据源"""
        return await self.datasource.set_default_data_source(*args, **kwargs)

    # ==================== 系统配置方法（委托给 SystemConfigService）====================
    
    async def get_system_config(self, *args, **kwargs):
        """获取系统配置"""
        return await self.system.get_system_config(*args, **kwargs)
    
    async def save_system_config(self, *args, **kwargs):
        """保存系统配置到数据库"""
        return await self.system.save_system_config(*args, **kwargs)
    
    async def update_system_settings(self, *args, **kwargs):
        """更新系统设置"""
        return await self.system.update_system_settings(*args, **kwargs)
    
    async def get_system_settings(self, *args, **kwargs):
        """获取系统设置"""
        return await self.system.get_system_settings(*args, **kwargs)
    
    async def export_config(self, *args, **kwargs):
        """导出配置"""
        return await self.system.export_config(*args, **kwargs)
    
    async def import_config(self, *args, **kwargs):
        """导入配置"""
        return await self.system.import_config(*args, **kwargs)
    
    async def migrate_legacy_config(self, *args, **kwargs):
        """迁移传统配置"""
        return await self.system.migrate_legacy_config(*args, **kwargs)
    
    async def add_database_config(self, *args, **kwargs):
        """添加数据库配置"""
        return await self.system.add_database_config(*args, **kwargs)
    
    async def update_database_config(self, *args, **kwargs):
        """更新数据库配置"""
        return await self.system.update_database_config(*args, **kwargs)
    
    async def delete_database_config(self, *args, **kwargs):
        """删除数据库配置"""
        return await self.system.delete_database_config(*args, **kwargs)
    
    async def get_database_config(self, *args, **kwargs):
        """获取指定的数据库配置"""
        return await self.system.get_database_config(*args, **kwargs)
    
    async def get_database_configs(self, *args, **kwargs):
        """获取所有数据库配置"""
        return await self.system.get_database_configs(*args, **kwargs)
    
    async def test_database_config(self, *args, **kwargs):
        """测试数据库配置"""
        return await self.system.test_database_config(*args, **kwargs)


# 创建全局单例
config_service = ConfigService()


def get_config_service():
    """获取配置服务实例"""
    return config_service
