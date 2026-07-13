"""
分析结果保存服务
负责本地报告落盘、MongoDB 持久化与记忆摘要保存
"""

import json
import logging
import os
import re
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Optional

from app.core.database import get_mongo_db
from app.services.analysis.analysis_result_extractor import extract_reports_from_state
from app.utils.timezone import now_utc_naive

logger = logging.getLogger("app.services.analysis.analysis_result_persistence")


def _fix_company_name_in_markdown(content: str, stock_name: str, stock_symbol: str) -> str:
    """修复报告正文中的公司名称占位问题（例如：公司名称：股票代码000001）"""
    if not content or not stock_name:
        return content

    normalized_symbol = str(stock_symbol or "").strip()
    normalized_name = str(stock_name or "").strip()
    if not normalized_name:
        return content
    if normalized_symbol and normalized_name == normalized_symbol:
        return content

    placeholder_re = re.compile(r"(股票代码\s*\w+|股票\s*\w+|数字货币\s*\w+|\b\w+\b)")

    def repl(match: re.Match) -> str:
        prefix = match.group(1)
        value = (match.group(2) or "").strip()
        if not value:
            return f"{prefix}{normalized_name}"
        if normalized_name in value:
            return f"{prefix}{value}"
        if ("股票代码" in value) or ("数字货币" in value):
            return f"{prefix}{normalized_name}"
        if normalized_symbol and normalized_symbol in value:
            return f"{prefix}{normalized_name}"
        if placeholder_re.search(value) and len(value) <= 20:
            return f"{prefix}{normalized_name}"
        return f"{prefix}{value}"

    return re.sub(r"^([\t ]*[-*]?\s*公司名称[：:]\s*)(.+)$", repl, str(content), flags=re.MULTILINE)


