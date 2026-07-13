"""
Routers 包初始化文件
提供统一的路由注册和向后兼容的导入路径

重构说明：
- 所有路由已移动到子目录（core/data/analysis/user/system）
- 通过此文件统一注册所有路由
- 保持旧的API路径不变
"""

from fastapi import APIRouter

# ============================================
# Core Routers
# ============================================
from .core import auth, rbac, scheduler, websocket

# ============================================
# Data Routers - Stock
# ============================================
from .data.stock import stock_data, stocks, multi_market_stocks, industry

# ============================================
# Data Routers - Quotes
# ============================================
from .data.quotes import historical_data, realtime_quotes, quotes, monitoring

# ============================================
# Data Routers - Financial
# ============================================
from .data.financial import financial_data

# ============================================
# Data Routers - News
# ============================================
from .data.news import news_data, social_media

# ============================================
# Data Routers - Sync
# ============================================
from .data.sync import (
    stock_sync, multi_source_sync, multi_period_sync, sync,
    tushare_init, akshare_init, baostock_init
)

# ============================================
# Data Routers - Cache & Database
# ============================================
from .data.cache import cache
from .data.database import database

# ============================================
# Hot Spot Routers
# ============================================
from .hot_spot import hot_spot

# ============================================
# Engine Routers
# ============================================
from .engine import engine_routes

# ============================================
# User Routers
# ============================================
from .user import favorites, tags, paper
from .user.subscription import subscription, subscription_plan
from .user.quota import quota_admin

# ============================================
# System Routers
# ============================================
from .system import (
    operation_logs, internal_messages, notifications,
    logs, queue, sse, health
)

# ============================================
# 保留在根目录的路由（需要拆分的大文件）
# 这些文件暂时不在模块级别导入，避免循环依赖
# ============================================
# from . import config, analysis_routes, sentiment, system_config


# ============================================
# 创建主路由器
# ============================================
api_router = APIRouter()


def register_all_routes(app_router: APIRouter):
    """
    注册所有路由到主路由器
    保持原有的API路径不变
    """
    
    # 延迟导入大文件，避免循环依赖
    from . import config, analysis_routes, system_config
    
    # ==================== Core Routes ====================
    app_router.include_router(health.router, prefix="/api", tags=["health"])
    app_router.include_router(auth.router, prefix="/api/auth", tags=["authentication"])
    app_router.include_router(rbac.admin_router, prefix="/api", tags=["rbac-admin"])
    app_router.include_router(scheduler.router, tags=["scheduler"])
    app_router.include_router(websocket.router, prefix="/api", tags=["websocket"])
    
    # ==================== Data Routes - Stock ====================
    app_router.include_router(stock_data.router, tags=["stock-data"])
    app_router.include_router(stocks.router, prefix="/api", tags=["stocks"])
    app_router.include_router(multi_market_stocks.router, prefix="/api", tags=["multi-market"])
    app_router.include_router(industry.router, tags=["industry"])
    
    # ==================== Data Routes - Quotes ====================
    app_router.include_router(historical_data.router, tags=["historical-data"])
    app_router.include_router(realtime_quotes.router, tags=["realtime-quotes"])
    app_router.include_router(quotes.router, tags=["quotes"])
    app_router.include_router(monitoring.router, tags=["monitoring"])
    
    # ==================== Data Routes - Financial ====================
    app_router.include_router(financial_data.router, tags=["financial-data"])
    
    # ==================== Data Routes - News ====================
    app_router.include_router(news_data.router, tags=["news-data"])
    app_router.include_router(social_media.router, tags=["social-media"])
    
    # ==================== Data Routes - Sync ====================
    app_router.include_router(stock_sync.router, tags=["stock-sync"])
    app_router.include_router(multi_source_sync.router)
    app_router.include_router(multi_period_sync.router, tags=["multi-period-sync"])
    app_router.include_router(sync.router)
    app_router.include_router(tushare_init.router, prefix="/api", tags=["tushare-init"])
    app_router.include_router(akshare_init.router, prefix="/api", tags=["akshare-init"])
    app_router.include_router(baostock_init.router, prefix="/api", tags=["baostock-init"])
    
    # ==================== Data Routes - Cache & Database ====================
    app_router.include_router(cache.router, tags=["cache"])
    app_router.include_router(database.router, prefix="/api/system", tags=["database"])
    
    # ==================== Analysis Routes ====================
    app_router.include_router(analysis_routes.router, prefix="/api/analysis", tags=["analysis"])
    # technical_analysis 已在 analysis_routes.router 中注册，不需要重复注册
    
    # ==================== Hot Spot Routes ====================
    app_router.include_router(hot_spot.router, prefix="/api/hot-spot", tags=["hot-spot"])

    # ==================== Engine Routes ====================
    app_router.include_router(engine_routes.router, tags=["smart-analysis"])
    
    # ==================== User Routes ====================
    app_router.include_router(favorites.router, prefix="/api", tags=["favorites"])
    app_router.include_router(tags.router, prefix="/api", tags=["tags"])
    app_router.include_router(paper.router, prefix="/api", tags=["paper-trading"])
    app_router.include_router(subscription.router, prefix="/api", tags=["subscription"])
    app_router.include_router(subscription.admin_router, prefix="/api", tags=["subscription-admin"])
    app_router.include_router(subscription_plan.admin_router, prefix="/api", tags=["subscription-plans"])
    app_router.include_router(quota_admin.router, prefix="/api", tags=["quota-admin"])

    # ==================== System Routes ====================
    app_router.include_router(operation_logs.router, prefix="/api/system", tags=["operation_logs"])
    app_router.include_router(internal_messages.router, tags=["internal-messages"])
    app_router.include_router(notifications.router, prefix="/api", tags=["notifications"])
    app_router.include_router(logs.router, prefix="/api/system", tags=["logs"])
    app_router.include_router(queue.router, prefix="/api/queue", tags=["queue"])
    app_router.include_router(sse.router, prefix="/api/stream", tags=["streaming"])
    
    # ==================== Config & System Routes ====================
    app_router.include_router(config.router, prefix="/api/config", tags=["config"])

    app_router.include_router(system_config.router, prefix="/api/system", tags=["system"])


# 注册所有路由到主路由器
# 注意：不在模块级别自动注册，由 main.py 调用
# register_all_routes(api_router)


# ============================================
# 导出列表（用于 from app.routers import *）
# ============================================
__all__ = [
    # 主路由器
    'api_router',
    'register_all_routes',
    
    # Core
    'auth',
    'rbac',
    'scheduler',
    'websocket',
    
    # Data - Stock
    'stock_data',
    'stocks',
    'multi_market_stocks',
    'industry',
    
    # Data - Quotes
    'historical_data',
    'realtime_quotes',
    'quotes',
    'monitoring',
    
    # Data - Financial
    'financial_data',
    
    # Data - News
    'news_data',
    'social_media',
    
    # Data - Sync
    'stock_sync',
    'multi_source_sync',
    'multi_period_sync',
    'sync',
    'tushare_init',
    'akshare_init',
    'baostock_init',
    
    # Data - Cache & Database
    'cache',
    'database',
    
    # Analysis
    'analysis_routes',
    
    # Hot Spot
    'hot_spot',

    # Engine
    'engine_routes',
    
    # User
    'favorites',
    'tags',
    'subscription',
    'subscription_plan',
    'quota_admin',

    # System
    'operation_logs',
    'internal_messages',
    'notifications',
    'logs',
    'queue',
    'sse',
    'health',
    
    # Config
    'config',
    'system_config',
]
