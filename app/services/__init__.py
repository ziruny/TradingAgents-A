"""
Services 包初始化文件
提供向后兼容的导入路径

重构说明：
- 所有服务已移动到子目录（core/data/analysis/user/system/utils）
- 通过此文件重新导出，保持旧的导入路径有效
- 旧路径：from app.services.config_service import ConfigService
- 新路径：from app.services.core.config.config_service import ConfigService
- 兼容路径：from app.services import ConfigService
"""

# ============================================
# Core Services
# ============================================
from .core.config.config_service import ConfigService, config_service
from .core.auth_service import AuthService
from .core.rbac_service import RBACService
from .core.scheduler_service import SchedulerService, set_scheduler_instance
from .core.websocket_manager import WebSocketManager

# ============================================
# Data Services - Stock
# ============================================
from .data.stock.stock_data_service import StockDataService
from .data.stock.unified_stock_service import UnifiedStockService
from .data.stock.stock_data_standardizer import StockDataStandardizer

# ============================================
# Data Services - Quotes
# ============================================
from .data.quotes.historical_data_service import HistoricalDataService
from .data.quotes.quotes_service import QuotesService
from .data.quotes.quotes_monitor_service import QuotesMonitorService

# ============================================
# Data Services - Financial
# ============================================
from .data.financial.financial_data_service import FinancialDataService

# ============================================
# Data Services - News
# ============================================
from .data.news.news_data_service import NewsDataService
from .data.news.social_media_service import SocialMediaService

# ============================================
# Data Services - Sync
# ============================================
from .data.sync.basics_sync_service import BasicsSyncService
from .data.sync.multi_source_basics_sync_service import MultiSourceBasicsSyncService
from .data.sync.industry_sync_service import IndustrySyncService
from .data.sync.sync_monitor import SyncMonitor

# ============================================
# Data Services - Adapter
# ============================================
from .data.adapter.data_adapter import UnifiedDataAdapter
from .data.adapter.data_source_priority import DataSourcePriorityManager
from .data.adapter.data_consistency_checker import DataConsistencyChecker

# ============================================
# Data Services - Database
# ============================================
from .data.database.database_service import DatabaseService

# ============================================
# Analysis Services
# ============================================
from .analysis.simple_analysis_service import SimpleAnalysisService
from .analysis.analysis_service import AnalysisService

# ============================================
# User Services
# ============================================
from .user.user_service import UserService, user_service
from .user.favorites_service import FavoritesService
from .user.tags_service import TagsService
from .user.subscription.subscription_service import SubscriptionService
from .user.subscription.subscription_plan_service import SubscriptionPlanService
from .user.quota.quota_service import QuotaService, quota_service

# ============================================
# System Services
# ============================================
from .system.operation_log_service import OperationLogService
from .system.internal_message_service import InternalMessageService
from .system.notifications_service import NotificationsService
from .system.log_export_service import LogExportService

from .system.queue.queue_service import QueueService
from .system.cache.memory_state_manager import MemoryStateManager

# ============================================
# Utils
# ============================================
from .utils.config_provider import ConfigProvider
from .utils.error_handlers import RateLimitHandler, DataValidationHandler


# ============================================
# 导出列表（用于 from app.services import *）
# ============================================
__all__ = [
    # Core
    'ConfigService',
    'config_service',
    'AuthService',
    'RBACService',
    'SchedulerService',
    'set_scheduler_instance',
    'WebSocketManager',
    # Data - Stock
    'StockDataService',
    'UnifiedStockService',
    'StockDataStandardizer',
    # Data - Quotes
    'HistoricalDataService',
    'QuotesService',
    'QuotesMonitorService',
    # Data - Financial
    'FinancialDataService',
    # Data - News
    'NewsDataService',
    'SocialMediaService',
    # Data - Sync
    'BasicsSyncService',
    'MultiSourceBasicsSyncService',
    'IndustrySyncService',
    'SyncMonitor',
    # Data - Adapter
    'UnifiedDataAdapter',
    'DataSourcePriorityManager',
    'DataConsistencyChecker',
    # Data - Database
    'DatabaseService',
    # Analysis
    'SimpleAnalysisService',
    'AnalysisService',
    # User
    'UserService',
    'user_service',
    'FavoritesService',
    'TagsService',
    'SubscriptionService',
    'SubscriptionPlanService',
    'QuotaService',
    'quota_service',
    # System
    'OperationLogService',
    'InternalMessageService',
    'NotificationsService',
    'LogExportService',

    'QueueService',
    'MemoryStateManager',
    # Utils
    'ConfigProvider',
    'RateLimitHandler',
    'DataValidationHandler',
]
