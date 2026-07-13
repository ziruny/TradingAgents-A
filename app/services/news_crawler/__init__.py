"""
新闻爬取模块

提供新闻数据获取和处理功能
"""

from typing import List, Dict
from datetime import datetime

from .fetcher import NewsFetcher
from .processor import NewsProcessor
from .scheduler import NewsCrawlerScheduler
from .trendradar_fetcher import TrendRadarFetcher


def deduplicate_news(news_items: List[Dict]) -> List[Dict]:
    """
    新闻去重处理
    
    按标题生成去重键（不包含平台），记录新闻的出现频次、首次和最后抓取时间。
    这样可以统计同一条新闻在不同平台的报道次数（高频新闻）。
    
    Args:
        news_items: 原始新闻列表
        
    Returns:
        去重后的新闻列表，按频次降序排序
    """
    unique_news = {}
    
    for item in news_items:
        # 🔥 生成去重键：只基于标题（不包含平台）
        # 这样不同平台报道同一条新闻时，frequency 会增加
        title = item.get("title", "")
        dedup_key = title  # 只用标题作为去重键
        
        if dedup_key not in unique_news:
            # 首次出现，初始化字段
            fetch_time = item.get("fetch_time", datetime.now())
            unique_news[dedup_key] = {
                **item,
                "dedup_key": dedup_key,
                "first_seen": fetch_time.isoformat() if isinstance(fetch_time, datetime) else fetch_time,
                "last_seen": fetch_time.isoformat() if isinstance(fetch_time, datetime) else fetch_time,
                "frequency": 1,
                "platforms": [item.get("platform", "unknown")]  # 🔥 记录所有报道平台
            }
        else:
            # 重复出现（不同平台报道同一条新闻），更新频率和时间
            existing = unique_news[dedup_key]
            existing["frequency"] += 1
            
            # 🔥 添加新的报道平台
            platform = item.get("platform", "unknown")
            if platform not in existing["platforms"]:
                existing["platforms"].append(platform)
            
            # 更新最后抓取时间
            current_fetch = item.get("fetch_time", datetime.now())
            existing["last_seen"] = current_fetch.isoformat() if isinstance(current_fetch, datetime) else current_fetch
            
            # 保留最早的 published_at
            if "published_at" in item and "published_at" in existing:
                if item["published_at"] < existing["published_at"]:
                    existing["published_at"] = item["published_at"]
    
    # 转换为列表并按频次降序排序
    deduplicated = sorted(
        unique_news.values(),
        key=lambda x: (x["frequency"], x["last_seen"]),
        reverse=True
    )
    
    return deduplicated


__all__ = [
    'NewsFetcher',
    'NewsProcessor',
    'NewsCrawlerScheduler',
    'TrendRadarFetcher',
    'deduplicate_news',
]
