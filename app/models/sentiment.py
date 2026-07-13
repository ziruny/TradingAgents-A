"""
舆情分析数据模型

定义新闻、情感分析、股票提及等数据模型
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime


class NewsItem(BaseModel):
    """新闻数据模型"""
    
    news_id: str = Field(..., description="新闻ID")
    platform: str = Field(..., description="平台名称")
    title: str = Field(..., description="新闻标题")
    content: str = Field(default="", description="新闻内容")
    author: str = Field(default="", description="作者")
    publish_time: str = Field(..., description="发布时间")
    url: str = Field(default="", description="新闻链接")
    tags: List[str] = Field(default_factory=list, description="标签列表")
    read_count: int = Field(default=0, description="阅读数")
    comment_count: int = Field(default=0, description="评论数")
    like_count: int = Field(default=0, description="点赞数")
    fetch_time: datetime = Field(..., description="获取时间")
    is_new: bool = Field(default=False, description="是否为新增")
    
    # 新增去重相关字段
    dedup_key: Optional[str] = Field(default=None, description="去重键: platform::title")
    first_seen: Optional[str] = Field(default=None, description="首次抓取时间")
    last_seen: Optional[str] = Field(default=None, description="最后抓取时间")
    frequency: int = Field(default=1, description="出现频次")


class SentimentScore(BaseModel):
    """情感评分模型"""
    
    sentiment: str = Field(..., description="情感类型: positive/negative/neutral")
    score: float = Field(..., description="情感评分: -1.0 到 1.0")
    positive_count: int = Field(default=0, description="正面关键词数量")
    negative_count: int = Field(default=0, description="负面关键词数量")


class StockMention(BaseModel):
    """股票提及模型"""
    
    stock_code: str = Field(..., description="股票代码")
    stock_name: str = Field(default="", description="股票名称")
    news_id: str = Field(..., description="新闻ID")
    platform: str = Field(..., description="平台名称")
    title: str = Field(..., description="新闻标题")
    mentioned_at: str = Field(..., description="提及时间")


class SentimentAnalysisResult(BaseModel):
    """情感分析结果模型"""
    
    news_id: str = Field(..., description="新闻ID")
    platform: str = Field(..., description="平台名称")
    sentiment: str = Field(..., description="情感类型")
    score: float = Field(..., description="情感评分")
    positive_count: int = Field(default=0, description="正面关键词数量")
    negative_count: int = Field(default=0, description="负面关键词数量")
    analyzed_at: str = Field(..., description="分析时间")


class StockSentimentStats(BaseModel):
    """股票情感统计模型"""
    
    stock_code: str = Field(..., description="股票代码")
    stock_name: str = Field(default="", description="股票名称")
    sentiment: str = Field(..., description="整体情感")
    score: float = Field(..., description="平均情感评分")
    positive_count: int = Field(default=0, description="正面新闻数")
    negative_count: int = Field(default=0, description="负面新闻数")
    neutral_count: int = Field(default=0, description="中性新闻数")
    total_count: int = Field(default=0, description="总新闻数")


class SentimentReport(BaseModel):
    """舆情报告模型"""
    
    stock_code: str = Field(..., description="股票代码")
    stock_name: str = Field(..., description="股票名称")
    mention_count: int = Field(..., description="提及次数")
    heat_score: float = Field(..., description="热度评分")
    sentiment: str = Field(..., description="整体情感")
    sentiment_score: float = Field(..., description="情感评分")
    positive_count: int = Field(default=0, description="正面新闻数")
    negative_count: int = Field(default=0, description="负面新闻数")
    neutral_count: int = Field(default=0, description="中性新闻数")
    key_news: List[Dict] = Field(default_factory=list, description="关键新闻")
    generated_at: str = Field(..., description="生成时间")


class MarketSentimentReport(BaseModel):
    """市场舆情报告模型"""
    
    time_range: str = Field(..., description="时间范围")
    total_stocks: int = Field(..., description="股票总数")
    total_mentions: int = Field(..., description="提及总数")
    sentiment_distribution: Dict[str, int] = Field(..., description="情感分布")
    hot_stocks: List[SentimentReport] = Field(default_factory=list, description="热门股票")
    positive_stocks: List[SentimentReport] = Field(default_factory=list, description="正面股票")
    negative_stocks: List[SentimentReport] = Field(default_factory=list, description="负面股票")
    generated_at: str = Field(..., description="生成时间")


class FetchResult(BaseModel):
    """新闻获取结果模型"""
    
    status: str = Field(..., description="状态: success/failed")
    total_fetched: int = Field(default=0, description="获取总数")
    total_processed: int = Field(default=0, description="处理总数")
    new_count: int = Field(default=0, description="新增数量")
    platforms: List[str] = Field(default_factory=list, description="平台列表")
    duration: float = Field(..., description="耗时（秒）")
    start_time: str = Field(..., description="开始时间")
    end_time: str = Field(..., description="结束时间")
    error: Optional[str] = Field(default=None, description="错误信息")


class NewsFetchRequest(BaseModel):
    """新闻获取请求模型"""
    
    platforms: List[str] = Field(default=["weibo", "toutiao"], description="平台列表")
    limit: int = Field(default=100, ge=1, le=500, description="每个平台获取数量")
    keywords: Optional[List[str]] = Field(default=None, description="关键词列表")


class SentimentAnalysisRequest(BaseModel):
    """情感分析请求模型"""
    
    model_key: Optional[str] = Field(default=None, description="指定使用的模型（格式：provider::model_name）")
    force: bool = Field(default=False, description="是否强制重新分析")
    stock_code: Optional[str] = Field(default=None, description="股票代码（可选）")
    time_range: str = Field(default="today", description="时间范围")
    min_mentions: int = Field(default=1, ge=1, description="最小提及次数")
