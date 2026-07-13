"""
新闻数据获取器

从 NewsNow API 获取新闻数据，使用 TrendRadar 风格的爬虫实现
"""

import logging
from typing import List, Dict, Optional
from datetime import datetime

from app.services.news_crawler.trendradar_fetcher import TrendRadarFetcher

logger = logging.getLogger(__name__)


class NewsFetcher:
    """新闻数据获取器"""
    
    def __init__(self, api_base_url: str = "https://newsnow.busiyi.world/api/s"):
        """
        初始化新闻获取器
        
        Args:
            api_base_url: API 基础 URL
        """
        self.api_base_url = api_base_url
        self.timeout = 10
        
        # 初始化 TrendRadar 爬虫
        self.trendradar = TrendRadarFetcher(
            api_url=api_base_url,
            timeout=self.timeout
        )
    
    async def fetch_from_api(
        self, 
        platform: str, 
        limit: int = 100,
        keywords: Optional[List[str]] = None
    ) -> List[Dict]:
        """
        从 API 获取新闻数据
        
        Args:
            platform: 平台名称（如 "weibo", "toutiao"）
            limit: 获取数量限制
            keywords: 关键词过滤列表
            
        Returns:
            list: 新闻数据列表
        """
        try:
            # 使用 TrendRadar 爬虫获取数据
            data, _, _ = await self.trendradar.fetch_platform_data(platform)
            
            if not data:
                logger.warning(f"未能获取 {platform} 的数据")
                return []
            
            # 解析新闻列表
            news_items = self.trendradar._parse_news_items(
                data, 
                platform, 
                self.trendradar.SUPPORTED_PLATFORMS.get(platform, (platform, platform))[1]
            )
            
            # 应用数量限制
            if limit and len(news_items) > limit:
                news_items = news_items[:limit]
            
            # 应用关键词过滤
            if keywords:
                news_items = [
                    item for item in news_items
                    if any(keyword in item.get("title", "") for keyword in keywords)
                ]
            
            logger.info(f"成功获取 {platform} 新闻数据: {len(news_items)} 条")
            return news_items
            
        except Exception as e:
            logger.error(f"获取 {platform} 新闻失败: {str(e)}", exc_info=True)
            return []
    
    def parse_news_item(self, item: Dict, platform: str) -> Dict:
        """
        解析新闻数据项（保留兼容性）
        
        Args:
            item: 原始新闻数据
            platform: 平台名称
            
        Returns:
            dict: 解析后的新闻数据
        """
        return {
            "news_id": item.get("news_id", item.get("id", "")),
            "platform": platform,
            "platform_name": item.get("platform_name", platform),
            "title": item.get("title", ""),
            "content": item.get("content", item.get("title", "")),
            "author": item.get("author", ""),
            "publish_time": item.get("publish_time", datetime.now().isoformat()),
            "url": item.get("url", ""),
            "mobile_url": item.get("mobile_url", ""),
            "tags": item.get("tags", []),
            "rank": item.get("rank", 0),
            "read_count": item.get("read_count", 0),
            "comment_count": item.get("comment_count", 0),
            "like_count": item.get("like_count", 0),
            "is_new": item.get("is_new", True),
        }
    
    async def fetch_all_platforms(
        self, 
        platforms: List[str],
        limit: int = 100,
        keywords: Optional[List[str]] = None
    ) -> Dict[str, List[Dict]]:
        """
        获取所有平台的新闻数据
        
        Args:
            platforms: 平台列表
            limit: 每个平台的获取数量限制
            keywords: 关键词过滤列表
            
        Returns:
            dict: 平台名称到新闻列表的映射
        """
        try:
            # 使用 TrendRadar 爬虫批量获取
            results, failed = await self.trendradar.crawl_platforms(
                platforms=platforms,
                request_interval=100  # 100ms 请求间隔
            )
            
            # 应用数量限制和关键词过滤
            filtered_results = {}
            for platform, news_items in results.items():
                # 应用数量限制
                if limit and len(news_items) > limit:
                    news_items = news_items[:limit]
                
                # 应用关键词过滤
                if keywords:
                    news_items = [
                        item for item in news_items
                        if any(keyword in item.get("title", "") for keyword in keywords)
                    ]
                
                filtered_results[platform] = news_items
            
            total_count = sum(len(items) for items in filtered_results.values())
            logger.info(f"共获取 {total_count} 条新闻，来自 {len(platforms)} 个平台")
            
            if failed:
                logger.warning(f"以下平台获取失败: {failed}")
            
            return filtered_results
            
        except Exception as e:
            logger.error(f"批量获取新闻失败: {str(e)}", exc_info=True)
            return {}

