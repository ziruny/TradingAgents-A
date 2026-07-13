"""
新闻数据处理器

处理新闻数据，包括去重、标记新增等
"""

import logging
from typing import List, Dict, Set
from datetime import datetime

logger = logging.getLogger(__name__)


class NewsProcessor:
    """新闻数据处理器"""
    
    def __init__(self):
        """初始化新闻处理器"""
        self.seen_news_ids: Set[str] = set()
    
    def deduplicate(self, news_items: List[Dict]) -> List[Dict]:
        """
        新闻去重
        
        Args:
            news_items: 新闻数据列表
            
        Returns:
            list: 去重后的新闻列表
        """
        unique_items = []
        seen_ids = set()
        
        for item in news_items:
            news_id = item.get("news_id", "")
            
            if news_id and news_id not in seen_ids:
                seen_ids.add(news_id)
                unique_items.append(item)
        
        removed_count = len(news_items) - len(unique_items)
        if removed_count > 0:
            logger.info(f"去重：移除 {removed_count} 条重复新闻")
        
        return unique_items
    
    def mark_new_items(self, news_items: List[Dict]) -> List[Dict]:
        """
        标记新增新闻
        
        Args:
            news_items: 新闻数据列表
            
        Returns:
            list: 标记后的新闻列表
        """
        marked_items = []
        new_count = 0
        
        for item in news_items:
            news_id = item.get("news_id", "")
            
            if news_id not in self.seen_news_ids:
                item["is_new"] = True
                self.seen_news_ids.add(news_id)
                new_count += 1
            else:
                item["is_new"] = False
            
            marked_items.append(item)
        
        if new_count > 0:
            logger.info(f"标记：发现 {new_count} 条新增新闻")
        
        return marked_items
    
    def filter_by_keywords(
        self, 
        news_items: List[Dict], 
        keywords: List[str],
        match_any: bool = True
    ) -> List[Dict]:
        """
        根据关键词过滤新闻
        
        Args:
            news_items: 新闻数据列表
            keywords: 关键词列表
            match_any: True=匹配任意关键词，False=匹配所有关键词
            
        Returns:
            list: 过滤后的新闻列表
        """
        if not keywords:
            return news_items
        
        filtered_items = []
        
        for item in news_items:
            title = item.get("title", "")
            content = item.get("content", "")
            text = f"{title} {content}"
            
            if match_any:
                # 匹配任意关键词
                if any(keyword in text for keyword in keywords):
                    filtered_items.append(item)
            else:
                # 匹配所有关键词
                if all(keyword in text for keyword in keywords):
                    filtered_items.append(item)
        
        removed_count = len(news_items) - len(filtered_items)
        if removed_count > 0:
            logger.info(f"过滤：移除 {removed_count} 条不匹配的新闻")
        
        return filtered_items
    
    def process(
        self, 
        news_items: List[Dict],
        keywords: List[str] = None,
        deduplicate: bool = True,
        mark_new: bool = True
    ) -> List[Dict]:
        """
        处理新闻数据
        
        Args:
            news_items: 新闻数据列表
            keywords: 关键词过滤列表
            deduplicate: 是否去重
            mark_new: 是否标记新增
            
        Returns:
            list: 处理后的新闻列表
        """
        processed_items = news_items
        
        # 去重
        if deduplicate:
            processed_items = self.deduplicate(processed_items)
        
        # 关键词过滤
        if keywords:
            processed_items = self.filter_by_keywords(processed_items, keywords)
        
        # 标记新增
        if mark_new:
            processed_items = self.mark_new_items(processed_items)
        
        logger.info(f"处理完成：共 {len(processed_items)} 条新闻")
        
        return processed_items