class AnalysisResultPersistenceService:
    """结果持久化服务"""

    def __init__(
        self,
        resolve_stock_name: Callable[[Optional[str], Optional[str]], str],
        save_memory_summary: Callable[..., Awaitable[bool]],
    ):
        self._resolve_stock_name = resolve_stock_name
        self._save_memory_summary = save_memory_summary

    async def save_analysis_results_complete(self, task_id: str, result: Dict[str, Any]):
        """完整保存分析结果，保持现有业务语义不变"""
        try:
            logger.info(f"🔍 [保存结果] result的键: {list(result.keys())}")
            logger.info(f"🔍 [保存结果] result中有previous_memory: {bool(result.get('previous_memory'))}")
            if result.get("previous_memory"):
                logger.info(f"🔍 [保存结果] previous_memory内容: {result['previous_memory']}")
            logger.info(f"🔍 [调试] result中的所有键: {list(result.keys())}")
            logger.info(f"🔍 [调试] stock_code: {result.get('stock_code', 'NOT_FOUND')}")
            logger.info(f"🔍 [调试] stock_symbol: {result.get('stock_symbol', 'NOT_FOUND')}")

            stock_symbol = result.get("stock_symbol") or result.get("stock_code", "UNKNOWN")
            logger.info(f"💾 开始完整保存分析结果: {stock_symbol}")

            logger.info("📁 [本地保存] 开始保存分模块报告到本地目录")
            local_files = await self._save_modular_reports_to_data_dir(result, stock_symbol)
            if local_files:
                logger.info(f"✅ [本地保存] 已保存 {len(local_files)} 个本地报告文件")
                for module, path in local_files.items():
                    logger.info(f"  - {module}: {path}")
            else:
                logger.warning("⚠️ [本地保存] 本地报告文件保存失败")

            logger.info("🗄️ [数据库保存] 开始保存分析报告到数据库")
            await self._save_analysis_result_web_style(task_id, result)
            logger.info("✅ [数据库保存] 分析报告已成功保存到数据库")

            if local_files:
                logger.info("✅ 分析报告已保存到数据库和本地文件")
            else:
                logger.warning("⚠️ 数据库保存成功，但本地文件保存失败")

        except Exception as save_error:
            logger.error(f"❌ [完整保存] 保存分析报告时发生错误: {save_error}")
            try:
                await self._save_analysis_result_web_style(task_id, result)
                logger.info(f"💾 降级保存成功 (仅数据库): {task_id}")
            except Exception as fallback_error:
                logger.error(f"❌ 降级保存也失败: {task_id} - {fallback_error}")

    async def _save_analysis_result_web_style(self, task_id: str, result: Dict[str, Any]):
        """保存分析结果到 analysis_tasks 集合"""
        db = get_mongo_db()
        try:
            user_id = None
            existing_created_at = None
            existing_started_at = None
            existing_stock_name = None
            existing_market_type = None
            existing_parameters = None
            existing_entitlement_snapshot = None
            try:
                task_doc = await db.analysis_tasks.find_one(
                    {"task_id": task_id},
                    {
                        "user_id": 1,
                        "created_at": 1,
                        "started_at": 1,
                        "stock_name": 1,
                        "market_type": 1,
                        "parameters": 1,
                        "entitlement_snapshot": 1,
                    },
                )
                if task_doc:
                    user_id = task_doc.get("user_id")
                    existing_created_at = task_doc.get("created_at")
                    existing_started_at = task_doc.get("started_at")
                    existing_stock_name = task_doc.get("stock_name")
                    existing_market_type = task_doc.get("market_type")
                    existing_parameters = task_doc.get("parameters")
                    existing_entitlement_snapshot = task_doc.get("entitlement_snapshot")
            except Exception:
                user_id = None

            timestamp = now_utc_naive()
            stock_symbol = result.get("stock_symbol") or result.get("stock_code", "UNKNOWN")
            analysis_id = f"{stock_symbol}_{timestamp.strftime('%Y%m%d_%H%M%S')}"

            reports = {}
            if "state" in result:
                reports = extract_reports_from_state(
                    state=result["state"],
                    fallback_payload=result.get("detailed_analysis") if isinstance(result.get("detailed_analysis"), dict) else None,
                    strict=False,
                )

            from tradingagents.utils.stock_utils import StockUtils

            market_info = StockUtils.get_market_info(stock_symbol)
            market_type_map = {
                "china_a": "A股",
                "hong_kong": "港股",
                "us": "美股",
                "crypto": "数字货币",
                "unknown": "未知",
            }
            market_id_map = {
                "china_a": "a_shares",
                "hong_kong": "hk_stocks",
                "us": "us_stocks",
                "crypto": "crypto",
            }
            market_key = market_info.get("market", "unknown")
            market_type = market_type_map.get(market_key, "未知")
            market_id = market_id_map.get(market_key)
            logger.info(f"📊 推断市场类型: {stock_symbol} -> {market_type}")

            stock_name = (
                str(result.get("stock_name") or "").strip()
                or str(existing_stock_name or "").strip()
                or self._resolve_stock_name(stock_symbol, market_id)
            )
            logger.info(f"📊 获取股票名称: {stock_symbol} -> {stock_name}")

            try:
                for key, value in list(reports.items()):
                    if isinstance(value, str) and value.strip():
                        reports[key] = _fix_company_name_in_markdown(value, stock_name, stock_symbol)
            except Exception as e:
                logger.warning(f"⚠️ 修复报告公司名称失败: {stock_symbol} - {e}")

            result_payload = {
                "analysis_id": analysis_id,
                "stock_symbol": stock_symbol,
                "stock_code": result.get("stock_code", stock_symbol),
                "stock_name": stock_name,
                "analysis_type": result.get("analysis_type", "multi_agent"),
                "analysis_date": result.get("analysis_date") or timestamp.strftime("%Y-%m-%d"),
                "summary": result.get("summary", ""),
                "recommendation": result.get("recommendation", ""),
                "confidence_score": result.get("confidence_score", 0.0),
                "risk_level": str(result.get("risk_level", "中等")),
                "key_points": result.get("key_points", []),
                "detailed_analysis": result.get("detailed_analysis", {}),
                "execution_time": result.get("execution_time", 0),
                "tokens_used": result.get("tokens_used", 0),
                "reports": reports,
                "decision": result.get("decision", {}),
                "analysts": result.get("analysts", []),
                "research_depth": result.get("research_depth", 1),
            }

            document = {
                "analysis_id": analysis_id,
                "user_id": user_id,
                "stock_symbol": stock_symbol,
                "stock_code": result.get("stock_code", stock_symbol),
                "stock_name": stock_name,
                "symbol": stock_symbol,
                "market_type": result.get("market_type") or existing_market_type or market_type,
                "analysis_type": result.get("analysis_type", "multi_agent"),
                "model_info": result.get("model_info", "Unknown"),
                "analysis_date": result_payload["analysis_date"],
                "timestamp": timestamp,
                "status": "completed",
                "source": "api",
                "summary": result.get("summary", ""),
                "analysts": result.get("analysts", []),
                "research_depth": result.get("research_depth", 1),
                "reports": reports,
                "decision": result.get("decision", {}),
                "created_at": existing_created_at or timestamp,
                "started_at": existing_started_at,
                "completed_at": timestamp,
                "updated_at": timestamp,
                "task_id": task_id,
                "parameters": result.get("parameters") or existing_parameters or {},
                "entitlement_snapshot": existing_entitlement_snapshot,
                "recommendation": result.get("recommendation", ""),
                "confidence_score": result.get("confidence_score", 0.0),
                "risk_level": str(result.get("risk_level", "中等")),
                "key_points": result.get("key_points", []),
                "execution_time": result.get("execution_time", 0),
                "tokens_used": result.get("tokens_used", 0),
                "performance_metrics": result.get("performance_metrics", {}),
                "memory": result.get("memory"),
                "result": result_payload,
            }

            update_result = await db.analysis_tasks.update_one(
                {"task_id": task_id},
                {"$set": document},
            )
            if update_result.matched_count <= 0:
                logger.error(f"❌ 未找到可更新的任务文档: {task_id}")
                return

            logger.info(f"✅ 分析报告已保存到MongoDB analysis_tasks: {analysis_id}")
            logger.info(f"💾 分析结果已保存 (web风格): {task_id}")
            await self._save_memory_summary_for_result(analysis_id, result)

        except Exception as e:
            logger.error(f"❌ 保存分析结果失败: {task_id} - {e}")
            try:
                simple_result = {
                    "task_id": task_id,
                    "success": result.get("success", True),
                    "error": str(e),
                    "completed_at": now_utc_naive().isoformat(),
                }
                await db.analysis_tasks.update_one(
                    {"task_id": task_id},
                    {"$set": {"result": simple_result}},
                )
                logger.info(f"💾 使用简化结果保存: {task_id}")
            except Exception as fallback_error:
                logger.error(f"❌ 简化保存也失败: {task_id} - {fallback_error}")

    async def _save_memory_summary_for_result(self, analysis_id: str, result: Dict[str, Any]):
        """保存记忆摘要，不影响主链路"""
        try:
            logger.info(f"🧠 [记忆系统] 开始保存记忆摘要: analysis_id={analysis_id}")

            decision_data = result.get("decision", {})
            research_depth = result.get("research_depth")
            memory_from_result = result.get("previous_memory")

            logger.info(f"🔍 [记忆系统] decision_data存在: {bool(decision_data)}")
            if decision_data:
                logger.info(f"🔍 [记忆系统] decision_data.action: {decision_data.get('action')}")
                logger.info(f"🔍 [记忆系统] decision_data.confidence: {decision_data.get('confidence')}")
            logger.info(f"🔍 [记忆系统] research_depth: {research_depth}")
            logger.info(f"🔍 [记忆系统] memory_from_result存在: {bool(memory_from_result)}")

            success = await self._save_memory_summary(
                analysis_id=analysis_id,
                decision=decision_data,
                memory_data=memory_from_result,
                research_depth=research_depth,
                previous_memory=memory_from_result,
            )

            if success:
                logger.info("✅ [记忆系统] 记忆摘要保存成功")
            else:
                logger.warning("⚠️ [记忆系统] 记忆摘要保存失败（返回False）")
        except Exception as e:
            logger.warning(f"⚠️ [记忆系统] 保存记忆摘要失败: {e}")
            logger.error(traceback.format_exc())

    async def _save_modular_reports_to_data_dir(self, result: Dict[str, Any], stock_symbol: str) -> Dict[str, str]:
        """保存分模块报告到 data 目录"""
        try:
            project_root = Path(__file__).parent.parent.parent

            results_dir_env = os.getenv("TRADINGAGENTS_RESULTS_DIR")
            if results_dir_env:
                if not os.path.isabs(results_dir_env):
                    results_dir = project_root / results_dir_env
                else:
                    results_dir = Path(results_dir_env)
            else:
                results_dir = project_root / "data" / "analysis_results"

            analysis_date_raw = result.get("analysis_date", datetime.now())
            stock_name = result.get("stock_name", stock_symbol)

            if isinstance(analysis_date_raw, datetime):
                analysis_date_str = analysis_date_raw.strftime("%Y-%m-%d")
            elif isinstance(analysis_date_raw, str):
                try:
                    datetime.strptime(analysis_date_raw, "%Y-%m-%d")
                    analysis_date_str = analysis_date_raw
                except ValueError:
                    analysis_date_str = datetime.now().strftime("%Y-%m-%d")
            else:
                analysis_date_str = datetime.now().strftime("%Y-%m-%d")

            stock_dir = results_dir / stock_symbol / analysis_date_str
            reports_dir = stock_dir / "reports"
            reports_dir.mkdir(parents=True, exist_ok=True)
            (stock_dir / "message_tool.log").touch(exist_ok=True)

            logger.info(f"📁 创建分析结果目录: {reports_dir}")
            logger.info(f"🔍 [调试] analysis_date_raw 类型: {type(analysis_date_raw)}, 值: {analysis_date_raw}")
            logger.info(f"🔍 [调试] analysis_date_str: {analysis_date_str}")
            logger.info(f"🔍 [调试] 完整路径: {os.path.normpath(str(reports_dir))}")

            state = result.get("state", {})
            saved_files: Dict[str, str] = {}
            report_modules = {
                "market_report": {"filename": "market_report.md", "state_key": "market_report"},
                "sentiment_report": {"filename": "sentiment_report.md", "state_key": "sentiment_report"},
                "news_report": {"filename": "news_report.md", "state_key": "news_report"},
                "fundamentals_report": {"filename": "fundamentals_report.md", "state_key": "fundamentals_report"},
                "investment_plan": {"filename": "investment_plan.md", "state_key": "investment_plan"},
                "trader_investment_plan": {"filename": "trader_investment_plan.md", "state_key": "trader_investment_plan"},
                "final_trade_decision": {"filename": "final_trade_decision.md", "state_key": "final_trade_decision"},
                "investment_debate_state": {"filename": "research_team_decision.md", "state_key": "investment_debate_state"},
                "risk_debate_state": {"filename": "risk_management_decision.md", "state_key": "risk_debate_state"},
            }

            for module_key, module_info in report_modules.items():
                try:
                    state_key = module_info["state_key"]
                    if state_key not in state:
                        continue
                    module_content = state[state_key]
                    report_content = module_content if isinstance(module_content, str) else str(module_content)
                    file_path = reports_dir / module_info["filename"]
                    with open(file_path, "w", encoding="utf-8") as f:
                        f.write(report_content)
                    saved_files[module_key] = str(file_path)
                    logger.info(f"✅ 保存模块报告: {file_path}")
                except Exception as e:
                    logger.warning(f"⚠️ 保存模块 {module_key} 失败: {e}")

            decision = result.get("decision", {})
            if decision:
                decision_file = reports_dir / "final_trade_decision.md"
                with open(decision_file, "w", encoding="utf-8") as f:
                    f.write(self._build_final_decision_markdown(result, stock_symbol, stock_name))
                saved_files["final_trade_decision"] = str(decision_file)
                logger.info(f"✅ 保存最终决策: {decision_file}")

            metadata = {
                "stock_symbol": stock_symbol,
                "analysis_date": analysis_date_str,
                "timestamp": now_utc_naive().isoformat(),
                "research_depth": result.get("research_depth", 1),
                "analysts": result.get("analysts", []),
                "status": "completed",
                "reports_count": len(saved_files),
                "report_types": list(saved_files.keys()),
            }
            metadata_file = reports_dir.parent / "analysis_metadata.json"
            with open(metadata_file, "w", encoding="utf-8") as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)

            logger.info(f"✅ 保存分析元数据: {metadata_file}")
            logger.info(f"✅ 分模块报告保存完成，共保存 {len(saved_files)} 个文件")
            logger.info(f"📁 保存目录: {os.path.normpath(str(reports_dir))}")
            return saved_files

        except Exception as e:
            logger.error(f"❌ 保存分模块报告失败: {e}")
            logger.error(f"❌ 详细错误: {traceback.format_exc()}")
            return {}

    def _build_final_decision_markdown(self, result: Dict[str, Any], stock_symbol: str, stock_name: str) -> str:
        """构建最终决策 markdown 内容"""
        decision = result.get("decision", {})
        decision_stability = result.get("decision_stability", {}) if isinstance(result.get("decision_stability"), dict) else {}
        reports_payload = result.get("reports", {})
        raw_final_decision = reports_payload.get("final_trade_decision", "") if isinstance(reports_payload, dict) else ""

        content = f"# {stock_symbol} 最终投资决策\n\n"
        if isinstance(decision, dict):
            content += "## 投资建议\n\n"
            content += f"**行动**: {decision.get('action', 'N/A')}\n\n"
            content += f"**置信度**: {decision.get('confidence', 0):.1%}\n\n"
            content += f"**风险评分**: {decision.get('risk_score', 0):.1%}\n\n"
            content += f"**目标价位**: {decision.get('target_price', 'N/A')}\n\n"
            content += f"## 分析推理\n\n{decision.get('reasoning', '暂无分析推理')}\n\n"
        else:
            content += f"{decision}\n\n"

        if decision_stability.get("action_changed"):
            content += "## 结论变化说明\n\n"
            content += (
                f"本次结论相较上次「{decision_stability.get('previous_action', '未知')}」"
                f"调整为「{decision_stability.get('current_action', '未知')}」。\n\n"
            )
            if decision_stability.get("reversed"):
                content += "本次属于买入/卖出方向反转，以下保留最终裁决中的完整说明以便核对反转原因。\n\n"
                if isinstance(raw_final_decision, str) and raw_final_decision.strip():
                    content += "## 完整裁决说明\n\n"
                    content += f"{raw_final_decision.strip()}\n\n"
            else:
                content += "本次属于非对向反转的判断调整，已在上述推理中体现谨慎收敛或重新打开仓位的原因。\n\n"

        return content
