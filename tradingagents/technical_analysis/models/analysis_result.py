"""
技术分析结果数据模型
"""

from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class AnalysisSignal(BaseModel):
    """分析信号数据模型"""
    
    type: str = Field(..., description="信号类型：buy/sell/neutral")
    strength: float = Field(..., ge=0, le=100, description="信号强度：0-100")
    description: str = Field(..., description="信号描述")
    position: Optional[float] = Field(None, description="信号位置（价格）")
    timestamp: Optional[str] = Field(None, description="信号时间")
    pattern_points: Optional[List[Dict[str, Any]]] = Field(
        None, 
        description="形态关键点（用于图表标注），格式：[{name: 'X', index: 0, price: 10.5}, ...]"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "type": "buy",
                "strength": 80,
                "description": "看涨吞没形态",
                "position": 10.5,
                "timestamp": "2026-02-20",
                "pattern_points": [
                    {"name": "X", "index": 0, "price": 10.0},
                    {"name": "A", "index": 10, "price": 12.0},
                    {"name": "B", "index": 20, "price": 11.0},
                    {"name": "C", "index": 30, "price": 11.5},
                    {"name": "D", "index": 40, "price": 10.5}
                ]
            }
        }


class AnalysisResult(BaseModel):
    """分析结果数据模型"""
    
    theory_type: str = Field(..., description="理论类型")
    signals: List[AnalysisSignal] = Field(default_factory=list, description="信号列表")
    summary: str = Field(..., description="分析摘要")
    key_levels: Dict[str, List[float]] = Field(
        default_factory=dict,
        description="关键位置（支撑位、阻力位等）"
    )
    metadata: Dict = Field(default_factory=dict, description="元数据")
    confidence: float = Field(..., ge=0, le=1, description="置信度：0-1")
    
    class Config:
        json_schema_extra = {
            "example": {
                "theory_type": "candlestick",
                "signals": [
                    {
                        "type": "buy",
                        "strength": 80,
                        "description": "看涨吞没形态",
                        "position": 10.5,
                        "timestamp": "2026-02-20"
                    }
                ],
                "summary": "检测到3个看涨形态，整体偏多",
                "key_levels": {
                    "support": [10.0, 9.8],
                    "resistance": [11.0, 11.5]
                },
                "metadata": {
                    "patterns_checked": 60,
                    "min_strength": 50
                },
                "confidence": 0.8
            }
        }
