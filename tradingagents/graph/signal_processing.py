# TradingAgents/graph/signal_processing.py

from typing import Optional

from langchain_openai import ChatOpenAI

# 导入统一日志系统和图处理模块日志装饰器
from tradingagents.utils.logging_init import get_logger
from tradingagents.utils.tool_logging import log_graph_module
logger = get_logger("graph.signal_processing")


class SignalProcessor:
    """Processes trading signals to extract actionable decisions."""

    MAX_DECISION_RETRIES = 2

    @staticmethod
    def _truncate_text(value, limit: int = 180) -> str:
        text = "" if value is None else str(value)
        return text if len(text) <= limit else text[:limit] + "..."

    def _log_decision_trace(self, stage: str, payload: dict) -> None:
        try:
            logger.info(f"🧾 [DecisionTrace] {stage}: {payload}")
        except Exception:
            logger.info(f"🧾 [DecisionTrace] {stage}: <unserializable payload>")

    def __init__(self, quick_thinking_llm: ChatOpenAI):
        """Initialize with an LLM for processing."""
        self.quick_thinking_llm = quick_thinking_llm

    @log_graph_module("signal_processing")
    def process_signal(self, full_signal: str, stock_symbol: str = None) -> dict:
        """
        Process a full trading signal to extract structured decision information.

        Args:
            full_signal: Complete trading signal text
            stock_symbol: Stock symbol to determine currency type

        Returns:
            Dictionary containing extracted decision information
        """

        # 验证输入参数
        if not full_signal or not isinstance(full_signal, str) or len(full_signal.strip()) == 0:
            logger.error(f"❌ [SignalProcessor] 输入信号为空或无效: {repr(full_signal)}")
            return {
                'action': '持有',
                'target_price': None,
                'confidence': 0.5,
                'risk_score': 0.5,
                'reasoning': '输入信号无效，默认持有建议'
            }

        # 清理和验证信号内容
        full_signal = full_signal.strip()
        if len(full_signal) == 0:
            logger.error(f"❌ [SignalProcessor] 信号内容为空")
            return {
                'action': '持有',
                'target_price': None,
                'confidence': 0.5,
                'risk_score': 0.5,
                'reasoning': '信号内容为空，默认持有建议'
            }

        # 检测股票类型和货币
        from tradingagents.utils.stock_utils import StockUtils

        market_info = StockUtils.get_market_info(stock_symbol)
        is_china = market_info['is_china']
        is_hk = market_info['is_hk']
        currency = market_info['currency_name']
        currency_symbol = market_info['currency_symbol']

        logger.info(f"🔍 [SignalProcessor] 处理信号: 股票={stock_symbol}, 市场={market_info['market_name']}, 货币={currency}",
                   extra={'stock_symbol': stock_symbol, 'market': market_info['market_name'], 'currency': currency})
        self._log_decision_trace(
            "process_start",
            {
                "stock_symbol": stock_symbol,
                "market": market_info["market_name"],
                "currency": currency,
                "signal_length": len(full_signal),
                "signal_preview": self._truncate_text(full_signal),
            },
        )

        messages = [
            (
                "system",
                f"""您是一位专业的金融分析助手，负责从交易员的分析报告中提取结构化的投资决策信息。

请从提供的分析报告中提取以下信息，并以JSON格式返回：

{{
    "action": "买入/持有/卖出",
    "target_price": 数字或null（仅当报告中明确提供目标价时填写）,
    "confidence": 数字(0-1之间，如果没有明确提及则为0.7),
    "risk_score": 数字(0-1之间，如果没有明确提及则为0.5),
    "reasoning": "决策的主要理由摘要"
}}

请确保：
1. action字段必须是"买入"、"持有"或"卖出"之一（绝对不允许使用英文buy/hold/sell）
2. 只有当原报告明确给出目标价时，target_price才填写数字；如果原报告未明确提供，则必须返回 null
3. confidence和risk_score应该在0-1之间
4. reasoning应该是简洁的中文摘要
5. 所有内容必须使用中文，不允许任何英文投资建议
6. 不允许根据报告中的当前价、涨跌幅、支撑阻力位或任何模糊描述自行推算目标价

特别注意：
- 股票代码 {stock_symbol or '未知'} 是{market_info['market_name']}，使用{currency}计价
- 如果原报告确有目标价，目标价格必须与股票的交易货币一致（{currency_symbol}）

如果某些信息在报告中没有明确提及，请使用合理的默认值。""",
            ),
            ("human", full_signal),
        ]

        # 验证messages内容
        if not messages or len(messages) == 0:
            logger.error(f"❌ [SignalProcessor] messages为空")
            return self._get_default_decision()
        
        # 验证human消息内容
        human_content = messages[1][1] if len(messages) > 1 else ""
        if not human_content or len(human_content.strip()) == 0:
            logger.error(f"❌ [SignalProcessor] human消息内容为空")
            return self._get_default_decision()

        logger.debug(f"🔍 [SignalProcessor] 准备调用LLM，消息数量: {len(messages)}, 信号长度: {len(full_signal)}")

        try:
            response = self.quick_thinking_llm.invoke(messages).content
            # LLM 可能返回 list 或 str，统一为字符串
            if isinstance(response, list):
                response = " ".join(str(item) for item in response)
            logger.debug(f"🔍 [SignalProcessor] LLM响应: {str(response)[:200]}...")

            result = self._extract_structured_decision(
                response_text=str(response),
                full_signal=full_signal,
                is_china=is_china,
                stock_symbol=stock_symbol,
            )
            is_valid, reason = self._is_valid_decision_object(result)
            self._log_decision_trace(
                "first_pass_validation",
                {
                    "stock_symbol": stock_symbol,
                    "is_valid": is_valid,
                    "reason": reason,
                    "result": result,
                },
            )
            if is_valid:
                return result

            logger.warning(f"⚠️ [SignalProcessor] 首次结构化结果无效，准备重试: {reason}")
            repair_source = str(response)
            for retry_index in range(1, self.MAX_DECISION_RETRIES + 1):
                repaired_response = self._retry_extract_decision_object(
                    full_signal=full_signal,
                    previous_response=repair_source,
                    stock_symbol=stock_symbol,
                    currency=currency,
                    currency_symbol=currency_symbol,
                    market_name=market_info['market_name'],
                )
                repair_source = repaired_response
                result = self._extract_structured_decision(
                    response_text=repaired_response,
                    full_signal=full_signal,
                    is_china=is_china,
                    stock_symbol=stock_symbol,
                )
                is_valid, reason = self._is_valid_decision_object(result)
                self._log_decision_trace(
                    "retry_validation",
                    {
                        "stock_symbol": stock_symbol,
                        "retry_index": retry_index,
                        "is_valid": is_valid,
                        "reason": reason,
                        "repaired_response_preview": self._truncate_text(repaired_response),
                        "result": result,
                    },
                )
                if is_valid:
                    logger.info(f"✅ [SignalProcessor] 第 {retry_index} 次重试后获得有效对象")
                    return result
                logger.warning(f"⚠️ [SignalProcessor] 第 {retry_index} 次重试后仍无效: {reason}")

            logger.warning("⚠️ [SignalProcessor] 多次重试后仍未得到有效对象，使用最后一次结果")
            self._log_decision_trace(
                "fallback_result",
                {
                    "stock_symbol": stock_symbol,
                    "result": result,
                },
            )
            return result

        except Exception as e:
            logger.error(f"信号处理错误: {e}", exc_info=True, extra={'stock_symbol': stock_symbol})
            # 回退到简单提取
            return self._extract_simple_decision(full_signal)

    def _extract_structured_decision(
        self,
        response_text: str,
        full_signal: str,
        is_china: bool,
        stock_symbol: str = None,
    ) -> dict:
        import re

        json_text = self._extract_json_candidate(response_text)
        if json_text:
            logger.debug(f"🔍 [SignalProcessor] 提取的JSON: {json_text}")
            self._log_decision_trace(
                "json_candidate_found",
                {
                    "stock_symbol": stock_symbol,
                    "json_preview": self._truncate_text(json_text),
                },
            )
            decision_data = self._parse_json_robust(json_text)
            return self._normalize_decision_data(
                decision_data=decision_data,
                full_signal=full_signal,
                is_china=is_china,
                stock_symbol=stock_symbol,
            )

        logger.warning("⚠️ [SignalProcessor] 未找到 JSON 对象，回退简单提取")
        self._log_decision_trace(
            "json_candidate_missing",
            {
                "stock_symbol": stock_symbol,
                "response_preview": self._truncate_text(response_text),
            },
        )
        return self._extract_simple_decision(response_text)

    def _extract_json_candidate(self, response_text: str) -> Optional[str]:
        import re

        code_block = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', response_text, re.DOTALL)
        if code_block:
            json_text = code_block.group(1)
            logger.debug(f"🔍 [SignalProcessor] 从代码块提取JSON: {json_text[:100]}...")
            return json_text

        start_idx = response_text.find('{')
        if start_idx >= 0:
            depth = 0
            end_idx = start_idx
            for i in range(start_idx, len(response_text)):
                if response_text[i] == '{':
                    depth += 1
                elif response_text[i] == '}':
                    depth -= 1
                    if depth == 0:
                        end_idx = i
                        break
            if end_idx > start_idx:
                json_text = response_text[start_idx:end_idx + 1]
                logger.debug(f"🔍 [SignalProcessor] 平衡匹配提取JSON (长度={len(json_text)}): {json_text[:100]}...")
                return json_text
        return None

    def _normalize_decision_data(
        self,
        decision_data: dict,
        full_signal: str,
        is_china: bool,
        stock_symbol: str = None,
    ) -> dict:
        import re

        action = decision_data.get('action', '持有')
        if action not in ['买入', '持有', '卖出']:
            action_map = {
                'buy': '买入', 'hold': '持有', 'sell': '卖出',
                'BUY': '买入', 'HOLD': '持有', 'SELL': '卖出',
                '购买': '买入', '保持': '持有', '出售': '卖出',
                'purchase': '买入', 'keep': '持有', 'dispose': '卖出'
            }
            action = action_map.get(action, '持有')
            if action != decision_data.get('action', '持有'):
                logger.debug(f"🔍 [SignalProcessor] 投资建议映射: {decision_data.get('action')} -> {action}")

        target_price = decision_data.get('target_price')
        if target_price is None or target_price == "null" or target_price == "":
            target_price = None
            logger.info(f"🔍 [SignalProcessor] 原报告未明确提供目标价格，保持为None: stock={stock_symbol}")
        else:
            try:
                if isinstance(target_price, str):
                    clean_price = target_price.replace('$', '').replace('¥', '').replace('￥', '').replace('元', '').replace('美元', '').strip()
                    target_price = float(clean_price) if clean_price and clean_price.lower() not in ['none', 'null', ''] else None
                elif isinstance(target_price, (int, float)):
                    target_price = float(target_price)
                logger.debug(f"🔍 [SignalProcessor] 处理后的目标价格: {target_price}")
            except (ValueError, TypeError):
                target_price = None
                logger.warning(f"🔍 [SignalProcessor] 价格转换失败，设置为None: stock={stock_symbol}")

        result = {
            'action': action,
            'target_price': target_price,
            'confidence': self._clamp_score(decision_data.get('confidence', 0.7), default=0.7),
            'risk_score': self._clamp_score(decision_data.get('risk_score', 0.5), default=0.5),
            'reasoning': str(decision_data.get('reasoning', '基于综合分析的投资建议')).strip() or '基于综合分析的投资建议'
        }
        self._log_decision_trace(
            "normalized_decision",
            {
                "stock_symbol": stock_symbol,
                "input_keys": sorted(list(decision_data.keys())) if isinstance(decision_data, dict) else [],
                "result": result,
            },
        )
        logger.info(
            f"🔍 [SignalProcessor] 处理结果: {result}",
            extra={'action': result['action'], 'target_price': result['target_price'],
                   'confidence': result['confidence'], 'stock_symbol': stock_symbol}
        )
        return result

    def _retry_extract_decision_object(
        self,
        full_signal: str,
        previous_response: str,
        stock_symbol: str,
        currency: str,
        currency_symbol: str,
        market_name: str,
    ) -> str:
        messages = [
            (
                "system",
                f"""你是一个严格的 JSON 修复器。你的唯一任务是输出一个可被 json.loads 解析的 JSON 对象。

必须满足：
1. 只输出 JSON 对象本身，不能有解释、不能有 Markdown、不能有代码块。
2. 字段必须且只能包含: action, target_price, confidence, risk_score, reasoning
3. action 只能是"买入"、"持有"、"卖出"
4. 只有当原始分析报告明确给出目标价时，target_price 才能是数字；否则必须是 null
5. confidence 和 risk_score 必须是 0 到 1 之间的数字
6. reasoning 必须是中文简短摘要
7. 股票代码 {stock_symbol or '未知'} 使用 {currency_symbol} / {currency} 计价
8. 严禁根据当前价、支撑阻力位、涨跌幅或常识自行推算 target_price"""
            ),
            (
                "human",
                f"""原始分析报告：
{full_signal}

上一次提取结果（可能错误）：
{previous_response}

现在请直接返回合法 JSON 对象。"""
            ),
        ]
        repaired = self.quick_thinking_llm.invoke(messages).content
        if isinstance(repaired, list):
            repaired = " ".join(str(item) for item in repaired)
        self._log_decision_trace(
            "retry_response_received",
            {
                "stock_symbol": stock_symbol,
                "response_preview": self._truncate_text(repaired),
            },
        )
        return str(repaired)

    def _is_valid_decision_object(self, decision: dict) -> tuple[bool, str]:
        if not isinstance(decision, dict):
            return False, "decision 不是对象"

        action = decision.get("action")
        if action not in {"买入", "持有", "卖出"}:
            return False, f"action 非法: {action}"

        reasoning = decision.get("reasoning")
        if not isinstance(reasoning, str) or len(reasoning.strip()) < 4:
            return False, "reasoning 为空或过短"

        try:
            confidence = float(decision.get("confidence"))
            risk_score = float(decision.get("risk_score"))
        except (TypeError, ValueError):
            return False, "confidence 或 risk_score 不是数字"

        if not (0 <= confidence <= 1):
            return False, f"confidence 超范围: {confidence}"
        if not (0 <= risk_score <= 1):
            return False, f"risk_score 超范围: {risk_score}"

        target_price = decision.get("target_price")
        if target_price is not None:
            try:
                target_price = float(target_price)
            except (TypeError, ValueError):
                return False, f"target_price 非数字: {target_price}"
            if target_price <= 0:
                return False, f"target_price 非正数: {target_price}"

        return True, "ok"

    @staticmethod
    def _clamp_score(value, default: float) -> float:
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return default
        return max(0.0, min(1.0, numeric))

    def _smart_price_estimation(self, text: str, action: str, is_china: bool) -> float:
        """智能价格推算方法"""
        import re
        
        # 尝试从文本中提取当前价格和涨跌幅信息
        current_price = None
        percentage_change = None
        
        # 提取当前价格
        current_price_patterns = [
            r'当前价[格位]?[：:]?\s*[¥\$]?(\d+(?:\.\d+)?)',
            r'现价[：:]?\s*[¥\$]?(\d+(?:\.\d+)?)',
            r'股价[：:]?\s*[¥\$]?(\d+(?:\.\d+)?)',
            r'价格[：:]?\s*[¥\$]?(\d+(?:\.\d+)?)',
        ]
        
        for pattern in current_price_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    current_price = float(match.group(1))
                    break
                except ValueError:
                    continue
        
        # 提取涨跌幅信息
        percentage_patterns = [
            r'上涨\s*(\d+(?:\.\d+)?)%',
            r'涨幅\s*(\d+(?:\.\d+)?)%',
            r'增长\s*(\d+(?:\.\d+)?)%',
            r'(\d+(?:\.\d+)?)%\s*的?上涨',
        ]
        
        for pattern in percentage_patterns:
            match = re.search(pattern, text)
            if match:
                try:
                    percentage_change = float(match.group(1)) / 100
                    break
                except ValueError:
                    continue
        
        # 基于动作和信息推算目标价
        if current_price and percentage_change:
            if action == '买入':
                return round(current_price * (1 + percentage_change), 2)
            elif action == '卖出':
                return round(current_price * (1 - percentage_change), 2)
        
        # 如果有当前价格但没有涨跌幅，使用默认估算
        if current_price:
            if action == '买入':
                # 买入建议默认10-20%涨幅
                multiplier = 1.15 if is_china else 1.12
                return round(current_price * multiplier, 2)
            elif action == '卖出':
                # 卖出建议默认5-10%跌幅
                multiplier = 0.95 if is_china else 0.92
                return round(current_price * multiplier, 2)
            else:  # 持有
                # 持有建议使用当前价格
                return current_price
        
        return None

    def _extract_simple_decision(self, text: str) -> dict:
        """简单的决策提取方法作为备用"""
        import re

        # 提取动作
        action = '持有'  # 默认
        if re.search(r'买入|BUY', text, re.IGNORECASE):
            action = '买入'
        elif re.search(r'卖出|SELL', text, re.IGNORECASE):
            action = '卖出'
        elif re.search(r'持有|HOLD', text, re.IGNORECASE):
            action = '持有'

        # 尝试提取目标价格（使用增强的模式）
        target_price = None
        price_patterns = [
            r'目标价[位格]?[：:]?\s*[¥\$]?(\d+(?:\.\d+)?)',  # 目标价位: 45.50
            r'\*\*目标价[位格]?\*\*[：:]?\s*[¥\$]?(\d+(?:\.\d+)?)',  # **目标价位**: 45.50
            r'目标[：:]?\s*[¥\$]?(\d+(?:\.\d+)?)',         # 目标: 45.50
            r'价格[：:]?\s*[¥\$]?(\d+(?:\.\d+)?)',         # 价格: 45.50
            r'[¥\$](\d+(?:\.\d+)?)',                      # ¥45.50 或 $190
            r'(\d+(?:\.\d+)?)元',                         # 45.50元
        ]

        for pattern in price_patterns:
            price_match = re.search(pattern, text)
            if price_match:
                try:
                    target_price = float(price_match.group(1))
                    break
                except ValueError:
                    continue

        return {
            'action': action,
            'target_price': target_price,
            'confidence': 0.7,
            'risk_score': 0.5,
            'reasoning': '基于综合分析的投资建议'
        }

    @staticmethod
    def _parse_json_robust(text: str) -> dict:
        """鲁棒的JSON解析，处理单引号、markdown代码块、尾部逗号、注释、双花括号等LLM常见输出问题"""
        import json
        import ast
        import re

        original_text = text

        # 策略0: 清理markdown代码块标记和多余空白
        text = re.sub(r'```(?:json)?\s*', '', text)
        text = re.sub(r'```', '', text)
        text = text.strip()

        # 策略1: 直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass

        # 策略2: 去掉尾部逗号后解析（LLM常犯错误：{"a":1,}）
        try:
            fixed = re.sub(r',\s*}', '}', text)
            fixed = re.sub(r',\s*]', ']', fixed)
            return json.loads(fixed)
        except json.JSONDecodeError:
            pass

        # 策略3: 单引号替换为双引号（先处理尾部逗号）
        try:
            fixed = text.replace("'", '"')
            fixed = re.sub(r',\s*}', '}', fixed)
            fixed = re.sub(r',\s*]', ']', fixed)
            return json.loads(fixed)
        except json.JSONDecodeError:
            pass

        # 策略4: 用 ast.literal_eval 处理 Python 字典格式
        try:
            return ast.literal_eval(text)
        except (ValueError, SyntaxError):
            pass

        # 策略5: 单引号替换后 ast 解析
        try:
            return ast.literal_eval(text.replace("'", '"'))
        except (ValueError, SyntaxError):
            pass

        # 策略6: 移除 // 和 /* */ 注释
        try:
            fixed = re.sub(r'//[^\n]*', '', text)
            fixed = re.sub(r'/\*.*?\*/', '', fixed, flags=re.DOTALL)
            fixed = re.sub(r',\s*}', '}', fixed)
            fixed = re.sub(r',\s*]', ']', fixed)
            return json.loads(fixed)
        except json.JSONDecodeError:
            pass

        # 策略7: 处理 {{ }} 双花括号（部分LLM习惯）
        try:
            fixed = text.strip()
            if fixed.startswith('{{') and fixed.endswith('}}'):
                fixed = fixed[1:-1]
            fixed = re.sub(r',\s*}', '}', fixed)
            fixed = re.sub(r',\s*]', ']', fixed)
            return json.loads(fixed)
        except json.JSONDecodeError:
            pass

        # 策略8: 处理裸键名（含点号、中文等，如 {action: '买入', target.price: 45}）
        try:
            fixed = re.sub(r'([{,])\s*(["\']?)([\w一-鿿.-]+)\2\s*:', r'\1"\3":', text)
            fixed = fixed.replace("'", '"')
            fixed = re.sub(r',\s*}', '}', fixed)
            fixed = re.sub(r',\s*]', ']', fixed)
            return json.loads(fixed)
        except (json.JSONDecodeError, ValueError):
            pass

        # 所有策略失败，记录原始文本并抛出错误
        logger.error(
            f"JSON解析全部策略失败，原始文本前200字符: {original_text[:200]}\n"
            f"清洗后文本前200字符: {text[:200]}"
        )
        return json.loads(text)

    def _get_default_decision(self) -> dict:
        """返回默认的投资决策"""
        return {
            'action': '持有',
            'target_price': None,
            'confidence': 0.5,
            'risk_score': 0.5,
            'reasoning': '输入数据无效，默认持有建议'
        }
