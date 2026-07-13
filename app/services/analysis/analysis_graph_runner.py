"""
多智能体 graph 执行器

职责：
1. 封装 TradingAgentsGraph 初始化与执行
2. 挂接 graph 进度回调与模拟进度
3. 统一返回 state / decision
"""

from __future__ import annotations

import asyncio
import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Tuple

from app.utils.timezone import now_utc_naive

logger = logging.getLogger(__name__)


@dataclass
class GraphRunContext:
    task_id: str
    ticker: str
    trade_date: str
    company_display_name: str = ""
    memory: Optional[Dict[str, Any]] = None
    technical_conclusion: Optional[Dict[str, Any]] = None


class AnalysisGraphRunner:
    def __init__(
        self,
        graph_factory: Callable[[Dict[str, Any]], Any],
        progress_tracker: Any = None,
        update_progress_async: Optional[Callable[[str, int, str], Any]] = None,
        memory_manager: Any = None,
    ):
        self.graph_factory = graph_factory
        self.progress_tracker = progress_tracker
        self.update_progress_async = update_progress_async
        self.memory_manager = memory_manager
        self._progress_config: Dict[str, Any] = {}

    def create_graph(self, config: Dict[str, Any]) -> Any:
        return self.graph_factory(config)

    def run(
        self,
        config: Dict[str, Any],
        run_context: GraphRunContext,
        selected_analysts: Optional[list[str]] = None,
    ) -> Tuple[Any, Any]:
        trading_graph = self.create_graph(config)
        logger.info(
            f"🚀 [GraphRunner] 准备执行 graph: ticker={run_context.ticker}, "
            f"trade_date={run_context.trade_date}, task_id={run_context.task_id}"
        )

        self._progress_config = config or {}
        self._start_progress_simulation(selected_analysts or [])
        progress_callback = self._build_graph_progress_callback(run_context.task_id)

        state, decision = trading_graph.propagate(
            run_context.ticker,
            run_context.trade_date,
            progress_callback=progress_callback,
            task_id=run_context.task_id,
            company_display_name=run_context.company_display_name,
            memory=run_context.memory,
            technical_conclusion=run_context.technical_conclusion,
        )

        logger.info("✅ [GraphRunner] trading_graph.propagate 执行完成")
        return state, decision

    def _start_progress_simulation(self, analysts: list[str]) -> None:
        if not self.progress_tracker:
            return

        def simulate_progress():
            try:
                debate_rounds = max(int(self._progress_config.get("max_debate_rounds", 1) or 1), 1)
                risk_rounds = max(int(self._progress_config.get("max_risk_discuss_rounds", 1) or 1), 1)

                for analyst in analysts:
                    time.sleep(15)
                    if analyst == "market":
                        self.progress_tracker.update_progress("📊 市场分析师正在分析")
                    elif analyst == "fundamentals":
                        self.progress_tracker.update_progress("💼 基本面分析师正在分析")
                    elif analyst == "news":
                        self.progress_tracker.update_progress("📰 新闻分析师正在分析")
                    elif analyst == "social":
                        self.progress_tracker.update_progress("💬 社交媒体分析师正在分析")

                time.sleep(10)
                self.progress_tracker.update_progress("🐂 看涨研究员构建论据")
                time.sleep(8)
                self.progress_tracker.update_progress("🐻 看跌研究员识别风险")

                for round_num in range(debate_rounds):
                    time.sleep(12)
                    self.progress_tracker.update_progress(f"🎯 研究辩论 第{round_num+1}轮")

                time.sleep(8)
                self.progress_tracker.update_progress("👔 研究经理形成共识")
                time.sleep(10)
                self.progress_tracker.update_progress("💼 交易员制定策略")
                for _ in range(risk_rounds):
                    time.sleep(8)
                    self.progress_tracker.update_progress("🔥 激进风险评估")
                    time.sleep(6)
                    self.progress_tracker.update_progress("🛡️ 保守风险评估")
                    time.sleep(6)
                    self.progress_tracker.update_progress("⚖️ 中性风险评估")
                time.sleep(8)
                self.progress_tracker.update_progress("🎯 风险经理制定策略")
                time.sleep(5)
                self.progress_tracker.update_progress("📡 信号处理")
            except Exception as e:
                logger.warning(f"⚠️ [GraphRunner] 进度模拟失败: {e}")

        threading.Thread(target=simulate_progress, daemon=True).start()

    def _build_graph_progress_callback(self, task_id: str) -> Callable[[str], None]:
        node_progress_map = {
            "📊 市场分析师": 27.5,
            "💼 基本面分析师": 45,
            "📰 新闻分析师": 27.5,
            "💬 社交媒体分析师": 27.5,
            "🐂 看涨研究员": 51.25,
            "🐻 看跌研究员": 57.5,
            "👔 研究经理": 70,
            "💼 交易员决策": 78,
            "🔥 激进风险评估": 81.75,
            "🛡️ 保守风险评估": 85.5,
            "⚖️ 中性风险评估": 89.25,
            "🎯 风险经理": 93,
            "📊 生成报告": 97,
        }

        def graph_progress_callback(message: str):
            try:
                logger.info(f"🎯🎯🎯 [Graph进度回调被调用] message={message}")
                if not self.progress_tracker:
                    logger.warning("⚠️ progress_tracker 为 None，无法更新进度")
                    return

                progress_pct = node_progress_map.get(message)
                if progress_pct is None:
                    logger.warning(f"⚠️ [Graph进度] 未知节点: {message}，仅更新消息")
                    self.progress_tracker.update_progress({"last_message": message})
                    return

                current_progress = self.progress_tracker.progress_data.get("progress_percentage", 0)
                if int(progress_pct) <= current_progress:
                    self.progress_tracker.update_progress({"last_message": message})
                    logger.info(
                        f"📊 [Graph进度] 进度未变化({current_progress}% >= {int(progress_pct)}%)，仅更新消息: {message}"
                    )
                    return

                self.progress_tracker.update_progress(
                    {"progress_percentage": int(progress_pct), "last_message": message}
                )
                logger.info(f"📊 [Graph进度] 进度已更新: {current_progress}% → {int(progress_pct)}% - {message}")
                self._sync_progress(task_id=task_id, progress=int(progress_pct), message=message)
            except Exception as e:
                logger.error(f"❌ Graph进度回调失败: {e}", exc_info=True)

        return graph_progress_callback

    def _sync_progress(self, task_id: str, progress: int, message: str) -> None:
        try:
            try:
                loop = asyncio.get_running_loop()
                if self.update_progress_async:
                    loop.create_task(self.update_progress_async(task_id, progress, message))
                    logger.debug(f"✅ [GraphRunner] 已提交异步更新任务: {progress}%")
                    return
            except RuntimeError:
                pass

            from app.core.database import get_mongo_db_sync

            sync_db = get_mongo_db_sync()
            sync_db.analysis_tasks.update_one(
                {"task_id": task_id},
                {
                    "$set": {
                        "progress": progress,
                        "current_step": message,
                        "message": message,
                        "updated_at": now_utc_naive(),
                    }
                },
            )

            if self.memory_manager:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    from app.services.system.cache.memory_state_manager import TaskStatus

                    loop.run_until_complete(
                        self.memory_manager.update_task_status(
                            task_id=task_id,
                            status=TaskStatus.RUNNING,
                            progress=progress,
                            message=message,
                            current_step=message,
                        )
                    )
                finally:
                    loop.close()

            logger.debug(f"✅ [GraphRunner] 已同步更新内存和MongoDB: {progress}%")
        except Exception as sync_err:
            logger.warning(f"⚠️ [GraphRunner] 同步更新失败: {sync_err}")
