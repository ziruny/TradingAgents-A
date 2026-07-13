"""
TradingAgents-A FastAPI Backend
主应用程序入口

Copyright (c) 2025 TradingAgents-A Contributors
Copyright (c) 2024 hsliuping (TradingAgents-CN)

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
"""

# ⚠️ 必须在所有导入之前加载环境变量
from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
import uvicorn
import logging
import time
from datetime import datetime
from app.utils.timezone import now_utc_naive
from contextlib import asynccontextmanager
import asyncio
from pathlib import Path

from app.core.config import settings
from app.core.database import init_db, close_db
from app.core.logging_config import setup_logging
# 导入统一的路由注册器
from app.routers import api_router, register_all_routes
from app.services import MultiSourceBasicsSyncService, set_scheduler_instance
from app.worker.tushare_sync_service import (
    run_tushare_basic_info_sync,
    run_tushare_financial_sync,
    run_tushare_status_check
)
from app.worker.akshare_sync_service import (
    run_akshare_basic_info_sync,
    run_akshare_financial_sync,
    run_akshare_status_check
)
from app.worker.baostock_sync_service import (
    run_baostock_basic_info_sync,
    run_baostock_status_check
)
from app.worker.daily_rtk_sync_service import JOB_KEY as DAILY_RTK_JOB_KEY
# 港股和美股改为按需获取+缓存模式，不再需要定时同步任务
# from app.worker.hk_sync_service import ...
# from app.worker.us_sync_service import ...
from app.middleware.operation_log_middleware import OperationLogMiddleware
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger


def get_version() -> str:
    """从 VERSION 文件读取版本号"""
    try:
        version_file = Path(__file__).parent.parent / "VERSION"
        if version_file.exists():
            return version_file.read_text(encoding='utf-8').strip()
    except Exception:
        pass
    return "1.0.0"  # 默认版本号


