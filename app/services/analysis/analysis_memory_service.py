"""
多智能体分析记忆服务

职责：
1. 获取并聚合历史分析记忆
2. 保存本次分析的记忆摘要
3. 提供记忆相关的纯逻辑辅助函数
"""

from __future__ import annotations

import logging
import traceback
from datetime import timedelta
from typing import Any, Dict, List, Optional

from app.core.database import get_mongo_db, get_mongo_db_sync
from app.utils.timezone import now_utc_naive
from tradingagents.utils.market_cap_utils import build_daily_price_filter

logger = logging.getLogger(__name__)


class AnalysisMemoryService:
    @staticmethod
    def _truncate_text(value: Any, limit: int = 160) -> str:
        text = "" if value is None else str(value)
        return text if len(text) <= limit else text[:limit] + "..."

    def _log_memory_trace(
        self,
        stage: str,
        payload: Dict[str, Any],
    ) -> None:
        try:
            logger.info(f"🧠 [MemoryTrace] {stage}: {payload}")
        except Exception:
            logger.info(f"🧠 [MemoryTrace] {stage}: <unserializable payload>")

    def _with_legacy_flat_fields(self, memory_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        为历史兼容补齐顶层字段。

        现有消费方有两种口径：
        1. 新结构：previous_decision.action/confidence/reasoning
        2. 旧结构：previous_action/previous_confidence/previous_reasoning
        """
        previous_decision = memory_payload.get("previous_decision", {})
        if isinstance(previous_decision, dict):
            memory_payload["previous_action"] = previous_decision.get("action")
            memory_payload["previous_confidence"] = previous_decision.get("confidence")
            memory_payload["previous_reasoning"] = previous_decision.get("reasoning")
        return memory_payload

    def calculate_accuracy_weight(
        self,
        previous_action: str,
        alpha: float,
    ) -> float:
        if previous_action == "买入":
            if alpha > 5:
                return 1.0
            if alpha > 2:
                return 0.8
            if alpha > 0:
                return 0.6
            if alpha > -3:
                return 0.4
            if alpha > -5:
                return 0.2
            return 0.1

        if previous_action == "卖出":
            if alpha < -5:
                return 1.0
            if alpha < -2:
                return 0.8
            if alpha < 0:
                return 0.6
            if alpha < 3:
                return 0.4
            if alpha < 5:
                return 0.2
            return 0.1

        if previous_action == "持有":
            abs_alpha = abs(alpha)
            if abs_alpha <= 2:
                return 1.0
            if abs_alpha <= 5:
                return 0.8
            if abs_alpha <= 8:
                return 0.6
            return 0.4

        return 0.5

    def generate_aggregated_memory_summary(
        self,
        weighted_memories: List[Dict[str, Any]],
        primary_action: str,
        credibility_score: float,
    ) -> str:
        memory_count = len(weighted_memories)
        action_counts: Dict[str, int] = {}
        for memory in weighted_memories:
            action = memory["action"]
            action_counts[action] = action_counts.get(action, 0) + 1

        avg_alpha = sum(m["alpha"] for m in weighted_memories) / memory_count
        avg_return = sum(m["stock_return"] for m in weighted_memories) / memory_count

        summary_parts = [f"基于最近{memory_count}次分析的聚合记忆"]
        if memory_count == 1:
            summary_parts.append(f"上次分析判断为{primary_action}")
        else:
            action_summary = "、".join([f"{action}({count}次)" for action, count in action_counts.items()])
            summary_parts.append(f"历史判断分布：{action_summary}，主要倾向为{primary_action}")

        if avg_return > 0:
            summary_parts.append(f"实际平均涨幅{avg_return:.2f}%")
        else:
            summary_parts.append(f"实际平均跌幅{abs(avg_return):.2f}%")

        if avg_alpha > 2:
            summary_parts.append(f"超额收益{avg_alpha:.2f}%（跑赢大盘）")
        elif avg_alpha < -2:
            summary_parts.append(f"超额收益{avg_alpha:.2f}%（跑输大盘）")
        else:
            summary_parts.append(f"与大盘基本持平（Alpha={avg_alpha:.2f}%）")

        if credibility_score >= 0.6:
            summary_parts.append("历史判断准确性较高，可作为重要参考")
        elif credibility_score >= 0.3:
            summary_parts.append("历史判断准确性一般，建议谨慎参考")
        else:
            summary_parts.append("历史判断准确性较低，建议以当前数据为准")

        return "，".join(summary_parts)

    def build_memory_lesson_summary(
        self,
        previous_action: Optional[str],
        stock_return: Optional[float],
        alpha: Optional[float],
        credibility_score: Optional[float],
        correction_mode: bool = False,
        position_advice: Optional[Dict[str, Any]] = None,
    ) -> str:
        previous_action = previous_action or "未知"
        stock_return = stock_return if stock_return is not None else 0.0
        alpha = alpha if alpha is not None else 0.0
        credibility_score = credibility_score if credibility_score is not None else 0.0

        if correction_mode or credibility_score < 0.6:
            lesson = (
                f"上次{previous_action}判断验证偏弱（股价{stock_return:+.2f}%，Alpha {alpha:+.2f}%），"
                "本次应降低对旧结论的依赖，优先依据当前数据重新判断。"
            )
        else:
            lesson = (
                f"上次{previous_action}判断验证较强（股价{stock_return:+.2f}%，Alpha {alpha:+.2f}%），"
                "本次可优先检查原有逻辑是否仍在延续。"
            )

        if position_advice and isinstance(position_advice, dict):
            suggested_action = position_advice.get("suggested_action")
            if suggested_action:
                lesson += f" 仓位层面可重点关注“{suggested_action}”是否仍成立。"

        return lesson

    async def get_recent_memory(
        self,
        user_id: str,
        stock_symbol: str,
        time_horizon: Optional[str] = None,
        max_days: int = 30,
    ) -> Optional[Dict[str, Any]]:
        try:
            db = get_mongo_db_sync()

            now = now_utc_naive()
            cutoff_time = now - timedelta(days=max_days)
            query: Dict[str, Any] = {
                "user_id": user_id,
                "stock_symbol": stock_symbol,
                "status": "completed",
                "memory": {"$type": "object"},
                "created_at": {"$gte": cutoff_time},
                "$or": [
                    {"memory.previous_decision.action": {"$exists": True, "$nin": [None, ""]}},
                    {"memory.previous_action": {"$exists": True, "$nin": [None, "", "未知"]}},
                ],
            }
            if time_horizon:
                query["memory.time_horizon"] = time_horizon

            historical_reports = list(
                db.analysis_tasks.find(query, sort=[("created_at", -1)])
            )

            logger.info(
                f"🔍 [get_recent_memory] 查询条件: "
                f"user_id={user_id}, stock_symbol={stock_symbol}, time_horizon={time_horizon}"
            )
            logger.info(f"🔍 [get_recent_memory] 查询结果: 找到 {len(historical_reports)} 条记录")
            self._log_memory_trace(
                "query_result",
                {
                    "user_id": user_id,
                    "stock_symbol": stock_symbol,
                    "time_horizon": time_horizon,
                    "max_days": max_days,
                    "candidate_count": len(historical_reports),
                    "candidate_ids": [
                        str(report.get("analysis_id") or report.get("task_id") or "")
                        for report in historical_reports[:10]
                    ],
                },
            )

            if not historical_reports:
                logger.info(f"📝 未找到历史记忆: user_id={user_id}, stock_symbol={stock_symbol}, time_horizon={time_horizon}")
                return None

            weighted_memories = []
            total_weight = 0.0

            for report in historical_reports:
                memory = report.get("memory", {})
                analysis_time = report.get("created_at")
                if not analysis_time:
                    continue

                time_diff = (now - analysis_time).total_seconds() / 60
                if time_diff <= 60:
                    time_weight = 1.0
                elif time_diff <= 1440:
                    time_weight = 0.8
                elif time_diff <= 4320:
                    time_weight = 0.5
                elif time_diff <= 10080:
                    time_weight = 0.2
                elif time_diff <= 43200:
                    time_weight = 0.05
                else:
                    time_weight = 0.0

                if time_weight == 0:
                    self._log_memory_trace(
                        "skip_candidate",
                        {
                            "stock_symbol": stock_symbol,
                            "analysis_id": report.get("analysis_id"),
                            "reason": "time_weight_zero",
                            "time_diff_minutes": round(time_diff, 2),
                        },
                    )
                    continue

                previous_decision = memory.get("previous_decision", {})
                previous_action = previous_decision.get("action") if isinstance(previous_decision, dict) else None
                if not previous_action:
                    previous_action = memory.get("previous_action")
                previous_price = memory.get("previous_price")
                previous_trade_date = memory.get("previous_trade_date")

                accuracy_weight = 0.5
                alpha = 0.0
                stock_return = 0.0

                if not previous_action:
                    self._log_memory_trace(
                        "skip_candidate",
                        {
                            "stock_symbol": stock_symbol,
                            "analysis_id": report.get("analysis_id"),
                            "reason": "missing_previous_action",
                            "memory_keys": sorted(list(memory.keys()))[:20],
                        },
                    )
                    continue

                if previous_action and previous_price:
                    try:
                        end_doc = db.stock_daily_quotes.find_one(
                            {"symbol": stock_symbol, **build_daily_price_filter()},
                            {"close": 1, "trade_date": 1},
                            sort=[("trade_date", -1)],
                        )

                        if end_doc:
                            current_price = end_doc.get("close")
                            current_trade_date = end_doc.get("trade_date")

                            if current_price and previous_price > 0:
                                stock_return = ((current_price - previous_price) / previous_price) * 100
                                logger.info(
                                    f"📊 计算收益率: {previous_trade_date}({previous_price}元) → "
                                    f"{current_trade_date}({current_price}元) = {stock_return:.2f}%"
                                )

                                if current_trade_date != previous_trade_date:
                                    stock_info = db.stock_basic_info.find_one(
                                        {"code": stock_symbol},
                                        {"industry": 1},
                                    )
                                    industry = stock_info.get("industry") if stock_info else None

                                    from app.services.analysis.market_environment_service import MarketEnvironmentService

                                    market_service = MarketEnvironmentService()
                                    industry_return = None
                                    if industry:
                                        industry_return = market_service.get_industry_average_return_sync(
                                            db=db,
                                            industry=industry,
                                            start_date=previous_trade_date,
                                            end_date=current_trade_date,
                                        )

                                    market_data = market_service.get_market_index_data_sync(
                                        db=db,
                                        start_date=previous_trade_date,
                                        end_date=current_trade_date,
                                        market_type="a_shares",
                                    )
                                    market_return = market_data.get("change_pct") if market_data else None
                                    alpha = market_service.calculate_alpha(
                                        stock_return=stock_return,
                                        industry_return=industry_return,
                                        market_return=market_return,
                                    )
                                else:
                                    alpha = stock_return
                                    logger.info(f"📊 同一交易日（{previous_trade_date}），Alpha = 股票收益率 = {alpha:.2f}%")

                                accuracy_weight = self.calculate_accuracy_weight(
                                    previous_action=previous_action,
                                    alpha=alpha,
                                )
                    except Exception as e:
                        logger.warning(f"⚠️ 计算Alpha失败: {e}")

                combined_weight = time_weight * accuracy_weight
                weighted_memory = {
                    "analysis_id": report.get("analysis_id"),
                    "action": previous_action,
                    "confidence": (
                        previous_decision.get("confidence")
                        if isinstance(previous_decision, dict) and previous_decision.get("confidence") is not None
                        else memory.get("previous_confidence", 0.5)
                    ),
                    "time_diff_minutes": time_diff,
                    "time_weight": time_weight,
                    "accuracy_weight": accuracy_weight,
                    "combined_weight": combined_weight,
                    "alpha": alpha,
                    "stock_return": stock_return,
                    "analysis_date": analysis_time,
                }
                weighted_memories.append(weighted_memory)
                self._log_memory_trace(
                    "candidate_weighted",
                    {
                        "stock_symbol": stock_symbol,
                        "analysis_id": weighted_memory["analysis_id"],
                        "action": weighted_memory["action"],
                        "confidence": round(float(weighted_memory["confidence"] or 0), 4),
                        "time_diff_minutes": round(time_diff, 2),
                        "time_weight": round(time_weight, 4),
                        "accuracy_weight": round(accuracy_weight, 4),
                        "combined_weight": round(combined_weight, 4),
                        "alpha": round(alpha, 4),
                        "stock_return": round(stock_return, 4),
                    },
                )
                total_weight += combined_weight

            if not weighted_memories or total_weight == 0:
                logger.info("📝 所有历史记忆权重为0")
                self._log_memory_trace(
                    "aggregate_empty",
                    {
                        "stock_symbol": stock_symbol,
                        "weighted_count": len(weighted_memories),
                        "total_weight": round(total_weight, 4),
                    },
                )
                return None

            weighted_memories.sort(key=lambda x: x["combined_weight"], reverse=True)
            primary_memory = weighted_memories[0]
            weighted_confidence = sum(
                m["confidence"] * m["combined_weight"] for m in weighted_memories
            ) / total_weight
            credibility_score = sum(m["combined_weight"] for m in weighted_memories) / len(weighted_memories)

            aggregated_memory = self._with_legacy_flat_fields({
                "previous_decision": {
                    "action": primary_memory["action"],
                    "confidence": weighted_confidence,
                    "reasoning": f"基于{len(weighted_memories)}条历史分析的加权聚合",
                },
                "previous_date": primary_memory["analysis_date"],
                "time_diff_minutes": primary_memory["time_diff_minutes"],
                "time_weight": primary_memory["time_weight"],
                "accuracy_weight": primary_memory["accuracy_weight"],
                "credibility_score": credibility_score,
                "alpha": primary_memory["alpha"],
                "stock_return": primary_memory["stock_return"],
                "actual_performance": {
                    "price_change_pct": primary_memory["stock_return"],
                    "alpha": primary_memory["alpha"],
                    "industry_return": None,
                    "market_return": None,
                },
                "summary": self.generate_aggregated_memory_summary(
                    weighted_memories=weighted_memories,
                    primary_action=primary_memory["action"],
                    credibility_score=credibility_score,
                ),
                "lesson_summary": self.build_memory_lesson_summary(
                    previous_action=primary_memory["action"],
                    stock_return=primary_memory["stock_return"],
                    alpha=primary_memory["alpha"],
                    credibility_score=credibility_score,
                    correction_mode=credibility_score < 0.6,
                ),
                "memory_count": len(weighted_memories),
                "total_weight": total_weight,
            })

            logger.info(
                f"✅ 聚合历史记忆成功: 共{len(weighted_memories)}条, "
                f"主要判断={primary_memory['action']}, 可信度={credibility_score:.2f}"
            )
            self._log_memory_trace(
                "aggregate_result",
                {
                    "stock_symbol": stock_symbol,
                    "weighted_count": len(weighted_memories),
                    "total_weight": round(total_weight, 4),
                    "primary_action": primary_memory["action"],
                    "primary_analysis_id": primary_memory.get("analysis_id"),
                    "credibility_score": round(credibility_score, 4),
                    "weighted_confidence": round(weighted_confidence, 4),
                    "summary": self._truncate_text(aggregated_memory.get("summary")),
                    "candidate_order": [
                        {
                            "analysis_id": item.get("analysis_id"),
                            "action": item.get("action"),
                            "combined_weight": round(item.get("combined_weight", 0), 4),
                        }
                        for item in weighted_memories[:10]
                    ],
                },
            )
            return aggregated_memory
        except Exception as e:
            logger.error(f"❌ 获取历史记忆失败: {e}")
            logger.error(traceback.format_exc())
            return None

    async def save_memory_summary(
        self,
        analysis_id: str,
        decision: Dict[str, Any],
        memory_data: Optional[Dict[str, Any]] = None,
        research_depth: Optional[str] = None,
        previous_memory: Optional[Dict[str, Any]] = None,
        db_override=None,
    ) -> bool:
        try:
            logger.info(f"🧠 [记忆保存] 开始保存记忆: analysis_id={analysis_id}")
            db = db_override if db_override is not None else get_mongo_db()
            self._log_memory_trace(
                "save_start",
                {
                    "analysis_id": analysis_id,
                    "decision_action": decision.get("action") if isinstance(decision, dict) else None,
                    "decision_confidence": decision.get("confidence") if isinstance(decision, dict) else None,
                    "has_memory_data": bool(memory_data),
                    "has_previous_memory": bool(previous_memory),
                    "research_depth": research_depth,
                },
            )

            existing_record = await db.analysis_tasks.find_one({"analysis_id": analysis_id})
            if not existing_record:
                logger.error(f"❌ [记忆保存] 找不到分析记录: analysis_id={analysis_id}")
                return False

            stock_symbol = existing_record.get("stock_symbol")
            user_id = existing_record.get("user_id")

            has_history = False
            if stock_symbol and user_id:
                history_count = await db.analysis_tasks.count_documents(
                    {
                        "user_id": user_id,
                        "stock_symbol": stock_symbol,
                        "status": "completed",
                        "analysis_id": {"$ne": analysis_id},
                    }
                )
                has_history = history_count > 0
                logger.info(f"🔍 [记忆保存] 历史分析记录数: {history_count}, has_history={has_history}")

            if not has_history:
                current_price = None
                current_trade_date = None
                if stock_symbol:
                    latest_quote = await db.stock_daily_quotes.find_one(
                        {"symbol": stock_symbol, **build_daily_price_filter()},
                        {"close": 1, "trade_date": 1, "_id": 0},
                        sort=[("trade_date", -1)],
                    )
                    if latest_quote:
                        current_price = latest_quote.get("close")
                        current_trade_date = latest_quote.get("trade_date")

                memory_summary: Dict[str, Any] = self._with_legacy_flat_fields({
                    "previous_decision": {
                        "action": decision.get("action"),
                        "confidence": decision.get("confidence"),
                        "reasoning": decision.get("reasoning", "")[:500],
                    },
                    "previous_date": None,
                    "previous_price": current_price,
                    "previous_trade_date": current_trade_date,
                    "time_diff_minutes": 0,
                })
                if research_depth:
                    memory_summary["time_horizon"] = self.infer_time_horizon(research_depth)
                memory_summary["lesson_summary"] = self.build_memory_lesson_summary(
                    previous_action=memory_summary.get("previous_action"),
                    stock_return=0.0,
                    alpha=0.0,
                    credibility_score=1.0,
                )

                result = await db.analysis_tasks.update_one(
                    {"analysis_id": analysis_id},
                    {"$set": {"memory": memory_summary}},
                )
                self._log_memory_trace(
                    "save_first_analysis",
                    {
                        "analysis_id": analysis_id,
                        "stock_symbol": stock_symbol,
                        "matched": result.matched_count,
                        "modified": result.modified_count,
                        "memory_preview": {
                            "previous_action": memory_summary.get("previous_action"),
                            "previous_confidence": memory_summary.get("previous_confidence"),
                            "previous_price": memory_summary.get("previous_price"),
                            "time_horizon": memory_summary.get("time_horizon"),
                        },
                    },
                )
                return result.modified_count > 0

            previous_report = await db.analysis_tasks.find_one(
                {
                    "user_id": user_id,
                    "stock_symbol": stock_symbol,
                    "status": "completed",
                    "analysis_id": {"$ne": analysis_id},
                },
                {"created_at": 1, "_id": 0},
                sort=[("created_at", -1)],
            )

            previous_analysis_time = None
            time_diff_minutes = 0
            if previous_report and previous_report.get("created_at"):
                previous_analysis_time = previous_report["created_at"]
                current_time = existing_record.get("created_at")
                time_diff_minutes = round((current_time - previous_analysis_time).total_seconds() / 60, 1)

            current_price = None
            current_trade_date = None
            if stock_symbol:
                latest_quote = await db.stock_daily_quotes.find_one(
                    {"symbol": stock_symbol, **build_daily_price_filter()},
                    {"close": 1, "trade_date": 1, "_id": 0},
                    sort=[("trade_date", -1)],
                )
                if latest_quote:
                    current_price = latest_quote.get("close")
                    current_trade_date = latest_quote.get("trade_date")

            memory_summary = self._with_legacy_flat_fields({
                "previous_decision": {
                    "action": decision.get("action"),
                    "confidence": decision.get("confidence"),
                    "reasoning": decision.get("reasoning", "")[:500],
                },
                "previous_date": previous_analysis_time,
                "previous_price": current_price,
                "previous_trade_date": current_trade_date,
                "time_diff_minutes": time_diff_minutes,
            })

            if research_depth:
                memory_summary["time_horizon"] = self.infer_time_horizon(research_depth)
            elif memory_data and memory_data.get("time_horizon"):
                memory_summary["time_horizon"] = memory_data["time_horizon"]

            if memory_data:
                previous_decision = memory_data.get("previous_decision", {})
                previous_action_from_memory = previous_decision.get("action") if isinstance(previous_decision, dict) else None
                memory_summary.update(
                    {
                        "actual_performance": {
                            "price_change_pct": memory_data.get("stock_return", 0),
                            "alpha": memory_data.get("alpha", 0),
                            "industry_return": memory_data.get("industry_return"),
                            "market_return": memory_data.get("market_return"),
                        },
                        "date_range": memory_data.get("date_range"),
                        "accuracy_weight": memory_data.get("accuracy_weight"),
                        "time_weight": memory_data.get("time_weight"),
                        "credibility_score": memory_data.get("credibility_score"),
                        "time_diff_minutes": memory_data.get("time_diff_minutes", 0),
                        "market_environment": memory_data.get("market_environment"),
                        "summary": self.generate_detailed_memory_summary(
                            previous_action=previous_action_from_memory or "未知",
                            actual_performance=memory_data.get("alpha", 0),
                            stock_return=memory_data.get("stock_return", 0),
                            credibility_score=memory_data.get("credibility_score", 0),
                            time_diff_minutes=memory_data.get("time_diff_minutes", 0),
                            market_environment=memory_data.get("market_environment", "未知"),
                        ),
                        "correction_mode": memory_data.get("credibility_score", 1.0) < 0.6,
                    }
                )

            if previous_memory:
                prev_decision = previous_memory.get("previous_decision", {})
                prev_action = prev_decision.get("action") if isinstance(prev_decision, dict) else None
                memory_summary["position_advice"] = self.generate_position_advice(
                    previous_action=prev_action,
                    current_action=decision.get("action"),
                    credibility_score=previous_memory.get("credibility_score", 0),
                )

            memory_summary["lesson_summary"] = self.build_memory_lesson_summary(
                previous_action=memory_summary.get("previous_action"),
                stock_return=(memory_summary.get("actual_performance", {}) or {}).get("price_change_pct"),
                alpha=(memory_summary.get("actual_performance", {}) or {}).get("alpha"),
                credibility_score=memory_summary.get("credibility_score"),
                correction_mode=memory_summary.get("correction_mode", False),
                position_advice=memory_summary.get("position_advice"),
            )

            result = await db.analysis_tasks.update_one(
                {"analysis_id": analysis_id},
                {"$set": {"memory": memory_summary}},
            )
            self._log_memory_trace(
                "save_completed",
                {
                    "analysis_id": analysis_id,
                    "stock_symbol": stock_symbol,
                    "matched": result.matched_count,
                    "modified": result.modified_count,
                    "memory_preview": {
                        "previous_action": memory_summary.get("previous_action"),
                        "previous_confidence": memory_summary.get("previous_confidence"),
                        "credibility_score": memory_summary.get("credibility_score"),
                        "time_weight": memory_summary.get("time_weight"),
                        "accuracy_weight": memory_summary.get("accuracy_weight"),
                        "position_advice": (
                            memory_summary.get("position_advice", {}) or {}
                        ).get("suggested_action"),
                        "summary": self._truncate_text(memory_summary.get("summary")),
                    },
                },
            )
            return result.modified_count > 0
        except Exception as e:
            logger.error(f"❌ [记忆保存] 保存记忆摘要失败: analysis_id={analysis_id} - {e}")
            logger.error(traceback.format_exc())
            return False

    def infer_time_horizon(self, research_depth: str = None) -> str:
        return "medium"

    def generate_detailed_memory_summary(
        self,
        previous_action: str,
        actual_performance: float,
        stock_return: float,
        credibility_score: float,
        time_diff_minutes: float,
        market_environment: str,
    ) -> str:
        actual_performance = actual_performance if actual_performance is not None else 0.0
        stock_return = stock_return if stock_return is not None else 0.0
        credibility_score = credibility_score if credibility_score is not None else 0.0
        time_diff_minutes = time_diff_minutes if time_diff_minutes is not None else 0.0

        if previous_action == "买入" and actual_performance > 0:
            accuracy = "准确"
        elif previous_action == "卖出" and actual_performance < 0:
            accuracy = "准确"
        elif previous_action in ["持有", "观望"]:
            accuracy = "中性"
        else:
            accuracy = "不准确"

        if time_diff_minutes < 60:
            time_desc = f"{int(time_diff_minutes)}分钟"
        elif time_diff_minutes < 1440:
            time_desc = f"{int(time_diff_minutes / 60)}小时"
        else:
            time_desc = f"{int(time_diff_minutes / 1440)}天"

        summary_parts = [
            f"上次分析判断为【{previous_action}】，",
            f"经过{time_desc}后，",
            f"股票实际收益为{stock_return:+.2f}%，",
            f"超额收益(Alpha)为{actual_performance:+.2f}%，",
            f"判断{accuracy}。",
        ]

        if market_environment and market_environment != "未知":
            summary_parts.append(f"当时市场环境：{market_environment}。")

        if credibility_score >= 0.8:
            summary_parts.append("历史判断可信度高，可作为重要参考。")
        elif credibility_score >= 0.6:
            summary_parts.append("历史判断可信度中等，可适度参考。")
        else:
            summary_parts.append("历史判断可信度较低，建议以当前数据为准。")

        return "".join(summary_parts)

    def generate_position_advice(
        self,
        previous_action: Optional[str],
        current_action: str,
        credibility_score: float,
    ) -> Dict[str, Any]:
        if not previous_action:
            if current_action == "买入":
                return {"current_position": "空仓", "suggested_action": "建仓", "reasoning": "首次买入信号，建议建仓"}
            return {"current_position": "空仓", "suggested_action": "观望", "reasoning": "暂无买入信号，继续观望"}

        if previous_action == "买入" and credibility_score >= 0.6:
            current_position = "持有"
        elif previous_action == "卖出" and credibility_score >= 0.6:
            current_position = "空仓"
        else:
            current_position = "未知"

        if current_position == "持有":
            if current_action == "买入":
                return {"current_position": "持有", "suggested_action": "加仓", "reasoning": "趋势持续向好，建议加仓"}
            if current_action == "卖出":
                return {"current_position": "持有", "suggested_action": "减仓", "reasoning": "风险增加，建议减仓"}
            return {"current_position": "持有", "suggested_action": "持有", "reasoning": "维持现状，继续持有"}

        if current_position == "空仓":
            if current_action == "买入":
                return {"current_position": "空仓", "suggested_action": "建仓", "reasoning": "出现买入信号，建议建仓"}
            return {"current_position": "空仓", "suggested_action": "观望", "reasoning": "继续观望，等待机会"}

        return {"current_position": "未知", "suggested_action": "根据当前判断操作", "reasoning": f"当前判断: {current_action}"}

    def calculate_memory_credibility(
        self,
        accuracy_score: float,
        time_weight: float,
    ) -> float:
        return accuracy_score * time_weight

    def build_memory_enhanced_prompt(
        self,
        base_prompt: str,
        memory: Optional[Dict[str, Any]],
    ) -> str:
        if not memory:
            return base_prompt

        try:
            previous_action = memory.get("previous_action", "未知")
            previous_confidence = memory.get("previous_confidence", 0)
            previous_reasoning = memory.get("previous_reasoning", "")
            time_weight = memory.get("time_weight", 0)
            credibility_score = memory.get("credibility_score", 0)
            minutes_since = memory.get("time_diff_minutes", 0)

            memory_context = f"""
## 📝 历史分析记忆

**上次分析时间**: {minutes_since:.1f}分钟前
**上次操作建议**: {previous_action}
**上次置信度**: {previous_confidence:.2f}
**上次推理摘要**: {previous_reasoning[:200]}...

**记忆可信度评分**: {credibility_score:.2f}
**时间权重**: {time_weight:.2f}
"""

            if credibility_score >= 0.6:
                memory_context += """
**💡 分析指导**: 历史判断较可靠，应作为重要参考。请结合当前数据，判断趋势是否延续。
"""
            elif credibility_score >= 0.3:
                memory_context += """
**💡 分析指导**: 历史判断可信度一般，仅作参考。请更多依据当前数据进行独立判断。
"""
            else:
                memory_context += """
**❌ 纠偏模式**: 历史判断不准确，不应盲目参考。请完全依据当前数据重新分析，避免重复错误。
"""

            market_env = memory.get("market_environment")
            if market_env:
                alpha = market_env.get("alpha")
                if alpha is not None:
                    memory_context += f"""
**市场环境因子**:
- Alpha（超额收益）: {alpha:.2f}%
- 大盘涨跌: {market_env.get('market_change', 0):.2f}%
- 行业涨跌: {market_env.get('industry_change', 0):.2f}%
"""

            time_horizon = memory.get("time_horizon")
            if time_horizon:
                memory_context += f"\n**时间周期**: {time_horizon}\n"

            position_advice = memory.get("position_advice")
            if position_advice:
                memory_context += f"**上次仓位建议**: {position_advice}\n"

            return memory_context + "\n---\n\n" + base_prompt
        except Exception as e:
            logger.error(f"❌ 构建记忆增强Prompt失败: {e}")
            logger.error(traceback.format_exc())
            return base_prompt
