"""
深度分析编排器

编排三种分析模式，复用现有服务：
- comprehensive: 调用 SimpleAnalysisService（TradingAgentsGraph 多智能体）
- technical_only: 调用 TechnicalAnalysisService.comprehensive_analyze_stock
- sentiment_only: 调用 MultiAgentAnalyzer
"""

import logging
import uuid
from typing import Dict, Any, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.utils.timezone import now_utc_naive
from app.services.user.quota.quota_service import quota_service

logger = logging.getLogger(__name__)


class DeepAnalysisOrchestrator:
    """深度分析编排器"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db

    async def orchestrate(
        self,
        stock_code: str,
        analysis_mode: str = "comprehensive",
        user_id: str = "default",
        hotspot_context: Optional[Dict[str, Any]] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        提交深度分析任务

        Returns:
            {"task_id": str, "status": "pending", "analysis_mode": str}
        """
        task_id = str(uuid.uuid4())

        if analysis_mode == "comprehensive":
            result = await self._submit_comprehensive(
                task_id, stock_code, user_id, parameters
            )
        elif analysis_mode == "technical_only":
            result = await self._submit_technical(
                task_id, stock_code, user_id, parameters
            )
        elif analysis_mode == "sentiment_only":
            result = await self._submit_sentiment(
                task_id, stock_code, user_id, parameters
            )
        else:
            raise ValueError(f"不支持的分析模式: {analysis_mode}")

        # 保存热点上下文（如果有）
        if hotspot_context:
            await self.db.engine_deep_context.update_one(
                {"task_id": task_id},
                {"$set": {"task_id": task_id, "hotspot_context": hotspot_context}},
                upsert=True,
            )

        return {
            "task_id": result.get("task_id", task_id),
            "status": "pending",
            "analysis_mode": analysis_mode,
            "stock_code": stock_code,
        }

    async def get_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """查询深度分析任务状态"""
        from app.services.analysis.simple_analysis_service import get_simple_analysis_service

        service = get_simple_analysis_service()
        return await service.get_task_status(task_id)

    async def _submit_comprehensive(
        self,
        task_id: str,
        stock_code: str,
        user_id: str,
        parameters: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """提交综合分析（复用 SimpleAnalysisService）"""
        import asyncio

        from app.models.analysis import SingleAnalysisRequest, AnalysisParameters
        from app.services.analysis.simple_analysis_service import get_simple_analysis_service

        service = get_simple_analysis_service()
        uid = self._normalize_user_id(user_id)

        # 构建分析参数
        params = AnalysisParameters()
        if parameters:
            for k, v in parameters.items():
                if hasattr(params, k):
                    setattr(params, k, v)

        request = SingleAnalysisRequest(symbol=stock_code, parameters=params)
        reservation = await quota_service.reserve_analysis_quota(user_id=uid, task_id=task_id)
        try:
            result = await service.create_analysis_task(
                uid,
                request,
                task_id=task_id,
                entitlement_snapshot={"quota_reservation": reservation},
            )
            asyncio.create_task(service.execute_analysis_background(task_id, uid, request))
            return {"task_id": result.get("task_id", task_id)}
        except Exception:
            await quota_service.release_reservation(user_id=uid, task_id=task_id)
            raise

    async def _submit_technical(
        self,
        task_id: str,
        stock_code: str,
        user_id: str,
        parameters: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """提交纯技术分析"""
        from app.services.analysis.technical_analysis_service import TechnicalAnalysisService
        import asyncio

        # 解析 user_id（兼容字符串和 ObjectId）
        uid = self._normalize_user_id(user_id)
        await quota_service.reserve_analysis_quota(user_id=uid, task_id=task_id)

        # 获取股票名称
        stock_name = await self._get_stock_name(stock_code)

        try:
            # 创建初始任务文档（写入 analysis_tasks，使其出现在任务列表中）
            task_doc = {
                "task_id": task_id,
                "user_id": uid,
                "symbol": stock_code,
                "stock_code": stock_code,
                "stock_name": stock_name,
                "status": "processing",
                "progress": 0,
                "message": "任务已提交，等待开始...",
                "current_step": "",
                "analysis_type": "technical",
                "created_at": now_utc_naive(),
                "started_at": now_utc_naive(),
                "parameters": parameters or {},
            }
            await self.db.analysis_tasks.insert_one(task_doc)

            service = TechnicalAnalysisService(db=self.db)

            async def _run():
                try:
                    await self._update_task_progress(task_id, 10, "正在获取技术数据...")
                    result = await service.comprehensive_analyze_stock(
                        stock_code=stock_code,
                        include_fundamental=False,
                        include_sentiment=False,
                    )
                    await self._update_task_progress(task_id, 90, "正在生成报告...")
                    await self._save_result(task_id, uid, stock_code, stock_name, "completed", result)
                except Exception as e:
                    logger.error(f"技术分析失败 ({stock_code}): {e}")
                    await self._save_result(task_id, uid, stock_code, stock_name, "failed", error=str(e))

            asyncio.create_task(_run())
            return {"task_id": task_id}
        except Exception:
            await quota_service.release_reservation(user_id=uid, task_id=task_id)
            raise

    async def _update_task_progress(self, task_id: str, progress: int, message: str):
        """更新任务进度（直接写 MongoDB，供前端轮询读取）"""
        try:
            await self.db.analysis_tasks.update_one(
                {"task_id": task_id},
                {"$set": {"progress": progress, "message": message, "current_step": message}}
            )
        except Exception as e:
            logger.warning(f"更新进度失败 ({task_id}): {e}")

    async def _submit_sentiment(
        self,
        task_id: str,
        stock_code: str,
        user_id: str,
        parameters: Optional[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """提交纯舆情分析"""
        import asyncio

        uid = self._normalize_user_id(user_id)
        await quota_service.reserve_analysis_quota(user_id=uid, task_id=task_id)
        stock_name = await self._get_stock_name(stock_code)

        try:
            # 创建初始任务文档
            task_doc = {
                "task_id": task_id,
                "user_id": uid,
                "symbol": stock_code,
                "stock_code": stock_code,
                "stock_name": stock_name,
                "status": "processing",
                "progress": 0,
                "message": "任务已提交，等待开始...",
                "current_step": "",
                "analysis_type": "sentiment",
                "created_at": now_utc_naive(),
                "started_at": now_utc_naive(),
                "parameters": parameters or {},
            }
            await self.db.analysis_tasks.insert_one(task_doc)

            async def _run():
                try:
                    from tradingagents.agents.sentiment.multi_agent_analyzer import MultiAgentAnalyzer
                    from app.services.core.config.llm_compat import get_provider_and_url_by_model_sync
                    from tradingagents.graph.trading_graph import create_llm_by_provider
                    from app.services.core.config import config_service
                    from app.services.analysis.analysis_service import _load_analysis_params_sync

                    analyzer = MultiAgentAnalyzer()

                    model_name = await config_service.system.get_default_scheduled_task_model()
                    sentiment_params = _load_analysis_params_sync('sentiment_analysis')
                    provider_info = get_provider_and_url_by_model_sync(model_name)

                    llm = create_llm_by_provider(
                        provider=provider_info['provider'],
                        model=model_name,
                        backend_url=provider_info.get('backend_url', ''),
                        temperature=sentiment_params['temperature'],
                        max_tokens=sentiment_params['max_tokens'],
                        timeout=sentiment_params['timeout'],
                        api_key=provider_info.get('api_key'),
                        interface_type=provider_info.get('interface_type'),
                        disable_thinking=True,
                    )

                    # 获取相关新闻数据
                    news_data = await self._get_news_for_stock(stock_code)
                    if not news_data:
                        await self._save_result(
                            task_id, uid, stock_code, stock_name, "completed",
                            {"report": None, "message": "未找到相关新闻数据"}
                        )
                        return

                    result = await analyzer.analyze(news_data=news_data, llm=llm)
                    await self._save_result(task_id, uid, stock_code, stock_name, "completed", result)
                except Exception as e:
                    logger.error(f"舆情分析失败 ({stock_code}): {e}")
                    await self._save_result(task_id, uid, stock_code, stock_name, "failed", error=str(e))

            asyncio.create_task(_run())
            return {"task_id": task_id}
        except Exception:
            await quota_service.release_reservation(user_id=uid, task_id=task_id)
            raise

    @staticmethod
    def _normalize_user_id(user_id: str):
        """统一用户标识"""
        return str(user_id) if user_id else "default"

    async def _get_stock_name(self, stock_code: str) -> str:
        """获取股票名称"""
        try:
            doc = await self.db.stock_basic_info.find_one(
                {"code": stock_code}, {"name": 1, "_id": 0}
            )
            return doc["name"] if doc else stock_code
        except Exception:
            return stock_code

    async def _save_result(
        self, task_id: str, user_id, stock_code: str, stock_name: str,
        status: str, result: Any = None, error: str = None
    ):
        """保存分析结果到数据库"""
        doc = {
            "task_id": task_id,
            "user_id": user_id,
            "stock_code": stock_code,
            "stock_name": stock_name,
            "status": status,
            "result": result,
            "error": error,
        }
        if status == "completed":
            doc["progress"] = 100
            doc["completed_at"] = now_utc_naive()
        await self.db.analysis_tasks.update_one(
            {"task_id": task_id}, {"$set": doc}
        )
        try:
            if status == "completed":
                await quota_service.commit_reservation(user_id=str(user_id), task_id=task_id)
            elif status == "failed":
                await quota_service.release_reservation(user_id=str(user_id), task_id=task_id)
        except Exception as quota_error:
            logger.error(f"⚠️ 更新配额状态失败 ({task_id}): {quota_error}")

    async def _get_news_for_stock(self, stock_code: str):
        """获取股票相关新闻（从 news_items 集合）"""
        try:
            # 获取股票名称
            stock_info = await self.db.stock_basic_info.find_one(
                {"code": stock_code}, {"name": 1, "_id": 0}
            )
            if not stock_info:
                return []

            stock_name = stock_info.get("name", "")
            if not stock_name:
                return []

            # 从 news_items 搜索相关新闻
            cursor = self.db.news_items.find(
                {"$text": {"$search": stock_name}},
                {"title": 1, "content": 1, "pub_date": 1, "_id": 0}
            ).limit(50)

            news = await cursor.to_list(length=50)
            # 转换为 MultiAgentAnalyzer 需要的格式
            return [
                {"title": n.get("title", ""), "frequency": 1}
                for n in news if n.get("title")
            ]
        except Exception as e:
            logger.warning(f"获取新闻失败 ({stock_code}): {e}")
            return []
