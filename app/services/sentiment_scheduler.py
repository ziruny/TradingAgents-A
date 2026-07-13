#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
舆情监控定时任务

负责：
1. 每20分钟自动爬取新闻
2. 每小时清理24小时前的数据
3. 每小时进行一次舆情分析
"""

import logging
from datetime import datetime, timedelta
from typing import List, Optional

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from app.core.database import get_mongo_db
from app.services.news_crawler import NewsFetcher, NewsProcessor, deduplicate_news
from tradingagents.agents.sentiment.multi_agent_analyzer import MultiAgentAnalyzer

logger = logging.getLogger(__name__)


class SentimentScheduler:
    """舆情监控定时任务调度器"""
    
    def __init__(self):
        """初始化调度器"""
        self.scheduler = AsyncIOScheduler()
        self.fetcher = NewsFetcher()
        self.processor = NewsProcessor()
        self.multi_agent_analyzer = MultiAgentAnalyzer()

    @staticmethod
    def _is_report_usable(report: Optional[dict]) -> bool:
        """判断舆情报告是否可用，避免空报告覆盖旧结果。"""
        if not isinstance(report, dict) or not report:
            return False

        key_events = report.get("key_events") or []
        industry_impact = report.get("industry_impact") or []
        return bool(key_events or industry_impact)
        
    def start(self):
        """启动定时任务"""
        try:
            # 🔥 启动时立即清理僵尸任务
            import asyncio
            asyncio.create_task(self._cleanup_zombie_tasks())
            
            # 任务1: 每20分钟爬取新闻
            self.scheduler.add_job(
                self._crawl_news_task,
                trigger=IntervalTrigger(minutes=20),
                id="crawl_news",
                name="爬取新闻数据",
                replace_existing=True,
            )
            logger.info("已添加定时任务: 每20分钟爬取新闻")
            
            # 任务2: 每小时清理24小时前的数据
            self.scheduler.add_job(
                self._cleanup_old_data_task,
                trigger=IntervalTrigger(hours=1),
                id="cleanup_old_data",
                name="清理24小时前的数据",
                replace_existing=True,
            )
            logger.info("已添加定时任务: 每小时清理24小时前的数据")
            
            # 🔥 任务2.5: 每30分钟清理僵尸任务
            self.scheduler.add_job(
                self._cleanup_zombie_tasks,
                trigger=IntervalTrigger(minutes=30),
                id="cleanup_zombie_tasks",
                name="清理僵尸分析任务",
                replace_existing=True,
            )
            logger.info("已添加定时任务: 每30分钟清理僵尸任务")
            
            # 🔥 任务3: 全局舆情分析（分时段执行）
            # 北京时间 7:00-23:59 每小时1次，0:00-6:59 每2小时1次
            import random
            random_minute = random.randint(0, 30)
            
            # 高频时段：7-23点每小时执行
            self.scheduler.add_job(
                self._global_sentiment_analysis_task,
                trigger=CronTrigger(hour='7-23', minute=random_minute),
                id="global_sentiment_analysis_peak",
                name=f"全局舆情分析-高频（7-23点每小时{random_minute}分）",
                replace_existing=True,
            )
            logger.info(f"已添加定时任务: 7-23点每小时{random_minute}分执行全局舆情分析")
            
            # 低频时段：0-6点每2小时执行（0点、2点、4点、6点）
            self.scheduler.add_job(
                self._global_sentiment_analysis_task,
                trigger=CronTrigger(hour='0,2,4,6', minute=random_minute),
                id="global_sentiment_analysis_offpeak",
                name=f"全局舆情分析-低频（0,2,4,6点{random_minute}分）",
                replace_existing=True,
            )
            logger.info(f"已添加定时任务: 0,2,4,6点{random_minute}分执行全局舆情分析")
            
            # 启动调度器
            self.scheduler.start()
            logger.info("舆情监控定时任务调度器已启动")
            
        except Exception as e:
            logger.error(f"启动定时任务失败: {e}", exc_info=True)
    
    def stop(self):
        """停止定时任务"""
        try:
            self.scheduler.shutdown()
            logger.info("舆情监控定时任务调度器已停止")
        except Exception as e:
            logger.error(f"停止定时任务失败: {e}", exc_info=True)
    
    async def _crawl_news_task(self):
        """爬取新闻任务"""
        try:
            logger.info("开始执行新闻爬取任务")
            
            db = get_mongo_db()
            
            # 🔥 爬取前先清理24小时前的新闻数据
            cutoff_date = datetime.now() - timedelta(hours=24)
            result = await db.news_items.delete_many({
                "fetch_time": {"$lt": cutoff_date}
            })
            if result.deleted_count > 0:
                logger.info(f"清理了 {result.deleted_count} 条24小时前的新闻数据")
            
            # 🔥 使用默认平台配置（不再读取用户配置）
            from app.constants.news_platforms import DEFAULT_ENABLED_PLATFORMS
            platforms = DEFAULT_ENABLED_PLATFORMS
            
            logger.info(f"爬取平台: {platforms}")
            
            # 🔥 爬取全量新闻，不做字符串过滤
            platform_news = await self.fetcher.fetch_all_platforms(
                platforms=platforms,
                limit=100,
                keywords=None  # 不传关键词，爬取全量新闻
            )
            
            # 合并所有平台的新闻
            all_news = []
            for platform, news_items in platform_news.items():
                all_news.extend(news_items)
            
            if not all_news:
                logger.warning("未获取到任何新闻")
                return
            
            # 应用去重逻辑
            deduplicated_news = deduplicate_news(all_news)
            logger.info(f"去重前: {len(all_news)} 条，去重后: {len(deduplicated_news)} 条")
            
            # 保存到数据库（使用 dedup_key 作为唯一标识）
            if deduplicated_news:
                saved_count = 0
                updated_count = 0
                
                for news_item in deduplicated_news:
                    # 使用 dedup_key 作为唯一标识
                    dedup_key = news_item.get("dedup_key")
                    
                    # 查找是否已存在
                    existing = await db.news_items.find_one({"dedup_key": dedup_key})
                    
                    if existing:
                        # 已存在，更新频率和时间
                        result = await db.news_items.update_one(
                            {"dedup_key": dedup_key},
                            {
                                "$set": {
                                    "frequency": news_item["frequency"],
                                    "fetch_time": news_item.get("fetch_time"),
                                    "last_seen": news_item["last_seen"],
                                    "platforms": news_item.get("platforms", existing.get("platforms", [])),
                                },
                                "$setOnInsert": {
                                    "first_seen": existing.get("first_seen", news_item["first_seen"])
                                }
                            },
                            upsert=True
                        )
                        if result.modified_count > 0:
                            updated_count += 1
                    else:
                        # 新增
                        result = await db.news_items.insert_one(news_item)
                        if result.inserted_id:
                            saved_count += 1
                
                logger.info(f"新增 {saved_count} 条新闻，更新 {updated_count} 条新闻")
            else:
                logger.warning("没有新闻需要保存")
            
        except Exception as e:
            logger.error(f"执行新闻爬取任务失败: {e}", exc_info=True)
    
    async def _cleanup_zombie_tasks(self):
        """
        清理僵尸分析任务
        
        删除所有 processing 状态的任务（这些任务可能因为异常退出而卡住）
        """
        try:
            logger.info("开始清理僵尸分析任务...")
            
            db = get_mongo_db()
            
            # 查找所有 processing 状态的任务
            cursor = db.hot_spot_sentiment.find({
                "status": "processing"
            })
            zombie_tasks = await cursor.to_list(length=None)
            
            if not zombie_tasks:
                logger.info("✅ 没有发现僵尸任务")
                return
            
            logger.warning(f"⚠️ 发现 {len(zombie_tasks)} 个僵尸任务:")
            for task in zombie_tasks:
                analyzed_at = task.get('analyzed_at')
                if analyzed_at:
                    # 计算任务运行时长
                    if isinstance(analyzed_at, str):
                        from dateutil import parser
                        analyzed_at = parser.parse(analyzed_at)
                    duration = datetime.now() - analyzed_at.replace(tzinfo=None)
                    logger.warning(f"  - {task['analysis_id']} (开始时间: {analyzed_at}, 已运行: {duration})")
                else:
                    logger.warning(f"  - {task['analysis_id']} (开始时间: 未知)")
            
            # 删除所有 processing 状态的任务
            result = await db.hot_spot_sentiment.delete_many({
                "status": "processing"
            })
            
            logger.info(f"✅ 已删除 {result.deleted_count} 个僵尸任务")
            
        except Exception as e:
            logger.error(f"清理僵尸任务失败: {e}", exc_info=True)
    
    async def _cleanup_old_data_task(self):
        """清理24小时前的数据任务"""
        try:
            logger.info("开始执行数据清理任务")
            
            db = get_mongo_db()
            
            # 计算24小时前的时间
            cutoff_date = datetime.now() - timedelta(hours=24)
            
            # 删除24小时前的新闻（使用 fetch_time）
            result = await db.news_items.delete_many({
                "fetch_time": {"$lt": cutoff_date}
            })
            
            deleted_news = result.deleted_count
            logger.info(f"已删除 {deleted_news} 条24小时前的新闻数据")
            
            # 🔥 清理舆情分析报告：只保留最近7天的数据
            seven_days_ago = datetime.now() - timedelta(days=7)
            
            result = await db.hot_spot_sentiment.delete_many({
                "analyzed_at": {"$lt": seven_days_ago}
            })
            deleted_analysis = result.deleted_count
            if deleted_analysis > 0:
                logger.info(f"已删除 {deleted_analysis} 条7天前的舆情分析报告")
            
            # 删除僵尸任务（超过1小时仍在 processing 状态的）
            one_hour_ago = datetime.now() - timedelta(hours=1)
            result = await db.hot_spot_sentiment.delete_many({
                "status": "processing",
                "analyzed_at": {"$lt": one_hour_ago}
            })
            deleted_failed = result.deleted_count
            if deleted_failed > 0:
                logger.info(f"已删除 {deleted_failed} 条超时的分析任务")
            
            # 记录清理统计
            logger.info(f"数据清理完成 - 新闻: {deleted_news} 条, 分析结果: {deleted_analysis} 条, 超时任务: {deleted_failed} 条")
            
        except Exception as e:
            logger.error(f"执行数据清理任务失败: {e}", exc_info=True)
    
    async def _global_sentiment_analysis_task(self):
        """
        全局舆情分析任务（所有用户共享）
        
        每小时执行一次，分析最近24小时的新闻，生成关键事件和行业影响
        """
        try:
            logger.info("=" * 80)
            logger.info("开始执行全局舆情分析任务")
            logger.info("=" * 80)
            
            db = get_mongo_db()
            
            # 🔥 策略1: 任务开始前，先清理所有 processing 状态的任务（防止卡死）
            logger.info("🧹 清理上次可能卡住的任务...")
            cleanup_result = await db.hot_spot_sentiment.delete_many({
                "status": "processing"
            })
            if cleanup_result.deleted_count > 0:
                logger.warning(f"⚠️ 清理了 {cleanup_result.deleted_count} 个上次卡住的任务")
            else:
                logger.info("✅ 没有发现卡住的任务")
            
            # 🔥 策略2: 检查是否有正在进行的全局分析（双重保险）
            existing = await db.hot_spot_sentiment.find_one({
                "analysis_type": "global",
                "status": "processing"
            })
            
            if existing:
                logger.warning("⚠️ 仍有正在进行的全局分析（不应该出现），强制跳过")
                return
            
            # 获取最近24小时的新闻
            one_day_ago = datetime.now() - timedelta(hours=24)
            cursor = db.news_items.find({
                "fetch_time": {"$gte": one_day_ago}
            })
            news_items = await cursor.to_list(length=None)
            
            if not news_items:
                logger.info("最近24小时没有新闻数据，跳过分析")
                return
            
            logger.info(f"找到 {len(news_items)} 条最近24小时的新闻")
            
            # 🔥 每个平台只取前5条（爬虫已按热度排序）
            from collections import defaultdict
            platform_news = defaultdict(list)
            
            # 按平台分组
            for item in news_items:
                platform = item.get("platform_name", "未知平台")
                platform_news[platform].append(item)
            
            # 每个平台只取前5条
            filtered_news = []
            for platform, items in platform_news.items():
                top_items = items[:5]  # 只取前5条
                filtered_news.extend(top_items)
                logger.info(f"  平台 {platform}: {len(items)} 条 → 保留前 {len(top_items)} 条")
            
            logger.info(f"过滤后保留 {len(filtered_news)} 条新闻（每平台最多5条）")
            
            # 🔥 只保留标题字段，减少token消耗
            news_titles_only = []
            for item in filtered_news:
                news_titles_only.append({
                    "title": item.get("title", ""),
                    "platform_name": item.get("platform_name", ""),
                    "url": item.get("url", ""),
                    "fetch_time": item.get("fetch_time"),
                    "dedup_key": item.get("dedup_key", ""),
                    "frequency": item.get("frequency", 1)
                })
            
            logger.info(f"已提取 {len(news_titles_only)} 条新闻标题（不包含正文内容）")
            
            # 生成分析 ID
            analysis_id = f"global_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            # 🔥 创建分析记录（状态：processing）
            await db.hot_spot_sentiment.insert_one({
                "analysis_id": analysis_id,
                "analysis_type": "global",  # 标记为全局分析
                "status": "processing",
                "analyzed_at": datetime.now(),
                "report": {}
            })
            
            try:
                # 🔥 使用系统默认模型（MiniMax-M2.7）
                from app.services.core.config.llm_compat import get_provider_and_url_by_model_sync
                from tradingagents.graph.trading_graph import create_llm_by_provider
                
                # 🆕 使用系统配置的默认定时任务模型
                from app.services.core.config import config_service
                model_name = await config_service.system.get_default_scheduled_task_model()
                logger.info(f"🤖 使用默认定时任务模型: {model_name}")

                # 🔥 从配置读取舆情分析参数
                from app.services.analysis.analysis_service import _load_analysis_params_sync
                sentiment_params = _load_analysis_params_sync('sentiment_analysis')
                temperature = sentiment_params['temperature']
                max_tokens = sentiment_params['max_tokens']
                timeout = sentiment_params['timeout']
                
                logger.info(f"📊 舆情分析参数: temperature={temperature}, max_tokens={max_tokens}, timeout={timeout}")
                
                # 🆕 使用兼容层获取配置（包含 interface_type）
                provider_info = get_provider_and_url_by_model_sync(model_name)
                
                # 🔍 详细日志：检查配置
                logger.info(f"🔍 模型配置详情:")
                logger.info(f"   - provider: {provider_info.get('provider')}")
                logger.info(f"   - backend_url: {provider_info.get('backend_url')}")
                logger.info(f"   - api_key: {'已配置' if provider_info.get('api_key') else '未配置'}")
                logger.info(f"   - interface_type: {provider_info.get('interface_type', '未配置')}")
                
                # 验证配置完整性
                if not provider_info.get('provider'):
                    raise ValueError(f"模型 {model_name} 的 provider 配置为空")
                if not provider_info.get('backend_url'):
                    raise ValueError(f"模型 {model_name} 的 backend_url 配置为空")
                if not provider_info.get('api_key'):
                    raise ValueError(f"模型 {model_name} 的 api_key 未配置")
                
                # 创建 LLM 实例
                llm = create_llm_by_provider(
                    provider=provider_info['provider'],
                    model=model_name,
                    backend_url=provider_info.get('backend_url', ''),
                    temperature=temperature,
                    max_tokens=max_tokens,
                    timeout=timeout,
                    api_key=provider_info.get('api_key'),
                    interface_type=provider_info.get('interface_type'),
                    disable_thinking=True,
                )
                
                logger.info(f"✅ LLM 实例创建成功，使用模型: {model_name}")
                
                # 🔥 执行多智能体分析（不需要关键词）
                import asyncio
                try:
                    # 🔥 添加超时保护：10分钟超时
                    result = await asyncio.wait_for(
                        self.multi_agent_analyzer.analyze(
                            news_data=news_titles_only,
                            llm=llm,
                            keywords=None  # 全局分析不需要关键词
                        ),
                        timeout=600  # 10分钟超时
                    )
                except asyncio.TimeoutError:
                    logger.error("❌ 全局舆情分析超时（10分钟）")
                    raise RuntimeError("全局舆情分析超时")
                except Exception as e:
                    logger.error(f"❌ 全局舆情分析执行失败: {e}", exc_info=True)
                    raise
                
                # 🔥 验证分析结果
                if result is None:
                    logger.error("❌ 分析结果为 None")
                    raise RuntimeError("分析结果为空")
                
                # 提取报告
                report = result.get('report', {})
                
                if not self._is_report_usable(report):
                    logger.error("❌ 分析报告无有效内容，保留上一份可用报告")
                    raise RuntimeError("分析报告无有效内容")
                
                # 🔥 更新分析记录（状态：completed）
                await db.hot_spot_sentiment.update_one(
                    {"analysis_id": analysis_id},
                    {
                        "$set": {
                            "status": "completed",
                            "report": report,
                            "is_valid_report": True,
                            "completed_at": datetime.now()
                        }
                    }
                )
                
                # 统计信息
                key_events_count = len(report.get('key_events', []))
                industry_impact_count = len(report.get('industry_impact', []))
                
                logger.info("=" * 80)
                logger.info(f"全局舆情分析完成: {analysis_id}")
                logger.info(f"  关键事件: {key_events_count} 个")
                logger.info(f"  行业影响: {industry_impact_count} 个")
                logger.info("=" * 80)
                
                # 🔥 舆情分析完成后，触发技术分析
                logger.info("开始触发热点股票技术分析...")
                await self._trigger_technical_analysis()
                logger.info("热点股票技术分析触发完成")
                
            except Exception as e:
                logger.error(f"❌ 全局舆情分析失败: {e}", exc_info=True)
                
                # 🔥 更新分析记录（状态：failed）
                # 使用 try-except 确保即使更新失败也不会抛出异常
                try:
                    await db.hot_spot_sentiment.update_one(
                        {"analysis_id": analysis_id},
                        {
                            "$set": {
                                "status": "failed",
                                "error": str(e),
                                "completed_at": datetime.now()
                            }
                        }
                    )
                    logger.info(f"📝 已更新分析记录状态为 failed: {analysis_id}")
                except Exception as update_error:
                    logger.error(f"❌ 更新分析记录状态失败: {update_error}")
                    # 🔥 如果更新失败，直接删除记录（避免卡住）
                    try:
                        await db.hot_spot_sentiment.delete_one({"analysis_id": analysis_id})
                        logger.warning(f"⚠️ 已删除无法更新的分析记录: {analysis_id}")
                    except Exception as delete_error:
                        logger.error(f"❌ 删除分析记录失败: {delete_error}")
            
        except Exception as e:
            logger.error(f"执行全局舆情分析任务失败: {e}", exc_info=True)
    
    async def _trigger_technical_analysis(self):
        """
        触发热点股票技术分析
        
        舆情分析完成后调用，对热点行业的股票执行技术分析
        """
        try:
            from app.services.hot_spot.technical_analysis_service import HotSpotTechnicalAnalysisService
            
            db = get_mongo_db()
            tech_service = HotSpotTechnicalAnalysisService(db)
            
            # 批量分析热点股票（所有股票）
            result = await tech_service.analyze_hot_spot_stocks(
                industry=None,  # 分析所有热点行业
                limit=None  # 分析所有股票，不限制数量
            )
            
            if result.get('success'):
                logger.info(f"✅ 技术分析完成: 分析 {result['analyzed']} 只，跳过 {result['skipped']} 只，失败 {result['failed']} 只")
            else:
                logger.error(f"❌ 技术分析失败: {result.get('error')}")
                
        except Exception as e:
            logger.error(f"触发技术分析失败: {e}", exc_info=True)


# 全局调度器实例
_scheduler_instance: Optional[SentimentScheduler] = None


def get_sentiment_scheduler() -> SentimentScheduler:
    """获取舆情调度器实例（单例）"""
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = SentimentScheduler()
    return _scheduler_instance


def start_sentiment_scheduler():
    """启动舆情调度器"""
    scheduler = get_sentiment_scheduler()
    scheduler.start()
    
    # 启动时立即执行一次新闻爬取任务（后台异步执行）
    import asyncio
    logger.info("🚀 启动时立即执行一次新闻爬取任务...")
    asyncio.create_task(scheduler._crawl_news_task())
    
    # 启动时立即执行一次全局舆情分析任务（后台异步执行）
    logger.info("🚀 启动时立即执行一次全局舆情分析任务...")
    asyncio.create_task(scheduler._global_sentiment_analysis_task())


def stop_sentiment_scheduler():
    """停止舆情调度器"""
    scheduler = get_sentiment_scheduler()
    scheduler.stop()
