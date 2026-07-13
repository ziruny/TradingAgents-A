#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLM 配置兼容层

职责：
1. 提供统一的 get_provider_and_url_by_model_sync() 函数
2. 委托给 llm_resolver.resolve_llm_config()（数据库唯一配置源）
3. 返回统一的配置格式（包含 interface_type）
"""

import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)


def get_provider_and_url_by_model_sync(model_name: str) -> Dict[str, Any]:
    """
    根据模型名称从数据库配置中查找对应的供应商和 API URL（同步版本）

    Args:
        model_name: 模型名称，如 'Qwen/Qwen3-8B' 等
                   支持两种格式：
                   - 简单格式：'Qwen/Qwen3-8B'
                   - 完整格式：'siliconflow::Qwen/Qwen3-8B'

    Returns:
        dict: {
            "provider": "siliconflow",
            "backend_url": "https://...",
            "api_key": "xxx",
            "interface_type": "openai"
        }

    Raises:
        ConfigError: 数据库中未找到模型配置
    """
    from .llm_resolver import resolve_llm_config, ConfigError

    try:
        resolved = resolve_llm_config(model_name)
        return {
            "provider": resolved.provider,
            "backend_url": resolved.api_base or "",
            "api_key": resolved.api_key,
            "interface_type": resolved.interface_type,
        }
    except ConfigError:
        logger.error(f"❌ [兼容层] 数据库中未找到模型 {model_name}，请在'配置管理-大模型厂家'中配置")
        return {
            "provider": "",
            "backend_url": "",
            "api_key": None,
            "interface_type": "openai",
        }
