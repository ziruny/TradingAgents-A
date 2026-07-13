"""
配置管理路由 - 主入口
保持向后兼容，统一注册所有配置相关路由
"""

from fastapi import APIRouter

# 导入所有子路由
from .core.config import llm_config, datasource_config, system_config, analysis_params

# 创建主路由器
router = APIRouter()

# 注册所有子路由（保持原有的API路径）
router.include_router(llm_config.router, tags=["配置管理-LLM"])
router.include_router(datasource_config.router, tags=["配置管理-数据源"])
router.include_router(system_config.router, tags=["配置管理-系统"])
router.include_router(analysis_params.router, tags=["配置管理-分析参数"])

__all__ = ['router']
