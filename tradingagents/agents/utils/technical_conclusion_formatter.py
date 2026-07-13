import json
from typing import Any, Dict, List


def format_technical_conclusion_for_prompt(technical_conclusion: Dict[str, Any]) -> str:
    """将结构化高级技术分析结论格式化为 prompt 片段"""
    if not isinstance(technical_conclusion, dict) or not technical_conclusion:
        return ""

    lines: List[str] = ["## 高级技术分析结论"]

    technical_score = technical_conclusion.get("technical_score")
    technical_bias = technical_conclusion.get("technical_bias")
    technical_summary = technical_conclusion.get("technical_summary")
    recommendation = technical_conclusion.get("recommendation")
    data_date = technical_conclusion.get("data_date")

    if technical_score is not None:
        lines.append(f"- 技术面综合得分：{technical_score}")
    if technical_bias:
        lines.append(f"- 技术方向判断：{technical_bias}")
    if recommendation:
        lines.append(f"- 技术侧建议：{recommendation}")
    if data_date:
        lines.append(f"- 技术数据日期：{data_date}")
    if technical_summary:
        lines.append(f"- 技术摘要：{technical_summary}")

    indicator_snapshot = technical_conclusion.get("indicator_snapshot") or {}
    if isinstance(indicator_snapshot, dict) and indicator_snapshot:
        indicator_lines: List[str] = []
        if indicator_snapshot.get("current_price") is not None:
            indicator_lines.append(f"当前价={indicator_snapshot.get('current_price')}")
        if indicator_snapshot.get("ma5") is not None:
            indicator_lines.append(f"MA5={indicator_snapshot.get('ma5')}")
        if indicator_snapshot.get("ma10") is not None:
            indicator_lines.append(f"MA10={indicator_snapshot.get('ma10')}")
        if indicator_snapshot.get("ma20") is not None:
            indicator_lines.append(f"MA20={indicator_snapshot.get('ma20')}")
        if indicator_snapshot.get("ma60") is not None:
            indicator_lines.append(f"MA60={indicator_snapshot.get('ma60')}")
        if indicator_snapshot.get("rsi") is not None:
            indicator_lines.append(f"RSI(14)={indicator_snapshot.get('rsi')}")
        if indicator_snapshot.get("dif") is not None:
            indicator_lines.append(f"MACD DIF={indicator_snapshot.get('dif')}")
        if indicator_snapshot.get("dea") is not None:
            indicator_lines.append(f"MACD DEA={indicator_snapshot.get('dea')}")
        if indicator_snapshot.get("macd") is not None:
            indicator_lines.append(f"MACD={indicator_snapshot.get('macd')}")
        if indicator_snapshot.get("boll_upper") is not None:
            indicator_lines.append(f"BOLL上轨={indicator_snapshot.get('boll_upper')}")
        if indicator_snapshot.get("boll_mid") is not None:
            indicator_lines.append(f"BOLL中轨={indicator_snapshot.get('boll_mid')}")
        if indicator_snapshot.get("boll_lower") is not None:
            indicator_lines.append(f"BOLL下轨={indicator_snapshot.get('boll_lower')}")
        if indicator_lines:
            lines.append(f"- 结构化技术指标快照：{'；'.join(indicator_lines)}")

    key_signals = technical_conclusion.get("key_signals") or []
    if key_signals:
        lines.append("- 关键信号：")
        for signal in key_signals[:5]:
            if not isinstance(signal, dict):
                continue
            theory = signal.get("theory_label") or signal.get("theory") or "未知理论"
            signal_type = signal.get("type") or "未知"
            strength = signal.get("strength")
            description = signal.get("description") or ""
            if strength is None:
                lines.append(f"  - {theory} / {signal_type}: {description}")
            else:
                lines.append(f"  - {theory} / {signal_type} / 强度{strength}: {description}")

    key_levels = technical_conclusion.get("key_levels") or {}
    if isinstance(key_levels, dict) and key_levels:
        support = key_levels.get("support") or []
        resistance = key_levels.get("resistance") or []
        if support:
            lines.append(f"- 关键支撑位：{json.dumps(support, ensure_ascii=False)}")
        if resistance:
            lines.append(f"- 关键阻力位：{json.dumps(resistance, ensure_ascii=False)}")

    lines.append("请把这份高级技术分析视为当前轮分析的重要输入证据之一，与市场、新闻、情绪、基本面和历史记忆交叉验证后再下结论。")
    lines.append("若其中未明确给出具体数值或前后对比数值，禁止在下游自行补充百分比、差值、A→B变化或历史幅度。")
    return "\n".join(lines)
