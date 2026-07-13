"""
多智能体分析结果提取器

职责：
1. 从 graph state 中提取有效报告
2. 规范化最终 decision 结构
3. 生成统一的 summary / recommendation
"""

from __future__ import annotations

import logging
import re
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


DEFAULT_DECISION = {
    "action": "持有",
    "confidence": 0.5,
    "risk_score": 0.3,
    "target_price": None,
    "reasoning": "暂无分析推理",
}

THINK_BLOCK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)
LEADING_ROLE_RE = re.compile(
    r"^\s*(?:Bull|Bear|Risky|Safe|Neutral)\s+Analyst:\s*",
    re.IGNORECASE,
)


def is_valid_report_content(content: str) -> bool:
    """验证报告内容是否有效。"""
    if not content or len(content.strip()) < 10:
        return False

    invalid_patterns = [
        "tool_call",
        "minimax:",
        "function_call",
        "error:",
        "exception:",
        '{"type":',
        '{"error":',
    ]

    content_lower = content.lower()
    for pattern in invalid_patterns:
        if pattern in content_lower:
            logger.warning(f"⚠️ [内容验证] 检测到无效内容模式: {pattern}")
            return False

    return True


def extract_reports_from_state(
    state: Any,
    fallback_payload: Optional[Dict[str, Any]] = None,
    strict: bool = False,
) -> Dict[str, str]:
    """从 state 中提取报告，必要时降级到 fallback payload。"""
    reports: Dict[str, str] = {}

    try:
        report_fields = [
            "market_report",
            "sentiment_report",
            "news_report",
            "fundamentals_report",
            "investment_plan",
            "trader_investment_plan",
            "final_trade_decision",
        ]

        for field in report_fields:
            if hasattr(state, field):
                value = getattr(state, field, "")
            elif isinstance(state, dict) and field in state:
                value = state[field]
            else:
                value = ""

            cleaned_value = sanitize_report_text(value) if isinstance(value, str) else value

            if isinstance(cleaned_value, str) and is_valid_report_content(cleaned_value):
                reports[field] = cleaned_value.strip()
                logger.info(f"📊 [REPORTS] 提取报告: {field} - 长度: {len(cleaned_value.strip())}")
            elif isinstance(cleaned_value, str) and len(cleaned_value.strip()) > 10:
                logger.warning(f"⚠️ [REPORTS] 跳过无效报告: {field} - 内容: {value[:100]}...")

        debate_state = getattr(state, "investment_debate_state", None) if hasattr(state, "investment_debate_state") else (state.get("investment_debate_state") if isinstance(state, dict) else None)
        if debate_state:
            _extract_debate_reports(
                debate_state=debate_state,
                reports=reports,
                history_keys=[
                    ("bull_history", "bull_researcher"),
                    ("bear_history", "bear_researcher"),
                ],
                decision_key="research_team_decision",
            )

        risk_state = getattr(state, "risk_debate_state", None) if hasattr(state, "risk_debate_state") else (state.get("risk_debate_state") if isinstance(state, dict) else None)
        if risk_state:
            _extract_debate_reports(
                debate_state=risk_state,
                reports=reports,
                history_keys=[
                    ("risky_history", "risky_analyst"),
                    ("safe_history", "safe_analyst"),
                    ("neutral_history", "neutral_analyst"),
                ],
                decision_key="risk_management_decision",
            )

        logger.info(f"📊 [REPORTS] 从state中提取到 {len(reports)} 个报告: {list(reports.keys())}")

        if strict and not reports:
            logger.error("❌ [REPORTS] 未提取到任何有效报告，分析可能失败")
            raise ValueError("未提取到任何有效的分析报告，请检查LLM返回数据")

    except Exception as e:
        logger.warning(f"⚠️ 提取reports时出错: {e}")
        if strict:
            raise

    if not reports and isinstance(fallback_payload, dict):
        for key, value in fallback_payload.items():
            if isinstance(value, str) and len(value) > 50:
                reports[key] = value
        if reports:
            logger.info(f"📊 降级：从fallback payload中提取到 {len(reports)} 个报告")

    if strict and not reports:
        logger.error("❌ [REPORTS] 严格模式下仍未提取到有效报告")
        raise ValueError("未提取到任何有效的分析报告，请检查LLM返回数据")

    return reports


