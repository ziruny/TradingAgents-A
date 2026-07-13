#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
舆情监控配置模型（简化版）

只保留用户需要配置的内容：
- 监控关键词
- 监控平台
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class SentimentConfig(BaseModel):
    """舆情监控配置（简化版）"""
    
    # 配置ID
    config_id: str = Field(default="default", description="配置ID")
    
    # 用户ID（可选，用于用户级配置）
    user_id: Optional[str] = Field(default=None, description="用户ID")
    
    # 分析模型配置
    model_key: Optional[str] = Field(default=None, description="分析模型（格式：provider::model_name）")
    
    # 监控关键词配置
    hot_keywords: List[str] = Field(
        default_factory=lambda: [
            "股票", "A股", "上证", "深证", "创业板", "科创板",
            "涨停", "跌停", "牛市", "熊市", "行情", "大盘",
        ],
        description="监控关键词列表"
    )
    
    # 监控平台配置
    enabled_platforms: List[str] = Field(
        default_factory=lambda: ["weibo", "toutiao", "36kr"],
        description="启用的平台列表"
    )
    
    # 时间戳
    created_at: datetime = Field(default_factory=datetime.now, description="创建时间")
    updated_at: datetime = Field(default_factory=datetime.now, description="更新时间")
    
    class Config:
        json_schema_extra = {
            "example": {
                "config_id": "default",
                "model_key": "openai::gpt-4",
                "hot_keywords": ["股票", "A股", "涨停"],
                "enabled_platforms": ["weibo", "toutiao"],
            }
        }


class SentimentConfigUpdate(BaseModel):
    """舆情监控配置更新（简化版）"""
    
    model_key: Optional[str] = Field(default=None, description="分析模型（格式：provider::model_name）")
    hot_keywords: Optional[List[str]] = Field(default=None, description="监控关键词列表")
    enabled_platforms: Optional[List[str]] = Field(default=None, description="启用的平台列表")
