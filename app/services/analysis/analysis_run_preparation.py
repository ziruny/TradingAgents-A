"""
多智能体分析运行前准备

职责：
1. 整理模型与供应商信息
2. 统一市场归一化
3. 统一分析日期与数据日期范围
4. 输出主流程可直接消费的轻量结果
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Dict, List

from tradingagents.utils.dataflow_utils import get_trading_date_range

logger = logging.getLogger(__name__)

BASE_ANALYSTS = ["market", "fundamentals"]
EXTENDED_ANALYSTS = ["news", "social"]
LIGHT_RESEARCH_DEPTHS = {"快速", "基础", "标准"}
DEEP_RESEARCH_DEPTHS = {"深度", "全面"}


def normalize_selected_analysts(
    requested_analysts: List[str] | None,
    research_depth: str | None,
) -> List[str]:
    """根据研究深度规范化分析师列表。

    第一阶段策略：
    - 默认只保留 market + fundamentals
    - 快速/基础/标准：强制关闭 news/social
    - 深度/全面：在基础分析师之外，允许启用 news/social
    """
    normalized_depth = str(research_depth or "标准").strip() or "标准"
    requested = [str(item).strip() for item in (requested_analysts or []) if str(item).strip()]

    allowed_extended = normalized_depth in DEEP_RESEARCH_DEPTHS
    allowed = BASE_ANALYSTS + (EXTENDED_ANALYSTS if allowed_extended else [])

    if requested:
        selected = [analyst for analyst in allowed if analyst in requested]
    else:
        selected = allowed.copy() if allowed_extended else BASE_ANALYSTS.copy()

    # 无论前端传什么，基础链路始终至少包含 market + fundamentals。
    for analyst in BASE_ANALYSTS:
        if analyst not in selected:
            selected.append(analyst)

    ordered = [analyst for analyst in BASE_ANALYSTS + EXTENDED_ANALYSTS if analyst in selected]
    logger.info(
        f"🧭 [RunPreparation] 研究深度={normalized_depth}, "
        f"requested={requested or 'default'}, normalized_analysts={ordered}"
    )
    return ordered


@dataclass
class AnalysisRunPreparation:
    model_name: str
    provider: str
    provider_info: Dict[str, Any]
    market_type: str
    market_display_name: str
    analysis_date: str
    data_start_date: str
    data_end_date: str
    selected_analysts: List[str]
    research_depth: str
    config: Dict[str, Any]


def prepare_analysis_run_sync(
    request: Any,
    get_system_models_sync: Callable[[], Dict[str, str]],
    get_provider_and_url_by_model_sync: Callable[[str], Dict[str, Any]],
    validate_and_normalize_market_sync: Callable[[str, str], Dict[str, Any]],
    create_analysis_config: Callable[..., Dict[str, Any]],
) -> AnalysisRunPreparation:
    research_depth = request.parameters.research_depth if request.parameters else "标准"
    selected_analysts = normalize_selected_analysts(
        request.parameters.selected_analysts if request.parameters else None,
        research_depth,
    )

    if request.parameters and getattr(request.parameters, "model", None):
        model_name = request.parameters.model
        logger.info(f"📝 [RunPreparation] 用户指定模型: {model_name}")
    else:
        models = get_system_models_sync()
        model_name = (models.get("default_scheduled_task_model") or "").strip()
        if not model_name:
            raise ValueError("系统未配置默认模型，请管理员在【配置管理-大模型配置】中设置默认模型")
        logger.info(f"🛡️ [RunPreparation] 使用系统设置模型: {model_name}")

    provider_info = get_provider_and_url_by_model_sync(model_name)
    provider = provider_info["provider"]
    logger.info(f"🔍 [RunPreparation] 模型 {model_name} 对应供应商: {provider}")

    raw_market_type = request.parameters.market_type if request.parameters else "A股"
    resolved_market = validate_and_normalize_market_sync(raw_market_type, request.get_symbol())
    market_type = resolved_market.get("market_id") or raw_market_type
    market_display_name = resolved_market.get("market_display_name") or market_type
    logger.info(f"📊 [RunPreparation] 使用市场类型: {market_display_name} ({market_type})")

    config = create_analysis_config(
        research_depth=research_depth,
        selected_analysts=selected_analysts,
        model=model_name,
        llm_provider=provider,
        market_type=market_type,
    )
    config["quick_provider"] = provider
    config["deep_provider"] = provider
    config["quick_backend_url"] = provider_info["backend_url"]
    config["deep_backend_url"] = provider_info["backend_url"]
    config["backend_url"] = provider_info["backend_url"]
    config["quick_interface_type"] = provider_info.get("interface_type")
    config["deep_interface_type"] = provider_info.get("interface_type")

    if request.parameters and getattr(request.parameters, "analysis_date", None):
        if isinstance(request.parameters.analysis_date, datetime):
            analysis_date = request.parameters.analysis_date.strftime("%Y-%m-%d")
        elif isinstance(request.parameters.analysis_date, str):
            analysis_date = request.parameters.analysis_date
        else:
            analysis_date = datetime.now().strftime("%Y-%m-%d")
        logger.info(f"📅 [RunPreparation] 使用前端指定的分析日期: {analysis_date}")
    else:
        analysis_date = datetime.now().strftime("%Y-%m-%d")
        logger.info(f"📅 [RunPreparation] 使用当前日期作为分析日期: {analysis_date}")

    data_start_date, data_end_date = get_trading_date_range(analysis_date, lookback_days=10)
    logger.info(f"📅 [RunPreparation] 数据查询范围: {data_start_date} 至 {data_end_date} (最近10天)")

    return AnalysisRunPreparation(
        model_name=model_name,
        provider=provider,
        provider_info=provider_info,
        market_type=market_type,
        market_display_name=market_display_name,
        analysis_date=analysis_date,
        data_start_date=data_start_date,
        data_end_date=data_end_date,
        selected_analysts=selected_analysts,
        research_depth=research_depth,
        config=config,
    )
