"""
热点推送数据模型

定义热点推送功能相关的 Pydantic 模型
"""

from pydantic import BaseModel, Field, validator
from typing import Dict, List, Optional
from datetime import datetime


class MarketCapFilter(BaseModel):
    """市值筛选配置"""
    min: int = Field(default=0, description="最小市值（元）", ge=0)
    max: int = Field(default=10**15, description="最大市值（元）")
    
    @validator('max')
    def validate_max_greater_than_min(cls, v, values):
        """验证最大市值大于最小市值"""
        if 'min' in values and v <= values['min']:
            raise ValueError("最大市值必须大于最小市值")
        return v


class HotSpotConfigBase(BaseModel):
    """热点推送配置基类（用于API请求/响应）"""
    
    # 技术分析理论权重（动态）
    theory_weights: Dict[str, int] = Field(
        default_factory=dict,
        description="技术分析理论权重（百分比）"
    )
    
    @validator('theory_weights')
    def validate_theory_weights(cls, v):
        """验证技术理论权重之和为100"""
        if v and len(v) > 0:  # 只有当有权重时才验证
            total = sum(v.values())
            if total != 100:
                raise ValueError(f"技术理论权重之和必须为100，当前为{total}")
        return v
    
    class Config:
        """Pydantic 配置"""
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class HotSpotConfig(HotSpotConfigBase):
    """热点推送配置（数据库模型，包含 user_id）"""
    user_id: str = Field(..., description="用户ID")
    config_type: str = Field(default="hot_spot", description="配置类型")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="更新时间")


class SentimentData(BaseModel):
    """舆情数据"""
    score: float = Field(..., ge=0, le=100, description="舆情热度分数")
    news_count: int = Field(..., ge=0, description="新闻数量")
    positive_ratio: float = Field(..., ge=0, le=1, description="正面新闻比例")
    keywords: List[str] = Field(default_factory=list, description="关键词列表")
    summary: str = Field(default="", description="舆情摘要")


class TechnicalData(BaseModel):
    """技术分析数据"""
    composite_score: float = Field(..., ge=0, le=100, description="技术综合得分")
    theory_scores: Dict[str, float] = Field(..., description="各理论得分")
    data_date: str = Field(..., description="数据截至日期（YYYY-MM-DD）")
    summary: str = Field(default="", description="技术分析摘要")


class MarketCapData(BaseModel):
    """市值数据"""
    total_mv: float = Field(..., ge=0, description="总市值（元）")
    circ_mv: float = Field(..., ge=0, description="流通市值（元）")
    pe: Optional[float] = Field(None, description="市盈率")
    pb: Optional[float] = Field(None, description="市净率")


class CompositeScore(BaseModel):
    """综合评分"""
    score: float = Field(..., ge=0, le=100, description="综合评分")
    recommendation_level: str = Field(..., description="推荐等级")
    sentiment_weight: float = Field(..., ge=0, le=1, description="舆情权重（小数）")
    technical_weight: float = Field(..., ge=0, le=1, description="技术权重（小数）")
    sentiment_contribution: float = Field(..., description="舆情贡献度")
    technical_contribution: float = Field(..., description="技术贡献度")


class HotSpotRecommendation(BaseModel):
    """热点推送推荐结果"""
    stock_code: str = Field(..., description="股票代码")
    stock_name: str = Field(..., description="股票名称")
    industry: str = Field(..., description="所属行业")
    market_type: str = Field(default="A股", description="市场类型")
    
    sentiment: SentimentData = Field(..., description="舆情数据")
    technical: TechnicalData = Field(..., description="技术分析数据")
    market_cap: MarketCapData = Field(..., description="市值数据")
    composite: CompositeScore = Field(..., description="综合评分")
    
    analysis_date: datetime = Field(..., description="分析时间")
    config_snapshot: Dict = Field(..., description="使用的配置快照")
    created_at: datetime = Field(default_factory=datetime.utcnow, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.utcnow, description="更新时间")
    
    class Config:
        """Pydantic 配置"""
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }
