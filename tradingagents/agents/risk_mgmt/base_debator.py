"""
风险辩论 Agent 基类

抽取共同逻辑，不同类型的分析师只需提供各自的 prompt 模板
"""
import time
from typing import Callable, Dict, Any

from tradingagents.utils.logging_init import get_logger
logger = get_logger("default")


def create_debator(
    llm,
    debater_type: str,
    prompt_template: str,
    history_key: str,
    latest_speaker: str,
    current_response_key: str
) -> Callable:
    """
    创建风险辩论节点的工厂函数

    Args:
        llm: LLM 实例
        debater_type: 分析师类型名称（如 "Safe", "Neutral", "Risky"）
        prompt_template: prompt 模板字符串
        history_key: history 字段的 key（如 "safe_history", "neutral_history"）
        latest_speaker: latest_speaker 的值
        current_response_key: 当前响应的 key（如 "current_safe_response"）
    """
    def debater_node(state) -> dict:
        risk_debate_state = state["risk_debate_state"]
        history = risk_debate_state.get("history", "")
        typed_history = risk_debate_state.get(history_key, "")

        # 获取其他分析师的响应
        other_responses = {}
        for key in ["current_risky_response", "current_safe_response", "current_neutral_response"]:
            if key != current_response_key:
                other_responses[key] = risk_debate_state.get(key, "")

        market_report = state["market_report"]
        sentiment_report = state["sentiment_report"]
        news_report = state["news_report"]
        fundamentals_report = state["fundamentals_report"]
        trader_decision = state["trader_investment_plan"]

        # 📊 记录输入数据长度
        logger.info(f"📊 [{debater_type} Analyst] 输入数据长度统计:")
        logger.info(f"  - market_report: {len(market_report):,} 字符")
        logger.info(f"  - sentiment_report: {len(sentiment_report):,} 字符")
        logger.info(f"  - news_report: {len(news_report):,} 字符")
        logger.info(f"  - fundamentals_report: {len(fundamentals_report):,} 字符")
        logger.info(f"  - trader_decision: {len(trader_decision):,} 字符")
        logger.info(f"  - history: {len(history):,} 字符")

        total_length = (len(market_report) + len(sentiment_report) +
                        len(news_report) + len(fundamentals_report) +
                        len(trader_decision) + len(history) +
                        sum(len(v) for v in other_responses.values()))
        logger.info(f"  - 总Prompt长度: {total_length:,} 字符 (~{total_length//4:,} tokens)")

        # 填充 prompt 模板
        prompt = prompt_template.format(
            trader_decision=trader_decision,
            market_report=market_report,
            sentiment_report=sentiment_report,
            news_report=news_report,
            fundamentals_report=fundamentals_report,
            history=history,
            strict_data_rules=(
                "严谨数据规则：\n"
                "- 只能使用上游报告中明确提供且有值的字段作为论据。\n"
                "- 如果字段被标记为“未提供”“N/A”“缺失字段”或上游明确禁止分析，你必须完全跳过该字段。\n"
                "- 不允许根据经验、常识、行业均值、历史印象或未给出的原始数据补充任何数值判断。\n"
                "- 如果交易员计划中引用了缺失字段，你应指出该依据不充分，而不是沿用它。"
            ),
            **other_responses
        )

        logger.info(f"⏱️ [{debater_type} Analyst] 开始调用LLM...")
        llm_start_time = time.time()

        from tradingagents.agents.utils.response_handler import ResponseHandler

        response = llm.invoke(prompt)

        llm_elapsed = time.time() - llm_start_time
        logger.info(f"⏱️ [{debater_type} Analyst] LLM调用完成，耗时: {llm_elapsed:.2f}秒")

        argument = f"{debater_type} Analyst: {ResponseHandler.extract_text(response)}"

        new_count = risk_debate_state["count"] + 1
        logger.info(f"🛡️ [{debater_type}分析师] 发言完成，计数: {risk_debate_state['count']} -> {new_count}")

        # 构建新的状态
        new_risk_debate_state = {
            "history": history + "\n" + argument,
            "risky_history": risk_debate_state.get("risky_history", ""),
            "safe_history": risk_debate_state.get("safe_history", ""),
            "neutral_history": risk_debate_state.get("neutral_history", ""),
            "latest_speaker": latest_speaker,
            "current_risky_response": risk_debate_state.get("current_risky_response", ""),
            "current_safe_response": risk_debate_state.get("current_safe_response", ""),
            "current_neutral_response": risk_debate_state.get("current_neutral_response", ""),
            "count": new_count,
        }
        # 更新当前类型的 history
        new_risk_debate_state[history_key] = typed_history + "\n" + argument
        # 更新当前响应
        new_risk_debate_state[current_response_key] = argument

        return {"risk_debate_state": new_risk_debate_state}

    return debater_node
