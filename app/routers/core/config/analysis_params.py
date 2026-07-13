#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
分析参数配置路由
"""

import logging
from fastapi import APIRouter, Depends, HTTPException
from typing import Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime

from app.core.database import get_mongo_db
from app.core.response import ok, fail
from app.services.analysis.analysis_runtime_config import (
    DEFAULT_ANALYSIS_PARAMS,
    normalize_analysis_params,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analysis-params", tags=["分析参数配置"])


class AnalysisParamsUpdate(BaseModel):
    """分析参数更新模型"""
    temperature: float = Field(..., ge=0, le=2, description="温度参数")
    max_tokens: int = Field(..., gt=0, description="最大 token 数")
    timeout: int = Field(..., gt=0, description="超时时间（秒）")
    default_model_id: str = Field(None, description="默认模型 ID")
    memory_enabled: bool | None = Field(None, description="是否启用记忆")
    max_debate_rounds: int | None = Field(None, gt=0, description="投资辩论轮次")
    max_risk_discuss_rounds: int | None = Field(None, gt=0, description="风险讨论轮次")
    online_tools: bool | None = Field(None, description="是否启用在线工具")


@router.get("")
async def get_all_analysis_params(db=Depends(get_mongo_db)):
    """
    获取所有分析参数配置
    
    Returns:
        {
            "analysis": {...},
            "sentiment_analysis": {...},
            "technical_analysis": {...}
        }
    """
    try:
        # 直接从 system_configs 集合读取
        config_doc = await db.system_configs.find_one(
            {"is_active": True},
            sort=[("version", -1)]
        )
        
        if not config_doc or "analysis_params" not in config_doc:
            return ok(
                data=DEFAULT_ANALYSIS_PARAMS,
                message="使用默认配置"
            )
        
        return ok(
            data=normalize_analysis_params(config_doc["analysis_params"]),
            message="获取分析参数成功"
        )
        
    except Exception as e:
        logger.error(f"获取分析参数失败: {e}")
        return fail(message=f"获取分析参数失败: {str(e)}")


@router.post("")
async def save_all_analysis_params(
    params: Dict[str, Any],
    db=Depends(get_mongo_db)
):
    """
    保存所有分析参数配置
    
    Args:
        params: 参数配置字典
    """
    try:
        normalized_params = normalize_analysis_params(params)

        # 更新到 system_configs 集合
        result = await db.system_configs.update_one(
            {"is_active": True},
            {
                "$set": {
                    "analysis_params": normalized_params,
                    "updated_at": datetime.utcnow()
                }
            }
        )
        
        if result.modified_count > 0:
            return ok(message="保存分析参数成功")
        else:
            return fail(message="未找到活跃配置或无需更新")
        
    except Exception as e:
        logger.error(f"保存分析参数失败: {e}")
        return fail(message=f"保存分析参数失败: {str(e)}")


