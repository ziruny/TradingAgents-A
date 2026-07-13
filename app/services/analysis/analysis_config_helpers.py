"""
多智能体分析配置辅助函数

职责：
1. 读取系统默认分析模型
2. 构建 TradingAgentsGraph 运行配置
"""

from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from tradingagents.default_config import DEFAULT_CONFIG

from app.services.analysis.analysis_runtime_config import load_analysis_params_sync

logger = logging.getLogger(__name__)


def get_system_models_sync() -> Dict[str, str]:
    """同步读取系统设置中的模型配置。"""
    try:
        from app.core.database import get_mongo_db_sync

        db = get_mongo_db_sync()
        collection = db.system_configs
        doc = collection.find_one({"is_active": True}, sort=[("version", -1)])
        system_settings = (doc or {}).get("system_settings") or {}
        quick_model = str(system_settings.get("default_scheduled_task_model") or "").strip()
        return {
            "default_scheduled_task_model": quick_model,
        }
    except Exception:
        return {
            "default_scheduled_task_model": "",
        }


def create_analysis_config(
    research_depth=None,  # 保留参数兼容旧调用方，不再使用
    selected_analysts: list = None,
    model: str = "",
    llm_provider: str = "",
    market_type: str = "a_shares",
    model_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """构建多智能体分析运行配置。"""
    config = DEFAULT_CONFIG.copy()
    config["llm_provider"] = llm_provider
    config["deep_think_llm"] = model
    config["quick_think_llm"] = model

    analysis_runtime = load_analysis_params_sync("analysis")
    config["max_debate_rounds"] = analysis_runtime.get("max_debate_rounds", DEFAULT_CONFIG.get("max_debate_rounds", 2))
    config["max_risk_discuss_rounds"] = analysis_runtime.get("max_risk_discuss_rounds", DEFAULT_CONFIG.get("max_risk_discuss_rounds", 2))
    config["memory_enabled"] = analysis_runtime.get("memory_enabled", True)
    config["online_tools"] = analysis_runtime.get("online_tools", True)
    logger.info(f"🔧 分析配置: {market_type}, 模型: {model}")

    from app.services.core.config.llm_resolver import resolve_llm_config, ConfigError

    try:
        resolved = resolve_llm_config(model)
        config["backend_url"] = resolved.api_base or ""
        config["quick_api_key"] = resolved.api_key
        config["deep_api_key"] = resolved.api_key
        config["quick_interface_type"] = resolved.interface_type
        config["deep_interface_type"] = resolved.interface_type
        logger.info(f"✅ 使用数据库配置: provider={resolved.provider}, api_base={resolved.api_base}")
        logger.info(f"🔑 API Key: {'已配置' if config['quick_api_key'] else '未配置（请检查数据库）'}")
    except ConfigError:
        logger.error(f"❌ 数据库中未找到模型 {model} 的配置，请在'配置管理-大模型厂家'中配置")
        config["backend_url"] = ""
        config["quick_api_key"] = None
        config["deep_api_key"] = None
        config["quick_interface_type"] = "openai"
        config["deep_interface_type"] = "openai"

    config["selected_analysts"] = selected_analysts
    config["debug"] = False
    config["research_depth"] = research_depth or "标准"

    if model_config:
        config["quick_model_config"] = model_config
        config["deep_model_config"] = model_config
        logger.info(
            f"🔧 [模型配置] max_tokens={model_config.get('max_tokens')}, "
            f"temperature={model_config.get('temperature')}, "
            f"timeout={model_config.get('timeout')}, "
            f"retry_times={model_config.get('retry_times')}"
        )

    logger.info("📋 ========== 创建分析配置完成 ==========")
    logger.info(f"   🔥 辩论轮次: {config['max_debate_rounds']}")
    logger.info(f"   ⚖️ 风险讨论轮次: {config['max_risk_discuss_rounds']}")
    logger.info(f"   💾 记忆功能: {config['memory_enabled']}")
    logger.info(f"   🌐 在线工具: {config['online_tools']}")
    logger.info(f"   🤖 LLM供应商: {llm_provider}")
    logger.info(f"   ⚡ 快速模型: {config['quick_think_llm']}")
    logger.info(f"   🧠 深度模型: {config['deep_think_llm']}")
    logger.info("📋 ========================================")

    return config
