"""
统一分析引擎数据模型

融合舆情（行业级）、基本面（个股级）、技术面（个股级）三个维度，
为三个前端入口（统一分析面板、热点决策流、智能投研助手）提供统一的数据结构。
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from enum import Enum

from app.utils.timezone import now_utc_naive


class AnalysisSource(str, Enum):
    """分析数据来源标记"""
    CACHE = "cache"           # 来自缓存/预计算
    REALTIME = "realtime"     # 实时计算
    AI_POWERED = "ai_powered" # AI多智能体分析


class SentimentDimension(BaseModel):
    """
    舆情维度 - 行业级数据

    数据来源：hot_spot_sentiment.report.industry_impact
    通过 stock_basic_info.industry 匹配 related_standard_industries 关联到股票

    注意：这是行业级舆情，不是个股级。
    news_items 没有 stock_code 字段，无法直接关联到具体股票。
    """
    score: float = Field(0.0, ge=0, le=100, description="行业影响得分 0-100（来自 impact_score）")
    sentiment: str = Field("neutral", description="情绪倾向 positive/negative/neutral")
    event_count: int = Field(0, ge=0, description="相关事件数量")
    keywords: List[str] = Field(default_factory=list, description="关键驱动因素（来自 key_drivers）")
    summary: str = Field("", description="关联原因（来自 related_standard_industries.reasoning）")
    ai_industry: str = Field("", description="AI识别的概念性行业名（如'人工智能'）")
    matched_industry: str = Field("", description="匹配到的标准行业名（如'软件服务'）")
    confidence: float = Field(0.0, ge=0, le=1, description="行业映射置信度")
    source: AnalysisSource = Field(AnalysisSource.CACHE, description="数据来源")
    data_date: Optional[str] = Field(None, description="报告分析时间")


class FScoreCriterion(BaseModel):
    """F-Score 单项评分"""
    name: str = Field("", description="指标名称")
    passed: bool = Field(False, description="是否达标")
    computable: bool = Field(True, description="是否可计算")
    value: Optional[float] = Field(None, description="当前值")
    prior_value: Optional[float] = Field(None, description="上期值")


class FundamentalDimension(BaseModel):
    """
    基本面维度 - 个股级数据

    数据来源：stock_basic_info + stock_daily_quotes + stock_financial_data

    评分方法：
    - piotroski: Piotroski F-Score (8项版，最少4项可计算时使用)
    - valuation_percentile: PE/PB行业分位法 (F-Score不可用时的降级方案)
    - heuristic: 简单启发式 (最终兜底)
    """
    stock_name: str = Field("", description="股票名称")
    industry: str = Field("", description="所属标准行业")
    market: str = Field("", description="交易所")

    # 市值
    total_mv: Optional[float] = Field(None, ge=0, description="总市值(万元)")
    circ_mv: Optional[float] = Field(None, ge=0, description="流通市值(万元)")

    # 估值
    pe: Optional[float] = Field(None, description="市盈率")
    pe_ttm: Optional[float] = Field(None, description="滚动市盈率")
    pb: Optional[float] = Field(None, description="市净率")

    # 交易
    current_price: Optional[float] = Field(None, description="最新价格")
    change_percent: Optional[float] = Field(None, description="涨跌幅%")
    turnover_rate: Optional[float] = Field(None, description="换手率%")

    # 基本面评分方法
    scoring_method: str = Field("heuristic", description="评分方法: piotroski / valuation_percentile / heuristic")
    fscore_total: Optional[float] = Field(None, description="F-Score 总分 0-8")
    fscore_computable: Optional[int] = Field(None, description="F-Score 可计算项数")
    fscore_criteria: List[FScoreCriterion] = Field(default_factory=list, description="F-Score 各项明细")
    fscore_report_period: Optional[str] = Field(None, description="F-Score 使用的报告期")

    source: AnalysisSource = Field(AnalysisSource.CACHE, description="数据来源")
    data_date: Optional[str] = Field(None, description="数据日期（trade_date）")


class TechnicalDimension(BaseModel):
    """
    技术面维度 - 个股级数据

    数据来源：hot_spot_technical（缓存）或 TechnicalAnalysisService（实时）
    theory_scores 结构：{"candlestick": 80.0, "volume_price": 75.0, ...}
    只包含识别到形态的理论，值为 0-100 的信号强度。
    """
    composite_score: float = Field(0.0, ge=0, le=100, description="技术综合得分（加权平均）")
    theory_scores: Dict[str, float] = Field(default_factory=dict, description="各理论得分")
    theory_weights: Dict[str, float] = Field(default_factory=dict, description="各理论二级权重")
    summary: str = Field("", description="技术分析摘要")
    top_signals: List[Dict[str, Any]] = Field(default_factory=list, description="排名靠前的信号")
    key_levels: Dict[str, List[float]] = Field(default_factory=dict, description="关键价位（支撑/阻力）")
    source: AnalysisSource = Field(AnalysisSource.CACHE, description="数据来源")
    data_date: Optional[str] = Field(None, description="数据日期")


class CompositeScore(BaseModel):
    """综合评分 - 三维加权"""
    overall: float = Field(0.0, ge=0, le=100, description="综合评分 0-100")
    sentiment_score: float = Field(0.0, description="舆情维度得分")
    fundamental_score: float = Field(0.0, description="基本面维度得分")
    technical_score: float = Field(0.0, description="技术面维度得分")
    recommendation: str = Field("观望", description="综合推荐等级")
    weights: Dict[str, float] = Field(
        default_factory=lambda: {"fundamental": 0.5, "technical": 0.5},
        description="各维度权重（舆情仅展示，不参与加权）"
    )


class UnifiedStockProfile(BaseModel):
    """
    统一股票画像 - 核心数据结构

    融合舆情、基本面、技术面三个维度，
    为三个前端入口提供统一的数据视图。
    """
    stock_code: str = Field(..., description="股票代码（6位）")
    stock_name: str = Field("", description="股票名称")
    industry: str = Field("", description="所属标准行业")

    # 三个维度（各维度独立容错，缺失时为 None）
    sentiment: Optional[SentimentDimension] = Field(None, description="舆情维度（行业级）")
    fundamental: Optional[FundamentalDimension] = Field(None, description="基本面维度（个股级）")
    technical: Optional[TechnicalDimension] = Field(None, description="技术面维度（个股级）")

    # 综合评分
    composite: CompositeScore = Field(default_factory=CompositeScore, description="综合评分")

    # 元数据
    scan_time: datetime = Field(default_factory=now_utc_naive, description="扫描时间")
    data_freshness: str = Field("", description="数据新鲜度描述")

    class Config:
        json_encoders = {datetime: lambda v: v.isoformat()}


class DeepAnalysisResult(BaseModel):
    """
    深度分析结果（异步任务包装）

    深度分析通过现有 AnalysisService 提交，返回 task_id 供前端轮询。
    """
    task_id: str = Field(..., description="任务ID")
    stock_code: str = Field(..., description="股票代码")
    stock_name: str = Field("", description="股票名称")
    status: str = Field("pending", description="任务状态 pending/running/completed/failed")
    analysis_mode: str = Field("comprehensive", description="分析模式 comprehensive/technical_only/sentiment_only")

    # 热点上下文（从热点推送桥接时注入）
    hotspot_context: Optional[Dict[str, Any]] = Field(None, description="热点上下文")

    # 快速画像（立即返回，深度分析完成后可更新）
    quick_profile: Optional[UnifiedStockProfile] = Field(None, description="快速画像")

    created_at: datetime = Field(default_factory=now_utc_naive)


# ========= API 请求/响应模型 =========

class BatchScanRequest(BaseModel):
    """批量快速扫描请求"""
    stock_codes: List[str] = Field(..., min_items=1, max_items=50, description="股票代码列表")
    dimensions: Dict[str, bool] = Field(
        default_factory=lambda: {"sentiment": True, "fundamental": True, "technical": True},
        description="各维度开关"
    )


class DeepAnalysisRequest(BaseModel):
    """深度分析请求"""
    stock_code: str = Field(..., description="股票代码")
    analysis_mode: str = Field("comprehensive", description="分析模式")
    parameters: Optional[Dict[str, Any]] = Field(None, description="分析参数（研究深度、模型选择等）")


class HotspotBridgeRequest(BaseModel):
    """热点→深度分析 桥接请求"""
    stock_code: str = Field(..., description="股票代码")
    industry_context: Optional[str] = Field(None, description="所属热点行业上下文")
    analysis_mode: str = Field("comprehensive", description="分析模式")


class ConceptSearchRequest(BaseModel):
    """概念→股票 搜索请求"""
    concept: str = Field(..., min_length=1, max_length=100, description="概念或关键词")
    max_results: int = Field(20, ge=1, le=50, description="最大返回数量")


class SmartSearchResolveRequest(BaseModel):
    """智能搜索解析请求"""
    query: str = Field(..., min_length=1, max_length=100, description="搜索词")
    max_candidates: int = Field(6, ge=1, le=10, description="最大候选行业数")


class WatchlistOverviewResponse(BaseModel):
    """自选股三维概览响应"""
    stocks: List[UnifiedStockProfile] = Field(default_factory=list, description="自选股画像列表")
    total: int = Field(0, description="总数")