def _extract_debate_reports(
    debate_state: Any,
    reports: Dict[str, str],
    history_keys: list[tuple[str, str]],
    decision_key: str,
) -> None:
    for source_key, report_key in history_keys:
        if hasattr(debate_state, source_key):
            content = getattr(debate_state, source_key, "")
        elif isinstance(debate_state, dict):
            content = debate_state.get(source_key, "")
        else:
            content = ""

        cleaned_content = sanitize_report_text(content) if isinstance(content, str) else content

        if cleaned_content and is_valid_report_content(cleaned_content):
            reports[report_key] = cleaned_content.strip()
            logger.info(f"📊 [REPORTS] 提取报告: {report_key} - 长度: {len(cleaned_content.strip())}")
        elif cleaned_content:
            logger.warning(f"⚠️ [REPORTS] 跳过无效报告: {report_key} - 内容: {str(content)[:100]}...")

    if hasattr(debate_state, "judge_decision"):
        decision_content = getattr(debate_state, "judge_decision", "")
    elif isinstance(debate_state, dict):
        decision_content = debate_state.get("judge_decision", "")
    else:
        decision_content = str(debate_state)

    cleaned_decision = sanitize_report_text(decision_content) if isinstance(decision_content, str) else decision_content

    if cleaned_decision and is_valid_report_content(cleaned_decision):
        reports[decision_key] = cleaned_decision.strip()
        logger.info(f"📊 [REPORTS] 提取报告: {decision_key} - 长度: {len(cleaned_decision.strip())}")
    elif cleaned_decision:
        logger.warning(f"⚠️ [REPORTS] 跳过无效报告: {decision_key} - 内容: {str(decision_content)[:100]}...")


def format_decision(decision: Any) -> Dict[str, Any]:
    """规范化最终 decision。"""
    try:
        if not isinstance(decision, dict):
            logger.warning(f"⚠️ Decision不是字典类型: {type(decision)}")
            return dict(DEFAULT_DECISION)

        target_price = decision.get("target_price")
        if target_price is not None and target_price != "N/A":
            try:
                if isinstance(target_price, str):
                    clean_price = target_price.replace("$", "").replace("¥", "").replace("￥", "").strip()
                    target_price = float(clean_price) if clean_price and clean_price != "None" else None
                elif isinstance(target_price, (int, float)):
                    target_price = float(target_price)
                else:
                    target_price = None
            except (TypeError, ValueError):
                target_price = None
        else:
            target_price = None

        action_translation = {
            "BUY": "买入",
            "SELL": "卖出",
            "HOLD": "持有",
            "buy": "买入",
            "sell": "卖出",
            "hold": "持有",
        }
        action = decision.get("action", "持有")

        formatted = {
            "action": action_translation.get(action, action),
            "confidence": decision.get("confidence", 0.5),
            "risk_score": decision.get("risk_score", 0.3),
            "target_price": target_price,
            "reasoning": sanitize_report_text(decision.get("reasoning", "暂无分析推理")),
        }
        logger.info(f"🎯 [DEBUG] 格式化后的decision: {formatted}")
        return formatted
    except Exception as e:
        logger.error(f"❌ 格式化decision失败: {e}")
        return dict(DEFAULT_DECISION)


def build_summary(
    formatted_decision: Dict[str, Any],
    reports: Dict[str, str],
    state: Any,
    stock_code: str,
) -> str:
    """优先使用结构化决策中的中文理由生成摘要。"""
    reasoning = str(formatted_decision.get("reasoning", "")).strip()
    if _is_preferred_summary_text(reasoning):
        logger.info(f"📝 [SUMMARY] 从decision.reasoning提取摘要: {len(reasoning)}字符")
        return _shorten_markdown_text(reasoning)

    final_decision_content = reports.get("risk_management_decision") or reports.get("final_trade_decision")
    if isinstance(final_decision_content, str) and len(final_decision_content) > 50:
        summary = _shorten_markdown_text(final_decision_content)
        logger.info(f"📝 [SUMMARY] 从final_trade_decision提取摘要: {len(summary)}字符")
        return summary

    if isinstance(state, dict):
        final_decision = state.get("final_trade_decision", "")
        if isinstance(final_decision, str) and len(final_decision) > 50:
            summary = _shorten_markdown_text(final_decision)
            logger.info(f"📝 [SUMMARY] 从state.final_trade_decision提取摘要: {len(summary)}字符")
            return summary

    for report_name, content in reports.items():
        if isinstance(content, str) and len(content) > 100:
            summary = _shorten_markdown_text(content)
            logger.info(f"📝 [SUMMARY] 从{report_name}提取摘要: {len(summary)}字符")
            return summary

    logger.warning("⚠️ [SUMMARY] 使用备用摘要")
    return f"对{stock_code}的分析已完成，请查看详细报告。"


