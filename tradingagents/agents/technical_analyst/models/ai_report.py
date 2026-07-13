"""
AI 报告数据模型

定义 AI 智能体生成的各种报告的数据结构。
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict
from datetime import datetime


class AISignalExplanation(BaseModel):
    """AI 信号解释"""
    signal_type: str = Field(..., description="信号类型（bullish/bearish/neutral）")
    strength: float = Field(..., ge=0, le=100, description="信号强度（0-100）")
    explanation: str = Field(..., description="通俗解释")
    importance: str = Field(..., description="重要性（high/medium/low）")


class AIReport(BaseModel):
    """AI 分析报告（Stage 1: 解读器）"""
    summary: str = Field(..., description="分析摘要")
    signals: List[AISignalExplanation] = Field(default_factory=list, description="信号解释列表")
    trend: str = Field(..., description="趋势判断（上涨/下跌/震荡）")
    key_levels: Dict[str, List[float]] = Field(default_factory=dict, description="关键位置")
    beginner_advice: str = Field(..., description="给新手的建议")
    generated_at: datetime = Field(default_factory=datetime.utcnow, description="生成时间")
    model_used: str = Field(..., description="使用的模型")


class ComprehensiveAIReport(BaseModel):
    """AI 综合分析报告（Stage 2: 综合分析师）"""
    score: float = Field(..., ge=0, le=100, description="综合评分")
    recommendation: str = Field(..., description="投资建议（买入/持有/卖出）")
    confidence: str = Field(..., description="置信度（高/中/低）")
    reasons: List[str] = Field(..., description="理由列表")
    entry_point: str = Field(..., description="入场点")
    target_price: str = Field(..., description="目标价")
    stop_loss: str = Field(..., description="止损位")
    risk_warnings: List[str] = Field(default_factory=list, description="风险提示")
    holding_period: str = Field(..., description="持有周期")
    
    # 多维度分析
    technical_score: float = Field(..., description="技术面评分")
    fundamental_score: Optional[float] = Field(None, description="基本面评分")
    sentiment_score: Optional[float] = Field(None, description="情绪面评分")
    
    # 冲突处理
    conflicts: List[str] = Field(default_factory=list, description="指标冲突说明")
    conflict_resolution: Optional[str] = Field(None, description="冲突解决方案")
    
    generated_at: datetime = Field(default_factory=datetime.utcnow, description="生成时间")
    model_used: str = Field(..., description="使用的模型")


class AdaptiveStrategy(BaseModel):
    """AI 自适应策略（Stage 3: 策略生成器）"""
    market_environment: str = Field(..., description="市场环境判断")
    selected_theories: List[str] = Field(..., description="选择的理论")
    selection_reason: str = Field(..., description="选择理由")
    strategy: str = Field(..., description="策略描述")
    execution_plan: List[str] = Field(..., description="执行计划")
    generated_at: datetime = Field(default_factory=datetime.utcnow, description="生成时间")
    model_used: str = Field(..., description="使用的模型")
