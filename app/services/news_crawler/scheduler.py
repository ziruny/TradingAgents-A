"""
新闻爬取定时任务

定时获取和处理新闻数据
"""

import logging
from typing import List, Optional
from datetime import datetime

from .fetcher import NewsFetcher
from .processor import NewsProcessor

logger = logging.getLogger(__name__)


class NewsCrawlerScheduler:
    """新闻爬取定时任务调度器"""
    
    def __init__(
        self,
        fetcher: NewsFetcher,
        processor: NewsProcessor,
        platforms: List[str],
        keywords: Optional[List[str]] = None
    ):
        """
        初始化调度器
        
        Args:
            fetcher: 新闻获取器
            processor: 新闻处理器
            platforms: 平台列表
            keywords: 关键词列表
        """
        self.fetcher = fetcher
        self.processor = processor
        self.platforms = platforms
        self.keywords = keywords or []
    
    async def execute(self) -> dict:
        """
        执行新闻爬取任务
        
        Returns:
            dict: 执行结果，包含处理后的新闻数据
        """
        start_time = datetime.now()
        
        try:
            logger.info(f"开始执行新闻爬取任务，平台: {', '.join(self.platforms)}")
            
            # 获取新闻数据
            platform_news = await self.fetcher.fetch_all_platforms(
                platforms=self.platforms,
                limit=100,
                keywords=self.keywords if self.keywords else None
            )
            
            # 合并所有平台的新闻
            all_news = []
            for platform, news_items in platform_news.items():
                all_news.extend(news_items)
            
            # 处理新闻数据
            processed_news = self.processor.process(
                news_items=all_news,
                keywords=self.keywords if self.keywords else None,
                deduplicate=True,
                mark_new=True
            )
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            result = {
                "status": "success",
                "total_fetched": len(all_news),
                "total_processed": len(processed_news),
                "new_count": sum(1 for item in processed_news if item.get("is_new", False)),
                "platforms": list(platform_news.keys()),
                "duration": duration,
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "processed_news": processed_news,  # 🔥 返回处理后的新闻数据
            }
            
            logger.info(
                f"新闻爬取任务完成：获取 {result['total_fetched']} 条，"
                f"处理 {result['total_processed']} 条，"
                f"新增 {result['new_count']} 条，"
                f"耗时 {duration:.2f} 秒"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"新闻爬取任务失败: {str(e)}", exc_info=True)
            
            end_time = datetime.now()
            duration = (end_time - start_time).total_seconds()
            
            return {
                "status": "failed",
                "error": str(e),
                "duration": duration,
                "start_time": start_time.isoformat(),
                "end_time": end_time.isoformat(),
                "processed_news": [],  # 🔥 失败时返回空列表
            }
