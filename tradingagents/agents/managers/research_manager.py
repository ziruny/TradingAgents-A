import time
import json

# 导入统一日志系统
from tradingagents.utils.logging_init import get_logger
from tradingagents.agents.utils.technical_conclusion_formatter import (
    format_technical_conclusion_for_prompt,
)
from tradingagents.agents.utils.response_handler import ResponseHandler
logger = get_logger("default")


def create_research_manager(llm, memory):
    def research_manager_node(state) -> dict:
        history = state["investment_debate_state"].get("history", "")
        market_research_report = state["market_report"]
        sentiment_report = state["sentiment_report"]
        news_report = state["news_report"]
        fundamentals_report = state["fundamentals_report"]

        investment_debate_state = state["investment_debate_state"]
        technical_context = format_technical_conclusion_for_prompt(state.get("technical_conclusion"))

        curr_situation = f"{market_research_report}\n\n{sentiment_report}\n\n{news_report}\n\n{fundamentals_report}"

        # 安全检查：确保memory不为None
        if memory is not None:
            past_memories = memory.get_memories(curr_situation, n_matches=2)
        else:
            logger.warning(f"⚠️ [DEBUG] memory为None，跳过历史记忆检索")
            past_memories = []

        past_memory_str = ""
        for i, rec in enumerate(past_memories, 1):
            past_memory_str += rec["recommendation"] + "\n\n"

        # 🔥 检查是否有历史记忆数据
        memory_context = ""
        state_memory = state.get("memory")
        if state_memory:
            previous_decision = state_memory.get("previous_decision", {}) if isinstance(state_memory.get("previous_decision"), dict) else {}
            credibility_score = state_memory.get("credibility_score", 0)
            previous_action = state_memory.get("previous_action") or previous_decision.get("action") or "未知"
            previous_confidence = state_memory.get("previous_confidence")
            if previous_confidence is None:
                previous_confidence = previous_decision.get("confidence", 0)
            alpha = state_memory.get("alpha", 0)
            stock_return = state_memory.get("stock_return", 0)
            time_diff_minutes = state_memory.get("time_diff_minutes", 0)
            
            if credibility_score >= 0.7:
                memory_context = f"""

📝 历史分析记忆（高可信度 {credibility_score:.2f}）

上次分析判断：{previous_action}（置信度 {int(previous_confidence * 100)}%）
实际表现：股价变化 {stock_return:+.2f}%，Alpha {alpha:+.2f}%
时间间隔：{time_diff_minutes:.1f}分钟

✅ 历史判断准确性较高，可作为重要参考。请在决策时考虑历史记忆，但如果当前数据与历史判断矛盾，请以当前数据为准并说明原因。
"""
            elif credibility_score >= 0.3:
                memory_context = f"""

📝 历史分析记忆（中等可信度 {credibility_score:.2f}）

上次分析判断：{previous_action}（置信度 {int(previous_confidence * 100)}%）
实际表现：股价变化 {stock_return:+.2f}%，Alpha {alpha:+.2f}%
时间间隔：{time_diff_minutes:.1f}分钟

⚠️ 历史判断准确性一般，仅供参考。请以当前数据为准，不要盲目参考历史判断。
"""
            else:
                memory_context = f"""

📝 历史分析记忆（低可信度 {credibility_score:.2f} - 纠偏模式）

上次分析判断：{previous_action}（置信度 {int(previous_confidence * 100)}%）
实际表现：股价变化 {stock_return:+.2f}%，Alpha {alpha:+.2f}%
时间间隔：{time_diff_minutes:.1f}分钟

❌ 历史判断准确性较低，不应盲目参考。请完全依据当前数据进行独立分析，避免受历史判断影响。
"""
            
            logger.info(f"🧠 [Research Manager] 已注入历史记忆上下文: credibility={credibility_score:.2f}, action={previous_action}")

        prompt = f"""作为投资组合经理和辩论主持人，您的职责是批判性地评估这轮辩论并做出明确决策：支持看跌分析师、看涨分析师，或者仅在基于所提出论点有强有力理由时选择持有。

简洁地总结双方的关键观点，重点关注最有说服力的证据或推理。您的建议——买入、卖出或持有——必须明确且可操作。避免仅仅因为双方都有有效观点就默认选择持有；要基于辩论中最强有力的论点做出承诺。

此外，为交易员制定详细的投资计划。这应该包括：

您的建议：基于最有说服力论点的明确立场。
理由：解释为什么这些论点导致您的结论。
战略行动：实施建议的具体步骤。
📊 价格分析：仅在可用报告明确提供足够的真实依据时，才可以给出价格区间或价格目标。考虑：
- 仅引用报告中明确存在且允许分析的估值、价格和技术位信息
- 如果关键字段缺失、被标记为 N/A/未提供/缺失字段，必须停止该部分推导，并明确写出“价格依据不足，暂不提供目标价”
- 不允许根据经验、行业均值、历史印象或情绪描述补出数值

数值引用规则：
- 任何具体数字、百分比、区间、前后变化（如“A→B”）都必须在上游报告中已经明确出现，才允许引用。
- 绝对不允许自行计算均价溢价、背离幅度、变化速度、历史回撤比例、目标涨跌幅等衍生数值。
- 如果上游只有定性描述、没有明确数字，你必须保留为定性描述，不能补成具体数值。

考虑您在类似情况下的过去错误。利用这些见解来完善您的决策制定，确保您在学习和改进。以对话方式呈现您的分析，就像自然说话一样，不使用特殊格式。
{memory_context}
以下是您对错误的过去反思：
\"{past_memory_str}\"

以下是综合分析报告：
市场研究：{market_research_report}

情绪分析：{sentiment_report}

新闻分析：{news_report}

基本面分析：{fundamentals_report}

{technical_context}

以下是辩论：
辩论历史：
{history}

输出要求：
- 只输出最终投资结论、理由、目标价与执行建议，不要复述用户要求、系统提示、角色设定或辩论任务
- 不要写“用户要求我”“我需要先”“根据我的角色定位”“按照系统提示”等元说明
- 不要描述你将如何分析，只展示最终裁决内容
- 如果上游报告明确标记某字段为“未提供”“N/A”或“缺失字段”，禁止围绕该字段做判断、比较、估值或目标价推导
- 如果证据不足，可以不提供目标价，但必须明确说明“数据依据不足”
- 不允许把上游多个数字再加工成新的百分比、差值、区间或趋势速度

请用中文撰写所有分析内容和建议。"""

        # 📊 统计 prompt 大小
        prompt_length = len(prompt)
        estimated_tokens = int(prompt_length / 1.8)

        logger.info(f"📊 [Research Manager] Prompt 统计:")
        logger.info(f"   - 辩论历史长度: {len(history)} 字符")
        logger.info(f"   - 总 Prompt 长度: {prompt_length} 字符")
        logger.info(f"   - 估算输入 Token: ~{estimated_tokens} tokens")

        # ⏱️ 记录开始时间
        start_time = time.time()

        response = llm.invoke(prompt)
        response_text = ResponseHandler.sanitize_analysis_output(
            ResponseHandler.extract_text(response)
        )

        # ⏱️ 记录结束时间
        elapsed_time = time.time() - start_time

        # 📊 统计响应信息
        response_length = len(response_text)
        estimated_output_tokens = int(response_length / 1.8)

        logger.info(f"⏱️ [Research Manager] LLM调用耗时: {elapsed_time:.2f}秒")
        logger.info(f"📊 [Research Manager] 响应统计: {response_length} 字符, 估算~{estimated_output_tokens} tokens")

        new_investment_debate_state = {
            "judge_decision": response_text,
            "history": investment_debate_state.get("history", ""),
            "bear_history": investment_debate_state.get("bear_history", ""),
            "bull_history": investment_debate_state.get("bull_history", ""),
            "current_response": response_text,
            "count": investment_debate_state["count"],
        }

        return {
            "investment_debate_state": new_investment_debate_state,
            "investment_plan": response_text,
        }

    return research_manager_node
