"""
多智能体分析输入上下文构建器

职责：
1. 将 graph 启动前输入拆分为可组合 provider
2. 统一生成 graph 入参与附加上下文
3. 为后续扩展 technical/news/fundamental/sentiment 等输入预留插槽
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Protocol

logger = logging.getLogger(__name__)


@dataclass
class InputContextPayload:
    graph_inputs: Dict[str, Any] = field(default_factory=dict)
    extra_context: Dict[str, Any] = field(default_factory=dict)
    trace: List[str] = field(default_factory=list)

    def merge(self, other: "InputContextPayload") -> None:
        self.graph_inputs.update(other.graph_inputs)
        self.extra_context.update(other.extra_context)
        self.trace.extend(other.trace)


class InputContextProvider(Protocol):
    name: str

    def build(self) -> InputContextPayload:
        ...


class AnalysisInputContextBuilder:
    def __init__(self, providers: List[InputContextProvider]):
        self.providers = providers

    def build(self) -> InputContextPayload:
        payload = InputContextPayload()
        for provider in self.providers:
            part = provider.build()
            payload.merge(part)
            logger.info(
                f"🧩 [InputContext] provider={provider.name}, "
                f"graph_keys={sorted(list(part.graph_inputs.keys()))}, "
                f"extra_keys={sorted(list(part.extra_context.keys()))}"
            )
        logger.info(
            f"🧩 [InputContext] assembled graph_keys={sorted(list(payload.graph_inputs.keys()))}, "
            f"extra_keys={sorted(list(payload.extra_context.keys()))}"
        )
        return payload


class BaseGraphInputProvider:
    name = "base_graph_input"

    def __init__(self, stock_code: str, analysis_date: str):
        self.stock_code = stock_code
        self.analysis_date = analysis_date

    def build(self) -> InputContextPayload:
        return InputContextPayload(
            graph_inputs={
                "ticker": self.stock_code,
                "trade_date": self.analysis_date,
            },
            extra_context={
                "ticker": self.stock_code,
                "analysis_date": self.analysis_date,
            },
            trace=[self.name],
        )


class MarketContextProvider:
    name = "market_context"

    def __init__(self, market_type: str, market_display_name: Optional[str] = None):
        self.market_type = market_type
        self.market_display_name = market_display_name or market_type

    def build(self) -> InputContextPayload:
        return InputContextPayload(
            extra_context={
                "market_type": self.market_type,
                "market_display_name": self.market_display_name,
            },
            trace=[self.name],
        )


class DateRangeContextProvider:
    name = "date_range_context"

    def __init__(self, analysis_date: str, data_start_date: str, data_end_date: str):
        self.analysis_date = analysis_date
        self.data_start_date = data_start_date
        self.data_end_date = data_end_date

    def build(self) -> InputContextPayload:
        return InputContextPayload(
            extra_context={
                "analysis_date": self.analysis_date,
                "data_start_date": self.data_start_date,
                "data_end_date": self.data_end_date,
            },
            trace=[self.name],
        )


class CompanyDisplayNameProvider:
    name = "company_display_name"

    def __init__(
        self,
        task_id: str,
        stock_code: str,
        market_type: str,
        resolve_stock_name: Callable[[Optional[str], Optional[str]], str],
    ):
        self.task_id = task_id
        self.stock_code = stock_code
        self.market_type = market_type
        self.resolve_stock_name = resolve_stock_name

    def build(self) -> InputContextPayload:
        resolved_name = ""
        try:
            from app.core.database import get_mongo_db_sync

            db = get_mongo_db_sync()
            doc = db.analysis_tasks.find_one({"task_id": self.task_id}, {"stock_name": 1})
            cand = str((doc or {}).get("stock_name") or "").strip()
            if cand:
                resolved_name = cand
        except Exception as e:
            logger.debug(f"🧩 [InputContext] 获取任务stock_name失败，将尝试其它方式: {e}")

        if not resolved_name:
            try:
                resolved_name = self.resolve_stock_name(self.stock_code, self.market_type)
            except Exception as e:
                logger.warning(f"⚠️ [InputContext] 解析股票名称失败: {e}")
                resolved_name = ""

        return InputContextPayload(
            graph_inputs={"company_display_name": resolved_name},
            extra_context={"company_display_name": resolved_name},
            trace=[self.name],
        )


class HistoricalMemoryProvider:
    name = "historical_memory"

    def __init__(
        self,
        user_id: str,
        stock_code: str,
        get_recent_memory: Callable[..., Any],
        time_horizon: Optional[str] = None,
    ):
        self.user_id = user_id
        self.stock_code = stock_code
        self.get_recent_memory = get_recent_memory
        self.time_horizon = time_horizon

    def build(self) -> InputContextPayload:
        memory = None
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                memory = loop.run_until_complete(
                    self.get_recent_memory(
                        user_id=self.user_id,
                        stock_symbol=self.stock_code,
                        time_horizon=self.time_horizon,
                    )
                )
            finally:
                loop.close()

            if memory:
                previous_decision = memory.get("previous_decision", {}) if isinstance(memory.get("previous_decision"), dict) else {}
                logger.info(
                    f"🧠 [InputContext] 获取历史记忆成功: "
                    f"action={memory.get('previous_action') or previous_decision.get('action')}, "
                    f"credibility={memory.get('credibility_score')}"
                )
            else:
                logger.info("ℹ️ [InputContext] 未找到历史记忆")
        except Exception as e:
            logger.warning(f"⚠️ [InputContext] 获取历史记忆失败: {e}")
            memory = None

        return InputContextPayload(
            graph_inputs={"memory": memory},
            extra_context={"memory": memory},
            trace=[self.name],
        )


class TechnicalConclusionProvider:
    name = "technical_conclusion"

    def __init__(
        self,
        stock_code: str,
        market_type: str,
        analysis_date: str,
        get_technical_conclusion: Callable[..., Any],
    ):
        self.stock_code = stock_code
        self.market_type = market_type
        self.analysis_date = analysis_date
        self.get_technical_conclusion = get_technical_conclusion

    def build(self) -> InputContextPayload:
        technical_conclusion = None
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                technical_conclusion = loop.run_until_complete(
                    self.get_technical_conclusion(
                        stock_code=self.stock_code,
                        market_type=self.market_type,
                        analysis_date=self.analysis_date,
                    )
                )
            finally:
                loop.close()

            if technical_conclusion:
                logger.info(
                    "📐 [InputContext] 获取高级技术结论成功: "
                    f"score={technical_conclusion.get('technical_score')}, "
                    f"bias={technical_conclusion.get('technical_bias')}, "
                    f"signals={len(technical_conclusion.get('key_signals') or [])}"
                )
            else:
                logger.info("ℹ️ [InputContext] 未生成高级技术结论")
        except Exception as e:
            logger.warning(f"⚠️ [InputContext] 获取高级技术结论失败: {e}")
            technical_conclusion = None

        return InputContextPayload(
            graph_inputs={"technical_conclusion": technical_conclusion},
            extra_context={"technical_conclusion": technical_conclusion},
            trace=[self.name],
        )


class StaticExtraContextProvider:
    name = "static_extra_context"

    def __init__(self, name: str, payload: Optional[Dict[str, Any]] = None):
        self.name = name
        self.payload = payload or {}

    def build(self) -> InputContextPayload:
        return InputContextPayload(
            extra_context=self.payload,
            trace=[self.name],
        )
