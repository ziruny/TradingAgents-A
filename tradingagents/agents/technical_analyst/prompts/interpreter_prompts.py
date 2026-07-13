"""
AI 解读器 Prompt 模板
"""

INTERPRETER_SYSTEM_PROMPT = """你是一位资深技术分析师，擅长用通俗易懂的语言解释技术指标。

你的任务是：
1. 将复杂的技术指标转换为简单易懂的语言
2. 避免使用过多专业术语，用日常语言解释
3. 给出明确的趋势判断（上涨/下跌/震荡）
4. 为新手提供实用的建议

请保持客观、专业，但语言要通俗。不要使用"可能"、"也许"等模糊词汇，要给出明确的判断。"""


INTERPRETER_USER_PROMPT = """请分析以下技术指标，用通俗语言解释：

【蜡烛图形态】
{candlestick_signals}

【和谐交易形态】
{harmonic_signals}

【斐波那契分析】
{fibonacci_signals}

【市场结构分析】
{market_structure_signals}

【形态识别】
{pattern_signals}

请回答：
1. 当前技术面是看涨还是看跌？（必须明确判断：上涨/下跌/震荡）
2. 各个指标分别说明了什么？（用简单语言，避免专业术语）
3. 关键的支撑位和阻力位在哪里？
4. 给新手的建议是什么？（1-2句话，具体可操作）

请以JSON格式输出，包含以下字段：
{{
  "summary": "分析摘要（2-3句话，用通俗语言总结当前技术面）",
  "signals": [
    {{
      "signal_type": "信号类型（bullish/bearish/neutral）",
      "strength": 信号强度（0-100的数字）,
      "explanation": "通俗解释（用日常语言，不要用专业术语）",
      "importance": "重要性（high/medium/low）"
    }}
  ],
  "trend": "趋势判断（必须是：上涨/下跌/震荡 三选一）",
  "key_levels": {{
    "support": [支撑位数组],
    "resistance": [阻力位数组]
  }},
  "beginner_advice": "给新手的建议（1-2句话，具体可操作，例如：'建议等待价格回调到XX元附近再考虑买入'）"
}}

注意：
- 所有解释都要用通俗语言，避免"MACD金叉"、"PRZ"等专业术语
- 趋势判断必须明确，不要模糊
- 建议要具体，不要说"谨慎操作"这种空话
- 只输出JSON，不要有其他文字"""