async def _print_config_summary(logger):
    """显示配置摘要"""
    try:
        logger.info("=" * 70)
        logger.info("📋 TradingAgents-A Configuration Summary")
        logger.info("=" * 70)

        # .env 文件路径信息
        import os
        from pathlib import Path
        
        current_dir = Path.cwd()
        logger.info(f"📁 Current working directory: {current_dir}")
        
        # 检查可能的 .env 文件位置
        env_files_to_check = [
            current_dir / ".env",
            current_dir / "app" / ".env",
            Path(__file__).parent.parent / ".env",  # 项目根目录
        ]
        
        logger.info("🔍 Checking .env file locations:")
        env_file_found = False
        for env_file in env_files_to_check:
            if env_file.exists():
                logger.info(f"  ✅ Found: {env_file} (size: {env_file.stat().st_size} bytes)")
                env_file_found = True
                # 显示文件的前几行（隐藏敏感信息）
                try:
                    with open(env_file, 'r', encoding='utf-8') as f:
                        lines = f.readlines()[:5]  # 只读前5行
                        logger.info(f"     Preview (first 5 lines):")
                        for i, line in enumerate(lines, 1):
                            # 隐藏包含密码、密钥等敏感信息的行
                            if any(keyword in line.upper() for keyword in ['PASSWORD', 'SECRET', 'KEY', 'TOKEN']):
                                logger.info(f"       {i}: {line.split('=')[0]}=***")
                            else:
                                logger.info(f"       {i}: {line.strip()}")
                except Exception as e:
                    logger.warning(f"     Could not preview file: {e}")
            else:
                logger.info(f"  ❌ Not found: {env_file}")
        
        if not env_file_found:
            logger.warning("⚠️  No .env file found in checked locations")
        
        # Pydantic Settings 配置加载状态
        logger.info("⚙️  Pydantic Settings Configuration:")
        logger.info(f"  • Settings class: {settings.__class__.__name__}")
        logger.info(f"  • Config source: {getattr(settings.model_config, 'env_file', 'Not specified')}")
        logger.info(f"  • Encoding: {getattr(settings.model_config, 'env_file_encoding', 'Not specified')}")
        
        # 显示一些关键配置值的来源（环境变量 vs 默认值）
        key_settings = ['HOST', 'PORT', 'DEBUG', 'MONGODB_HOST', 'REDIS_HOST']
        logger.info("  • Key settings sources:")
        for setting_name in key_settings:
            env_var_name = setting_name
            env_value = os.getenv(env_var_name)
            config_value = getattr(settings, setting_name, None)
            if env_value is not None:
                logger.info(f"    - {setting_name}: from environment variable ({config_value})")
            else:
                logger.info(f"    - {setting_name}: using default value ({config_value})")
        
        # 环境信息
        env = "Production" if settings.is_production else "Development"
        logger.info(f"Environment: {env}")

        # 数据库连接
        logger.info(f"MongoDB: {settings.MONGODB_HOST}:{settings.MONGODB_PORT}/{settings.MONGODB_DATABASE}")
        logger.info(f"Redis: {settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}")

        # 代理配置
        import os
        if settings.HTTP_PROXY or settings.HTTPS_PROXY:
            logger.info("Proxy Configuration:")
            if settings.HTTP_PROXY:
                logger.info(f"  HTTP_PROXY: {settings.HTTP_PROXY}")
            if settings.HTTPS_PROXY:
                logger.info(f"  HTTPS_PROXY: {settings.HTTPS_PROXY}")
            if settings.NO_PROXY:
                # 只显示前3个域名
                no_proxy_list = settings.NO_PROXY.split(',')
                if len(no_proxy_list) <= 3:
                    logger.info(f"  NO_PROXY: {settings.NO_PROXY}")
                else:
                    logger.info(f"  NO_PROXY: {','.join(no_proxy_list[:3])}... ({len(no_proxy_list)} domains)")
            logger.info(f"  ✅ Proxy environment variables set successfully")
        else:
            logger.info("Proxy: Not configured (direct connection)")

        # 检查大模型配置
        try:
            from app.services.core.config.config_service import config_service
            config = await config_service.get_system_config()
            if config and config.llm_configs:
                enabled_llms = [llm for llm in config.llm_configs if llm.enabled]
                logger.info(f"Enabled LLMs: {len(enabled_llms)}")
                if enabled_llms:
                    for llm in enabled_llms[:3]:  # 只显示前3个
                        logger.info(f"  • {llm.provider}: {llm.model_name}")
                    if len(enabled_llms) > 3:
                        logger.info(f"  • ... and {len(enabled_llms) - 3} more")
                else:
                    logger.warning("⚠️  No LLM enabled. Please configure at least one LLM in Web UI.")
            else:
                logger.warning("⚠️  No LLM configured. Please configure at least one LLM in Web UI.")
        except Exception as e:
            logger.warning(f"⚠️  Failed to check LLM configs: {e}")

        # 检查数据源配置
        try:
            if config and config.data_source_configs:
                enabled_sources = [ds for ds in config.data_source_configs if ds.enabled]
                logger.info(f"Enabled Data Sources: {len(enabled_sources)}")
                if enabled_sources:
                    for ds in enabled_sources[:3]:  # 只显示前3个
                        logger.info(f"  • {ds.type.value}: {ds.name}")
                    if len(enabled_sources) > 3:
                        logger.info(f"  • ... and {len(enabled_sources) - 3} more")
            else:
                logger.info("Data Sources: Using default (AKShare)")
        except Exception as e:
            logger.warning(f"⚠️  Failed to check data source configs: {e}")

        logger.info("=" * 70)
    except Exception as e:
        logger.error(f"Failed to print config summary: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时初始化
    setup_logging()
    logger = logging.getLogger("app.main")

    # 验证启动配置
    try:
        from app.core.startup_validator import validate_startup_config
        validate_startup_config()
    except Exception as e:
        logger.error(f"配置验证失败: {e}")
        raise

    await init_db()

    #  配置桥接：将统一配置写入环境变量，供 TradingAgents 核心库使用
    try:
        from app.core.config_bridge import bridge_config_to_env
        bridge_config_to_env()
    except Exception as e:
        logger.warning(f"⚠️  配置桥接失败: {e}")
        logger.warning("⚠️  TradingAgents 将使用 .env 文件中的配置")

    # Apply dynamic settings (log_level, enable_monitoring) from ConfigProvider
    try:
        from app.services.utils.config_provider import provider as config_provider  # local import to avoid early DB init issues
        eff = await config_provider.get_effective_system_settings()
        desired_level = str(eff.get("log_level", "INFO")).upper()
        setup_logging(log_level=desired_level)
        for name in ("webapi", "worker", "uvicorn", "fastapi"):
            logging.getLogger(name).setLevel(desired_level)
        try:
            from app.middleware.operation_log_middleware import set_operation_log_enabled
            set_operation_log_enabled(bool(eff.get("enable_monitoring", True)))
        except Exception:
            pass
    except Exception as e:
        logging.getLogger("webapi").warning(f"Failed to apply dynamic settings: {e}")

    # 显示配置摘要
    await _print_config_summary(logger)

    logger.info("TradingAgents-A FastAPI backend started")

    # 🔥 确保历史数据服务索引存在（包括优化索引）
    try:
        from app.services import HistoricalDataService
        historical_service = HistoricalDataService()
        await historical_service.initialize()
        # 索引已在 initialize() 中创建，这里只是确保服务已初始化
        logger.info("✅ 历史数据服务索引已确保")
    except Exception as e:
        logger.warning(f"⚠️ 历史数据服务初始化失败: {e}")

    # 启动每日定时任务：可配置
    scheduler: AsyncIOScheduler | None = None
    try:
        from croniter import croniter
    except Exception:
        croniter = None  # 可选依赖
    try:
        scheduler = AsyncIOScheduler(
            timezone=settings.TIMEZONE,
            job_defaults={
                # 同一任务最多同时运行 1 个实例，防止上次未完成时下次重复触发
                'max_instances': 1,
                # 错过触发时间后，在 grace 时间内仍可补跑；超过则直接丢弃
                # 设为 1 小时，避免重启后大量 misfire 任务同时涌入
                'misfire_grace_time': 3600,
                # 同一任务多次 misfire 时只补跑最新一次，不堆积
                'coalesce': True,
            }
        )

        # 使用多数据源同步服务（支持自动切换）
        multi_source_service = MultiSourceBasicsSyncService()

        # ❌ 禁用自动同步和定时同步
        # 用户需要时可以在"多数据源管理"页面手动触发同步
        # 数据源会按照降级顺序自动选择：Tushare > AKShare > BaoStock
        logger.info("📊 股票基础信息同步: 已禁用自动同步，请在多数据源管理页面手动触发")

        # 额度预扣超时回收（每5分钟）
        async def run_quota_reservation_recovery():
            try:
                from app.services.user.quota.quota_service import quota_service

                result = await quota_service.recover_expired_reservations(limit=500)
                recovered = int(result.get("recovered") or 0)
                if recovered > 0:
                    logger.info(f"✅ 额度预扣超时回收完成: recovered={recovered}")
            except Exception as e:
                logger.warning(f"⚠️ 额度预扣超时回收失败(忽略): {e}")

        scheduler.add_job(
            run_quota_reservation_recovery,
            IntervalTrigger(minutes=5, timezone=settings.TIMEZONE),
            id="quota_reservation_recover",
            name="额度预扣超时回收",
            replace_existing=True,
        )

        # Tushare统一数据同步任务配置
        logger.info("🔄 配置Tushare统一数据同步任务...")

        # 基础信息同步任务
        scheduler.add_job(
            run_tushare_basic_info_sync,
            CronTrigger.from_crontab(settings.TUSHARE_BASIC_INFO_SYNC_CRON, timezone=settings.TIMEZONE),
            id="tushare_basic_info_sync",
            name="股票基础信息同步（Tushare）",
            kwargs={"force_update": True}
        )
        if not (settings.TUSHARE_UNIFIED_ENABLED and settings.TUSHARE_BASIC_INFO_SYNC_ENABLED):
            scheduler.pause_job("tushare_basic_info_sync")
            logger.info(f"⏸️ Tushare基础信息同步已添加但暂停: {settings.TUSHARE_BASIC_INFO_SYNC_CRON}")
        else:
            logger.info(f"📅 Tushare基础信息同步已配置: {settings.TUSHARE_BASIC_INFO_SYNC_CRON}")

        logger.info(f"ℹ️ Tushare 实时行情调度已停用，统一收敛到 {DAILY_RTK_JOB_KEY} 主链")

        logger.info("ℹ️ Tushare 独立历史调度已停用，统一收敛到 historical_quotes_sync 主链")

        # 财务数据同步任务
        scheduler.add_job(
            run_tushare_financial_sync,
            CronTrigger.from_crontab(settings.TUSHARE_FINANCIAL_SYNC_CRON, timezone=settings.TIMEZONE),
            id="tushare_financial_sync",
            name="财务数据同步（Tushare）"
        )
        if not (settings.TUSHARE_UNIFIED_ENABLED and settings.TUSHARE_FINANCIAL_SYNC_ENABLED):
            scheduler.pause_job("tushare_financial_sync")
            logger.info(f"⏸️ Tushare财务数据同步已添加但暂停: {settings.TUSHARE_FINANCIAL_SYNC_CRON}")
        else:
            logger.info(f"💰 Tushare财务数据同步已配置: {settings.TUSHARE_FINANCIAL_SYNC_CRON}")

        # 状态检查任务
        scheduler.add_job(
            run_tushare_status_check,
            CronTrigger.from_crontab(settings.TUSHARE_STATUS_CHECK_CRON, timezone=settings.TIMEZONE),
            id="tushare_status_check",
            name="数据源状态检查（Tushare）"
        )
        if not (settings.TUSHARE_UNIFIED_ENABLED and settings.TUSHARE_STATUS_CHECK_ENABLED):
            scheduler.pause_job("tushare_status_check")
            logger.info(f"⏸️ Tushare状态检查已添加但暂停: {settings.TUSHARE_STATUS_CHECK_CRON}")
        else:
            logger.info(f"🔍 Tushare状态检查已配置: {settings.TUSHARE_STATUS_CHECK_CRON}")

        # AKShare统一数据同步任务配置
        logger.info("🔄 配置AKShare统一数据同步任务...")

        # 基础信息同步任务
        scheduler.add_job(
            run_akshare_basic_info_sync,
            CronTrigger.from_crontab(settings.AKSHARE_BASIC_INFO_SYNC_CRON, timezone=settings.TIMEZONE),
            id="akshare_basic_info_sync",
            name="股票基础信息同步（AKShare）",
            kwargs={"force_update": True}
        )
        if not (settings.AKSHARE_UNIFIED_ENABLED and settings.AKSHARE_BASIC_INFO_SYNC_ENABLED):
            scheduler.pause_job("akshare_basic_info_sync")
            logger.info(f"⏸️ AKShare基础信息同步已添加但暂停: {settings.AKSHARE_BASIC_INFO_SYNC_CRON}")
        else:
            logger.info(f"📅 AKShare基础信息同步已配置: {settings.AKSHARE_BASIC_INFO_SYNC_CRON}")

        logger.info("ℹ️ AKShare 实时行情调度已移除，统一由 rt_k 主链落库")

        logger.info("ℹ️ AKShare 独立历史调度已停用，统一收敛到 historical_quotes_sync 主链")

        # 财务数据同步任务
        scheduler.add_job(
            run_akshare_financial_sync,
            CronTrigger.from_crontab(settings.AKSHARE_FINANCIAL_SYNC_CRON, timezone=settings.TIMEZONE),
            id="akshare_financial_sync",
            name="财务数据同步（AKShare）"
        )
        if not (settings.AKSHARE_UNIFIED_ENABLED and settings.AKSHARE_FINANCIAL_SYNC_ENABLED):
            scheduler.pause_job("akshare_financial_sync")
            logger.info(f"⏸️ AKShare财务数据同步已添加但暂停: {settings.AKSHARE_FINANCIAL_SYNC_CRON}")
        else:
            logger.info(f"💰 AKShare财务数据同步已配置: {settings.AKSHARE_FINANCIAL_SYNC_CRON}")

        # 状态检查任务
        scheduler.add_job(
            run_akshare_status_check,
            CronTrigger.from_crontab(settings.AKSHARE_STATUS_CHECK_CRON, timezone=settings.TIMEZONE),
            id="akshare_status_check",
            name="数据源状态检查（AKShare）"
        )
        if not (settings.AKSHARE_UNIFIED_ENABLED and settings.AKSHARE_STATUS_CHECK_ENABLED):
            scheduler.pause_job("akshare_status_check")
            logger.info(f"⏸️ AKShare状态检查已添加但暂停: {settings.AKSHARE_STATUS_CHECK_CRON}")
        else:
            logger.info(f"🔍 AKShare状态检查已配置: {settings.AKSHARE_STATUS_CHECK_CRON}")

        # BaoStock统一数据同步任务配置
        logger.info("🔄 配置BaoStock统一数据同步任务...")

        # 基础信息同步任务
        scheduler.add_job(
            run_baostock_basic_info_sync,
            CronTrigger.from_crontab(settings.BAOSTOCK_BASIC_INFO_SYNC_CRON, timezone=settings.TIMEZONE),
            id="baostock_basic_info_sync",
            name="股票基础信息同步（BaoStock）"
        )
        if not (settings.BAOSTOCK_UNIFIED_ENABLED and settings.BAOSTOCK_BASIC_INFO_SYNC_ENABLED):
            scheduler.pause_job("baostock_basic_info_sync")
            logger.info(f"⏸️ BaoStock基础信息同步已添加但暂停: {settings.BAOSTOCK_BASIC_INFO_SYNC_CRON}")
        else:
            logger.info(f"📋 BaoStock基础信息同步已配置: {settings.BAOSTOCK_BASIC_INFO_SYNC_CRON}")

        logger.info("ℹ️ BaoStock 独立日K/历史调度已停用，统一收敛到 historical_quotes_sync 主链")

        # 状态检查任务
        scheduler.add_job(
            run_baostock_status_check,
            CronTrigger.from_crontab(settings.BAOSTOCK_STATUS_CHECK_CRON, timezone=settings.TIMEZONE),
            id="baostock_status_check",
            name="数据源状态检查（BaoStock）"
        )
        if not (settings.BAOSTOCK_UNIFIED_ENABLED and settings.BAOSTOCK_STATUS_CHECK_ENABLED):
            scheduler.pause_job("baostock_status_check")
            logger.info(f"⏸️ BaoStock状态检查已添加但暂停: {settings.BAOSTOCK_STATUS_CHECK_CRON}")
        else:
            logger.info(f"🔍 BaoStock状态检查已配置: {settings.BAOSTOCK_STATUS_CHECK_CRON}")

        logger.info(f"ℹ️ rt_k 仅保留 {DAILY_RTK_JOB_KEY} 单一主链")

        # 新闻数据同步任务配置（使用AKShare同步所有股票新闻）
        logger.info("🔄 配置新闻数据同步任务...")

        from app.worker.akshare_sync_service import get_akshare_sync_service

        async def run_news_sync():
            """运行新闻同步任务 - 使用AKShare同步自选股新闻"""
            try:
                logger.info("📰 开始新闻数据同步（AKShare - 仅自选股）...")
                service = await get_akshare_sync_service()
                result = await service.sync_news_data(
                    symbols=None,  # None + favorites_only=True 表示只同步自选股
                    max_news_per_stock=settings.NEWS_SYNC_MAX_PER_SOURCE,
                    favorites_only=True  # 只同步自选股
                )
                logger.info(
                    f"✅ 新闻同步完成: "
                    f"处理{result['total_processed']}只自选股, "
                    f"成功{result['success_count']}只, "
                    f"失败{result['error_count']}只, "
                    f"新闻总数{result['news_count']}条, "
                    f"耗时{(now_utc_naive() - result['start_time']).total_seconds():.2f}秒"
                )
            except Exception as e:
                logger.error(f"❌ 新闻同步失败: {e}", exc_info=True)

        # ==================== 港股/美股数据配置 ====================
        # 港股和美股采用按需获取+缓存模式，不再配置定时同步任务
        logger.info("🇭🇰 港股数据采用按需获取+缓存模式")
        logger.info("🇺🇸 美股数据采用按需获取+缓存模式")

        scheduler.add_job(
            run_news_sync,
            CronTrigger.from_crontab(settings.NEWS_SYNC_CRON, timezone=settings.TIMEZONE),
            id="news_sync",
            name="新闻数据同步（AKShare - 仅自选股）"
        )
        if not settings.NEWS_SYNC_ENABLED:
            scheduler.pause_job("news_sync")
            logger.info(f"⏸️ 新闻数据同步已添加但暂停: {settings.NEWS_SYNC_CRON}")
        else:
            logger.info(f"📰 新闻数据同步已配置（仅自选股）: {settings.NEWS_SYNC_CRON}")

        # ==================== 股票行情数据同步任务配置 ====================
        
        # 1. 实时日线同步任务（rt_k 接口）
        async def run_daily_rtk_sync():
            """实时日线同步任务（rt_k 接口）"""
            try:
                from app.worker.daily_rtk_sync_service import get_daily_sync_service
                service = get_daily_sync_service()
                await service.sync_daily_quotes()
                logger.info("✅ 实时日线同步完成")
            except Exception as e:
                logger.error(f"❌ 实时日线同步失败: {e}", exc_info=True)
        
        scheduler.add_job(
            run_daily_rtk_sync,
            CronTrigger.from_crontab(settings.REALTIME_QUOTES_SYNC_CRON, timezone=settings.TIMEZONE),
            id=DAILY_RTK_JOB_KEY,
            name="实时日线同步（rt_k 接口）"
        )
        if not settings.REALTIME_QUOTES_SYNC_ENABLED:
            scheduler.pause_job(DAILY_RTK_JOB_KEY)
            logger.info(f"⏸️ 实时日线同步已添加但暂停: {settings.REALTIME_QUOTES_SYNC_CRON}")
        else:
            logger.info(f"📊 实时日线同步已配置: {settings.REALTIME_QUOTES_SYNC_CRON}")
        
        # 2. 历史日线同步任务（daily 接口）
        async def run_historical_quotes_sync():
            """历史行情主链同步任务（daily + daily_basic）"""
            try:
                from app.worker.historical_quotes_sync_service import get_historical_quotes_sync_service
                service = await get_historical_quotes_sync_service()
                await service.sync_latest()
                logger.info("✅ 历史行情主链同步完成")
            except Exception as e:
                logger.error(f"❌ 历史行情主链同步失败: {e}", exc_info=True)
        
        scheduler.add_job(
            run_historical_quotes_sync,
            CronTrigger.from_crontab(settings.HISTORICAL_QUOTES_SYNC_CRON, timezone=settings.TIMEZONE),
            id="historical_quotes_sync",
            name="历史行情主链同步（daily + daily_basic）"
        )
        if not settings.HISTORICAL_QUOTES_SYNC_ENABLED:
            scheduler.pause_job("historical_quotes_sync")
            logger.info(f"⏸️ 历史行情主链已添加但暂停: {settings.HISTORICAL_QUOTES_SYNC_CRON}")
        else:
            logger.info(f"📊 历史行情主链已配置: {settings.HISTORICAL_QUOTES_SYNC_CRON}")

        # 2.1 历史日线全覆盖刷新任务（仅手动触发）
        async def run_historical_quotes_full_refresh(
            start_date: str | None = None,
            end_date: str | None = None
        ):
            """历史行情主链全覆盖刷新任务（仅管理员手动触发）。"""
            try:
                from app.worker.historical_quotes_sync_service import get_historical_quotes_sync_service
                service = await get_historical_quotes_sync_service()
                result = await service.full_refresh_all_history(
                    start_date=start_date,
                    end_date=end_date
                )
                logger.info(f"✅ 历史行情主链全覆盖刷新完成: {result}")
            except Exception as e:
                logger.error(f"❌ 历史行情主链全覆盖刷新失败: {e}", exc_info=True)

        scheduler.add_job(
            run_historical_quotes_full_refresh,
            CronTrigger(year="2099", month="1", day="1", hour="0", minute="0", timezone=settings.TIMEZONE),
            id="historical_quotes_full_refresh",
            name="历史行情主链【全覆盖】"
        )
        scheduler.pause_job("historical_quotes_full_refresh")
        logger.info("📦 历史行情主链【全覆盖】任务已添加（仅手动触发，默认暂停）")

        # 2.2 复权数据全覆盖刷新任务（独立于主链，仅手动触发）
        async def run_adjusted_full_refresh():
            """复权因子全覆盖刷新任务。"""
            try:
                from app.worker.adjusted_sync_service import get_adjusted_sync_service
                service = get_adjusted_sync_service()
                total = await service.sync_adjusted_full()
                logger.info(f"✅ 复权因子全覆盖刷新完成: 更新 {total} 条")
            except Exception as e:
                logger.error(f"❌ 复权因子全覆盖刷新失败: {e}", exc_info=True)

        scheduler.add_job(
            run_adjusted_full_refresh,
            CronTrigger(year="2099", month="1", day="1", hour="0", minute="0", timezone=settings.TIMEZONE),
            id="adjusted_full_refresh",
            name="复权因子【全覆盖】"
        )
        scheduler.pause_job("adjusted_full_refresh")
        logger.info("📦 复权因子【全覆盖】任务已添加（仅手动触发，默认暂停）")

        # 3. 每日指标同步任务（daily_basic 接口）
        async def run_daily_basic_sync():
            """每日指标同步任务（daily_basic 接口）"""
            try:
                from app.worker.daily_basic_sync_service import get_daily_basic_sync_service_async
                service = await get_daily_basic_sync_service_async()
                await service.sync_daily_basic()
                logger.info("✅ 每日指标同步完成")
            except Exception as e:
                logger.error(f"❌ 每日指标同步失败: {e}", exc_info=True)

        logger.info("ℹ️ daily_basic 独立调度已移除，统一并入 historical_quotes_sync 主链")
        
        # ==================== 技术分析任务配置 ====================
        # ❌ 已删除全量技术分析调度器（每天18:00）
        # 原因：
        # 1. 高级技术分析页面是实时分析，不读取 recommendations 集合
        # 2. 热点推送功能读取 hot_spot_technical 集合，不读取 recommendations 集合
        # 3. 技术分析推荐列表页面已废弃
        # 4. 每天分析5000只股票浪费资源，且数据无人使用
        logger.info("ℹ️  全量技术分析调度器已删除（无功能使用该数据）")

        scheduler.start()
        
        # ==================== 启动时立即执行一次数据同步 ====================
        logger.info("🚀 启动时检查并同步数据（如果当天数据已存在则跳过）...")
        
        logger.info("  ⏭️ 启动时不再主动触发 rt_k 实时同步，统一等待定时任务执行")
        
        # 2. 历史行情主链：启动时触发一次，自动回补缺失日期
        # 如果当天数据已完整会自动跳过，不会重复写入
        asyncio.create_task(run_historical_quotes_sync())
        logger.info("  ✅ 已触发历史行情主链（含 daily + daily_basic 自动回补）")

        logger.info("✅ 启动时数据同步任务已触发（后台执行中）")
        
        # ==================== 舆情监控任务配置 ====================
        logger.info("🔄 启动舆情监控调度器...")
        try:
            from app.services.sentiment_scheduler import start_sentiment_scheduler
            start_sentiment_scheduler()
            logger.info("✅ 舆情监控调度器已启动")
        except Exception as e:
            logger.error(f"❌ 舆情监控调度器启动失败: {e}", exc_info=True)

        # 设置调度器实例到服务中，以便API可以管理任务
        set_scheduler_instance(scheduler)
        logger.info("✅ 调度器服务已初始化")
    except Exception as e:
        logger.error(f"❌ 调度器启动失败: {e}", exc_info=True)
        raise  # 抛出异常，阻止应用启动

    try:
        yield
    finally:
        # 关闭时清理
        if scheduler:
            try:
                scheduler.shutdown(wait=False)
                logger.info("🛑 Scheduler stopped")
            except Exception as e:
                logger.warning(f"Scheduler shutdown error: {e}")
        
        # ❌ 已删除推荐调度器停止代码（调度器已删除）
        
        # 停止舆情调度器
        try:
            from app.services.sentiment_scheduler import stop_sentiment_scheduler
            stop_sentiment_scheduler()
            logger.info("🛑 Sentiment scheduler stopped")
        except Exception as e:
            logger.warning(f"Sentiment scheduler shutdown error: {e}")

        # 关闭 UserService MongoDB 连接
        try:
            from app.services.user.user_service import user_service
            user_service.close()
        except Exception as e:
            logger.warning(f"UserService cleanup error: {e}")

        await close_db()
        logger.info("TradingAgents-A FastAPI backend stopped")


# 创建FastAPI应用
app = FastAPI(
    title="TradingAgents-A API",
    description="交易分析与批量队列系统 API",
    version=get_version(),
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    lifespan=lifespan
)

# 安全中间件
if not settings.DEBUG:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=settings.ALLOWED_HOSTS
    )

# CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


# 操作日志中间件
app.add_middleware(OperationLogMiddleware)


# 请求日志中间件
@app.middleware("http")
async def log_requests(request: Request, call_next):
    start_time = time.time()

    # 跳过健康检查和静态文件请求的日志
    if request.url.path in ["/health", "/favicon.ico"] or request.url.path.startswith("/static"):
        response = await call_next(request)
        return response

    # 使用webapi logger记录请求
    logger = logging.getLogger("webapi")
    logger.info(f"🔄 {request.method} {request.url.path} - 开始处理")

    response = await call_next(request)
    process_time = time.time() - start_time

    # 记录请求完成
    status_emoji = "✅" if response.status_code < 400 else "❌"
    logger.info(f"{status_emoji} {request.method} {request.url.path} - 状态: {response.status_code} - 耗时: {process_time:.3f}s")

    return response


# 全局异常处理
# 请求ID/Trace-ID 中间件（需作为最外层，放在函数式中间件之后）
from app.middleware.request_id import RequestIDMiddleware
app.add_middleware(RequestIDMiddleware)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logging.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "Internal server error occurred",
                "request_id": getattr(request.state, "request_id", None)
            }
        }
    )


# 测试端点 - 验证中间件是否工作
@app.get("/api/test-log")
async def test_log():
    """测试日志中间件是否工作"""
    print("🧪 测试端点被调用 - 这条消息应该出现在控制台")
    return {"message": "测试成功", "timestamp": time.time()}

# ============================================
# 注册所有路由（统一路由注册）
# ============================================
register_all_routes(api_router)
app.include_router(api_router)


@app.get("/")
async def root():
    """根路径，返回API信息"""
    print("🏠 根路径被访问")
    return {
        "name": "TradingAgents-A API",
        "version": get_version(),
        "status": "running",
        "docs_url": "/docs" if settings.DEBUG else None
    }


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info",
        reload_dirs=["app"] if settings.DEBUG else None,
        reload_excludes=[
            "__pycache__",
            "*.pyc",
            "*.pyo",
            "*.pyd",
            ".git",
            ".pytest_cache",
            "*.log",
            "*.tmp"
        ] if settings.DEBUG else None,
        reload_includes=["*.py"] if settings.DEBUG else None
    )