def build_recommendation(formatted_decision: Dict[str, Any]) -> str:
    """从结构化 decision 生成推荐语。"""
    action = formatted_decision.get("action", "持有")
    target_price = formatted_decision.get("target_price")
    reasoning = formatted_decision.get("reasoning", "")

    recommendation = f"投资建议：{action}。"
    if target_price:
        recommendation += f"目标价格：{target_price}元。"
    if reasoning:
        recommendation += f"决策依据：{reasoning}"

    if recommendation.strip():
        logger.info(f"💡 [RECOMMENDATION] 生成投资建议: {len(recommendation)}字符")
        return recommendation

    logger.warning("⚠️ [RECOMMENDATION] 使用备用建议")
    return "请参考详细分析报告做出投资决策。"


def extract_analysis_outputs(
    state: Any,
    decision: Any,
    stock_code: str,
    strict_reports: bool = False,
) -> Dict[str, Any]:
    """提取本次分析的统一输出。"""
    fallback_payload = decision if isinstance(decision, dict) else None
    reports = extract_reports_from_state(
        state=state,
        fallback_payload=fallback_payload,
        strict=strict_reports,
    )
    formatted_decision = format_decision(decision)
    summary = build_summary(
        formatted_decision=formatted_decision,
        reports=reports,
        state=state,
        stock_code=stock_code,
    )
    recommendation = build_recommendation(formatted_decision)

    return {
        "reports": reports,
        "decision": formatted_decision,
        "summary": summary,
        "recommendation": recommendation,
    }


def _shorten_markdown_text(content: str, limit: int = 200) -> str:
    cleaned = _sanitize_summary_text(content)
    cleaned = cleaned[:limit].replace("#", "").replace("*", "").strip()
    if len(content) > limit:
        cleaned += "..."
    return cleaned


def _is_preferred_summary_text(text: str) -> bool:
    if not text or len(text) < 6:
        return False
    if text == DEFAULT_DECISION["reasoning"]:
        return False
    return _contains_chinese(text)


def _sanitize_summary_text(content: str) -> str:
    text = sanitize_report_text(content)
    if not text:
        return ""

    english_meta_patterns = [
        r"^The user wants me to act as .*?(?:\n|$)",
        r"^Let me analyze what's been said so far:?(?:\n|$)",
        r"^Bullish\s*\(.*?\)\s*Analyst:?(?:\n|$)",
        r"^Bearish\s*\(.*?\)\s*Analyst:?(?:\n|$)",
    ]
    for pattern in english_meta_patterns:
        text = re.sub(pattern, "", text, flags=re.IGNORECASE | re.MULTILINE)

    label_translations = {
        "Bull Analyst:": "看涨分析师：",
        "Bear Analyst:": "看跌分析师：",
        "Risky Analyst:": "激进风险分析师：",
        "Safe Analyst:": "保守风险分析师：",
        "Neutral Analyst:": "中性风险分析师：",
    }
    for english, chinese in label_translations.items():
        text = text.replace(english, chinese)

    return text.strip()


def sanitize_report_text(content: Any) -> str:
    text = str(content or "").strip()
    if not text:
        return ""

    text = THINK_BLOCK_RE.sub("", text)
    text = LEADING_ROLE_RE.sub("", text)
    text = re.sub(r"^\s*</?think>\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"^\s*你可以使用以下工具[:：].*$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r"^\s*可用工具[:：].*$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r"^\s*工具结果\s*\d+[:：].*$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r"^\s*get_[a-zA-Z0-9_]+\s*-\s*.*$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r"^\s*-\s*get_[a-zA-Z0-9_]+.*$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r"^\s*Previous trading day.*$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r"^\s*Price dropped.*$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r"^\s*In the China A-shares market.*$", "", text, flags=re.IGNORECASE | re.MULTILINE)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _contains_chinese(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text))
