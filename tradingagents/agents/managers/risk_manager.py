import time
import json

# 导入统一日志系统
from tradingagents.utils.logging_init import get_logger
from tradingagents.agents.utils.technical_conclusion_formatter import (
    format_technical_conclusion_for_prompt,
)
from tradingagents.agents.utils.response_handler import ResponseHandler
logger = get_logger("default")


def create_risk_manager(llm, memory):
    def is_reversal_pair(previous_action: str, current_action: str) -> bool:
        return (
            (previous_action == "买入" and current_action == "卖出")
            or (previous_action == "卖出" and current_action == "买入")
        )

    def risk_manager_node(state) -> dict:

        company_name = state["company_of_interest"]

        history = state["risk_debate_state"]["history"]
        risk_debate_state = state["risk_debate_state"]
        market_research_report = state["market_report"]
        news_report = state["news_report"]
        fundamentals_report = state["fundamentals_report"]
        sentiment_report = state["sentiment_report"]
        trader_plan = state["investment_plan"]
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

        structured_memory_context = ""
        reversal_guidance = ""
        state_memory = state.get("memory")
        if state_memory:
            previous_decision = state_memory.get("previous_decision", {}) if isinstance(state_memory.get("previous_decision"), dict) else {}
            previous_action = state_memory.get("previous_action") or previous_decision.get("action") or "未知"
            previous_confidence = state_memory.get("previous_confidence")
            if previous_confidence is None:
                previous_confidence = previous_decision.get("confidence", 0)
            credibility_score = state_memory.get("credibility_score", 0)
            alpha = state_memory.get("alpha", 0)
            stock_return = state_memory.get("stock_return", 0)
            correction_mode = state_memory.get("correction_mode", False)
            memory_summary = state_memory.get("summary", "")
            lesson_summary = state_memory.get("lesson_summary", "")
            position_advice = state_memory.get("position_advice")

            structured_memory_context = f"""

## 历史分析记忆

- 上次判断：{previous_action}
- 上次置信度：{int((previous_confidence or 0) * 100)}%
- 历史可信度：{credibility_score:.2f}
- 实际表现：股价变化 {stock_return:+.2f}%，Alpha {alpha:+.2f}%
- 历史摘要：{memory_summary or "暂无"}
- 经验教训：{lesson_summary or "暂无"}
"""
            if position_advice:
                structured_memory_context += f"- 上次仓位建议：{position_advice}\n"
            structured_memory_context += (
                "\n❌ 当前处于纠偏模式，请不要延续旧结论，必须优先依据当前风险辩论和当前数据重新裁决。\n"
                if correction_mode or credibility_score < 0.6
                else "\n✅ 历史判断有一定验证度，请先检查旧逻辑是否仍成立，再决定是否延续或反转。\n"
            )

            logger.info(
                f"🧠 [Risk Manager] 已注入结构化历史记忆: "
                f"action={previous_action}, credibility={credibility_score:.2f}, correction_mode={correction_mode}"
            )
            reversal_guidance = f"""

## 结论稳定性要求

- 你必须先将本次结论与上次判断「{previous_action}」进行对比。
- 如果你最终仍然支持与上次相同的方向，请明确说明“为什么延续原判断”。
- 如果你最终给出与上次相反的方向（仅指买入和卖出互相反转），你必须新增一个标题为 **结论反转说明** 的段落，逐条说明：
  1. 这次与上次相比，新增了什么关键信号；
  2. 哪些旧逻辑已经失效；
  3. 为什么反转后的结论比延续旧结论更稳健。
- 当历史可信度较高且当前并非纠偏模式时，除非你能给出明显更强的新证据，否则不要轻易从“买入”直接翻到“卖出”，或从“卖出”直接翻到“买入”；证据不足时应优先收敛到“持有”。
- 如果只是从买入/卖出调整为持有，或从持有调整为买入/卖出，也请简要说明“谨慎收敛/重新打开仓位”的原因。
"""

        prompt = f"""作为风险管理委员会主席和辩论主持人，您的目标是评估三位风险分析师——激进、中性和安全/保守——之间的辩论，并确定交易员的最佳行动方案。您的决策必须产生明确的建议：买入、卖出或持有。只有在有具体论据强烈支持时才选择持有，而不是在所有方面都似乎有效时作为后备选择。力求清晰和果断。

决策指导原则：
1. **总结关键论点**：提取每位分析师的最强观点，重点关注与背景的相关性。
2. **提供理由**：用辩论中的直接引用和反驳论点支持您的建议。
3. **完善交易员计划**：从交易员的原始计划**{trader_plan}**开始，根据分析师的见解进行调整。
4. **从过去的错误中学习**：使用**{past_memory_str}**中的经验教训来解决先前的误判，改进您现在做出的决策，确保您不会做出错误的买入/卖出/持有决定而亏损。

严谨数据规则：
- 只能依据上游报告中明确提供且有值的字段，以及风险辩论中基于这些字段形成的有效论点做裁决。
- 如果上游报告把某字段标记为“未提供”“N/A”“缺失字段”或明确禁止分析，你必须完全跳过该字段，不能将其作为支持或反对某一结论的依据。
- 如果交易员计划或分析师发言引用了缺失字段、脑补数值或未经验证的价格目标，你必须明确指出该依据无效，并在最终裁决中剔除。
- 只有在价格依据真实且充分时，才可以保留目标价；否则必须明确写“数据依据不足，暂不提供目标价”。
- 任何具体数字、百分比、A→B 的前后变化、均价溢价、回撤幅度、背离幅度，都必须在上游报告中已经明确出现；禁止你自行计算或归纳出新的数值。
- 如果要写“新增证据”“旧逻辑失效”或“短期噪声”，优先做定性判断；除非上游报告已经明确给出可直接引用的对比数值，否则不要写具体数值变化。

交付成果：
- 明确且可操作的建议：买入、卖出或持有。
- 基于辩论和过去反思的详细推理。

输出格式要求：
请在最终裁决中尽量使用以下结构化小节标题，并逐项给出结论：
1. **新增证据判断**
   - 说明本次相较上次，是否出现了足以改变结论的新证据。
   - 如果有，请指出最关键的新增证据是什么；若缺少可直接引用的历史对比数值，只做定性描述。
2. **旧逻辑有效性判断**
   - 说明上次结论依赖的核心逻辑现在是否仍然成立。
   - 如果失效，请明确指出失效点。
3. **短期噪声过滤判断**
   - 说明当前材料里哪些变化更像短期波动、情绪噪声或单次扰动。
   - 说明为什么这些因素不应被过度放大。
4. **最终结论说明**
   - 明确给出最终建议：买入、卖出或持有。
   - 说明这是“延续原判断”、“谨慎收敛”还是“方向反转”。
   - 如果发生方向反转，必须在这一部分下包含 **结论反转说明**。

{structured_memory_context}
{reversal_guidance}
{technical_context}

---

**分析师辩论历史：**
{history}

---

输出要求：
- 只输出风险裁决本身，不要复述用户要求、系统提示、角色设定、辩论任务或执行步骤
- 不要写“用户要求我”“我需要先”“根据我的角色定位”“按照系统提示”等元说明
- 不要解释你接下来会做什么，只展示最终风险评估与决策内容
- 如果证据不足，请直接说明依据不足，禁止为了完整性补造结论细节

专注于可操作的见解和持续改进。建立在过去经验教训的基础上，批判性地评估所有观点，确保每个决策都能带来更好的结果。请用中文撰写所有分析内容和建议。"""

        # 📊 统计 prompt 大小
        prompt_length = len(prompt)
        # 粗略估算 token 数量（中文约 1.5-2 字符/token，英文约 4 字符/token）
        estimated_tokens = int(prompt_length / 1.8)  # 保守估计

        logger.info(f"📊 [Risk Manager] Prompt 统计:")
        logger.info(f"   - 辩论历史长度: {len(history)} 字符")
        logger.info(f"   - 交易员计划长度: {len(trader_plan)} 字符")
        logger.info(f"   - 历史记忆长度: {len(past_memory_str)} 字符")
        logger.info(f"   - 总 Prompt 长度: {prompt_length} 字符")
        logger.info(f"   - 估算输入 Token: ~{estimated_tokens} tokens")

        # 增强的LLM调用，包含错误处理和重试机制
        max_retries = 3
        retry_count = 0
        response_content = ""

        while retry_count < max_retries:
            try:
                logger.info(f"🔄 [Risk Manager] 调用LLM生成交易决策 (尝试 {retry_count + 1}/{max_retries})")

                # ⏱️ 记录开始时间
                start_time = time.time()

                response = llm.invoke(prompt)

                # ⏱️ 记录结束时间
                elapsed_time = time.time() - start_time
                
                if response:
                    response_content = ResponseHandler.sanitize_analysis_output(
                        ResponseHandler.extract_text(response)
                    ).strip()

                    # 📊 统计响应信息
                    response_length = len(response_content)
                    estimated_output_tokens = int(response_length / 1.8)

                    # 尝试获取实际的 token 使用情况（如果 LLM 返回了）
                    usage_info = ""
                    if hasattr(response, 'response_metadata') and response.response_metadata:
                        metadata = response.response_metadata
                        if 'token_usage' in metadata:
                            token_usage = metadata['token_usage']
                            usage_info = f", 实际Token: 输入={token_usage.get('prompt_tokens', 'N/A')} 输出={token_usage.get('completion_tokens', 'N/A')} 总计={token_usage.get('total_tokens', 'N/A')}"

                    logger.info(f"⏱️ [Risk Manager] LLM调用耗时: {elapsed_time:.2f}秒")
                    logger.info(f"📊 [Risk Manager] 响应统计: {response_length} 字符, 估算~{estimated_output_tokens} tokens{usage_info}")

                    if len(response_content) > 10:  # 确保响应有实质内容
                        logger.info(f"✅ [Risk Manager] LLM调用成功")
                        break
                    else:
                        logger.warning(f"⚠️ [Risk Manager] LLM响应内容过短: {len(response_content)} 字符")
                        response_content = ""
                else:
                    logger.warning(f"⚠️ [Risk Manager] LLM响应为空或无效")
                    response_content = ""

            except Exception as e:
                elapsed_time = time.time() - start_time
                logger.error(f"❌ [Risk Manager] LLM调用失败 (尝试 {retry_count + 1}): {str(e)}")
                logger.error(f"⏱️ [Risk Manager] 失败前耗时: {elapsed_time:.2f}秒")
                response_content = ""
            
            retry_count += 1
            if retry_count < max_retries and not response_content:
                logger.info(f"🔄 [Risk Manager] 等待2秒后重试...")
                time.sleep(2)
        
        # 如果所有重试都失败，直接中断任务，避免向用户展示伪造的默认结论
        if not response_content:
            logger.error("❌ [Risk Manager] 所有LLM调用尝试失败，终止最终裁决生成")
            raise RuntimeError(f"Risk Judge 未生成有效最终裁决: {company_name}")

        new_risk_debate_state = {
            "judge_decision": ResponseHandler.sanitize_analysis_output(response_content),
            "history": risk_debate_state["history"],
            "risky_history": risk_debate_state["risky_history"],
            "safe_history": risk_debate_state["safe_history"],
            "neutral_history": risk_debate_state["neutral_history"],
            "latest_speaker": "Judge",
            "current_risky_response": risk_debate_state["current_risky_response"],
            "current_safe_response": risk_debate_state["current_safe_response"],
            "current_neutral_response": risk_debate_state["current_neutral_response"],
            "count": risk_debate_state["count"],
        }

        logger.info(f"📋 [Risk Manager] 最终决策生成完成，内容长度: {len(response_content)} 字符")
        if state_memory:
            previous_decision = state_memory.get("previous_decision", {}) if isinstance(state_memory.get("previous_decision"), dict) else {}
            previous_action = state_memory.get("previous_action") or previous_decision.get("action") or "未知"
            current_action = "持有"
            if "买入" in response_content:
                current_action = "买入"
            elif "卖出" in response_content:
                current_action = "卖出"
            logger.info(
                f"🔁 [Risk Manager] 结论稳定性检查: previous_action={previous_action}, "
                f"current_action={current_action}, reversed={is_reversal_pair(previous_action, current_action)}"
            )
        
        return {
            "risk_debate_state": new_risk_debate_state,
            "risk_management_decision": ResponseHandler.sanitize_analysis_output(response_content),
            "final_trade_decision": ResponseHandler.sanitize_analysis_output(response_content),
        }

    return risk_manager_node
