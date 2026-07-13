"""
多智能体分析运行时配置辅助函数

第一阶段目标：
1. 将分析场景参数统一从 system_configs.analysis_params 读取
2. 将策略型默认值集中到一处维护
3. 避免在多个 service 中散落重复的 fallback 逻辑
"""

from __future__ import annotations

import logging
from copy import deepcopy
from typing import Any, Dict

from app.core.database import get_mongo_db, get_mongo_db_sync

logger = logging.getLogger(__name__)


DEFAULT_ANALYSIS_PARAMS: Dict[str, Dict[str, Any]] = {
    "analysis": {
        "temperature": 0.5,
        "max_tokens": 4000,
        "timeout": 60,
        "memory_enabled": True,
        "max_debate_rounds": 1,
        "max_risk_discuss_rounds": 1,
        "online_tools": True,
    },
    "sentiment_analysis": {
        "temperature": 0.5,
        "max_tokens": 4096,
        "timeout": 120,
    },
    "technical_analysis": {
        "temperature": 0.3,
        "max_tokens": 2000,
        "timeout": 60,
    },
}


def _normalized_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes", "on"}:
            return True
        if lowered in {"false", "0", "no", "off"}:
            return False
    return default


def _normalized_int(value: Any, default: int, minimum: int = 1) -> int:
    try:
        parsed = int(value)
        return parsed if parsed >= minimum else default
    except (TypeError, ValueError):
        return default


def normalize_analysis_params(raw_params: Dict[str, Any] | None) -> Dict[str, Dict[str, Any]]:
    """
    将数据库中的 analysis_params 规范化。

    - 对缺失字段补齐统一默认值
    - 保留现有已知字段
    - 兼容旧配置只包含 temperature/max_tokens/timeout 的情况
    """
    normalized = deepcopy(DEFAULT_ANALYSIS_PARAMS)
    raw_params = raw_params or {}

    for scenario, defaults in DEFAULT_ANALYSIS_PARAMS.items():
        incoming = raw_params.get(scenario) or {}
        merged = deepcopy(defaults)
        merged.update(incoming)

        merged["temperature"] = float(merged.get("temperature", defaults["temperature"]))
        merged["max_tokens"] = _normalized_int(merged.get("max_tokens"), defaults["max_tokens"], minimum=1)
        merged["timeout"] = _normalized_int(merged.get("timeout"), defaults["timeout"], minimum=1)

        if scenario == "analysis":
            merged["memory_enabled"] = _normalized_bool(
                merged.get("memory_enabled"),
                defaults["memory_enabled"],
            )
            merged["max_debate_rounds"] = _normalized_int(
                merged.get("max_debate_rounds"),
                defaults["max_debate_rounds"],
                minimum=1,
            )
            merged["max_risk_discuss_rounds"] = _normalized_int(
                merged.get("max_risk_discuss_rounds"),
                defaults["max_risk_discuss_rounds"],
                minimum=1,
            )
            merged["online_tools"] = _normalized_bool(
                merged.get("online_tools"),
                defaults["online_tools"],
            )

        normalized[scenario] = merged

    return normalized


def load_analysis_params_sync(scenario: str) -> Dict[str, Any]:
    defaults = deepcopy(DEFAULT_ANALYSIS_PARAMS.get(scenario, DEFAULT_ANALYSIS_PARAMS["analysis"]))
    try:
        db = get_mongo_db_sync()
        collection = db.system_configs
        doc = collection.find_one({"is_active": True}, sort=[("version", -1)])
        normalized = normalize_analysis_params((doc or {}).get("analysis_params"))
        result = normalized.get(scenario, defaults)
        logger.info(f"📊 加载 {scenario} 场景参数: {result}")
        return result
    except Exception as e:
        logger.error(f"❌ 加载 {scenario} 场景参数失败: {e}")
        return defaults


async def load_analysis_params_async(scenario: str) -> Dict[str, Any]:
    defaults = deepcopy(DEFAULT_ANALYSIS_PARAMS.get(scenario, DEFAULT_ANALYSIS_PARAMS["analysis"]))
    try:
        db = get_mongo_db()
        collection = db.system_configs
        doc = await collection.find_one({"is_active": True}, sort=[("version", -1)])
        normalized = normalize_analysis_params((doc or {}).get("analysis_params"))
        result = normalized.get(scenario, defaults)
        logger.info(f"📊 异步加载 {scenario} 场景参数: {result}")
        return result
    except Exception as e:
        logger.error(f"❌ 异步加载 {scenario} 场景参数失败: {e}")
        return defaults


def apply_analysis_params_to_model_config_sync(
    model_config: Dict[str, Any] | None,
    scenario: str,
) -> Dict[str, Any] | None:
    if not model_config:
        return model_config

    scenario_params = load_analysis_params_sync(scenario)
    model_config["temperature"] = scenario_params.get("temperature", model_config.get("temperature"))
    model_config["max_tokens"] = scenario_params.get("max_tokens", model_config.get("max_tokens"))
    model_config["timeout"] = scenario_params.get("timeout", model_config.get("timeout"))
    logger.info(
        f"📊 {scenario} 场景参数已应用: "
        f"temperature={model_config['temperature']}, "
        f"max_tokens={model_config['max_tokens']}, "
        f"timeout={model_config['timeout']}"
    )
    return model_config


async def apply_analysis_params_to_model_config_async(
    model_config: Dict[str, Any] | None,
    scenario: str,
) -> Dict[str, Any] | None:
    if not model_config:
        return model_config

    scenario_params = await load_analysis_params_async(scenario)
    model_config["temperature"] = scenario_params.get("temperature", model_config.get("temperature"))
    model_config["max_tokens"] = scenario_params.get("max_tokens", model_config.get("max_tokens"))
    model_config["timeout"] = scenario_params.get("timeout", model_config.get("timeout"))
    logger.info(
        f"📊 {scenario} 场景参数已应用: "
        f"temperature={model_config['temperature']}, "
        f"max_tokens={model_config['max_tokens']}, "
        f"timeout={model_config['timeout']}"
    )
    return model_config
