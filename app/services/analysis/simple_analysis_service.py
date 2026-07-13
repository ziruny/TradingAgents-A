"""
简化的交易分析服务
直接调用现有的 TradingAgents 分析功能
"""

import asyncio
import traceback
import logging
import uuid
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
import sys

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# 初始化TradingAgents日志系统
from tradingagents.utils.logging_init import init_logging
init_logging()

from tradingagents.graph.trading_graph import TradingAgentsGraph
from app.models.analysis import AnalysisStatus, SingleAnalysisRequest
from app.utils.timezone import now_utc_naive
from app.models.user import PyObjectId
from app.models.notification import NotificationCreate
from bson import ObjectId
from app.core.database import get_mongo_db
from app.services.core.config.config_service import ConfigService
from app.services.system.cache.memory_state_manager import get_memory_state_manager, TaskStatus
from app.services.redis_progress_tracker import RedisProgressTracker, get_progress_by_id
from app.services.progress_log_handler import register_analysis_tracker, unregister_analysis_tracker
from app.services.user.quota.quota_service import quota_service
from app.services.analysis.analysis_config_helpers import (
    create_analysis_config,
    get_system_models_sync,
)
from app.services.analysis.analysis_result_extractor import extract_analysis_outputs
from app.services.analysis.analysis_input_context import (
    AnalysisInputContextBuilder,
    BaseGraphInputProvider,
    CompanyDisplayNameProvider,
    DateRangeContextProvider,
    HistoricalMemoryProvider,
    MarketContextProvider,
    StaticExtraContextProvider,
    TechnicalConclusionProvider,
)
from app.services.analysis.analysis_graph_runner import AnalysisGraphRunner, GraphRunContext
from app.services.analysis.analysis_result_persistence import AnalysisResultPersistenceService
from app.services.analysis.analysis_run_preparation import (
    prepare_analysis_run_sync,
    normalize_selected_analysts,
)
from app.services.analysis.analysis_memory_service import AnalysisMemoryService
from app.services.analysis.technical_analysis_service import TechnicalAnalysisService

# 股票基础信息获取（用于补充显示名称）— 直接查 stock_basic_info，不走 provider
def _get_stock_info_from_db(stock_code: str) -> Optional[Dict[str, Any]]:
    """从 stock_basic_info 获取股票基础信息"""
    try:
        from app.core.database import get_mongo_db_sync
        db = get_mongo_db_sync()
        doc = db["stock_basic_info"].find_one(
            {"$or": [{"code": stock_code}, {"symbol": stock_code}]},
            {"name": 1, "stock_name": 1, "code": 1, "_id": 0}
        )
        return doc
    except Exception:
        return None

# 设置日志
logger = logging.getLogger("app.services.simple_analysis_service")

# 配置服务实例
config_service = ConfigService()
_TECHNICAL_THEORY_LABELS = {
    "candlestick": "K线形态",
    "pattern": "形态识别",
    "harmonic": "和谐交易",
    "fibonacci": "斐波那契",
    "market_structure": "市场结构",
    "volume_price": "量价分析",
}
_TECHNICAL_THEORY_WEIGHTS = {
    "candlestick": 0.2,
    "pattern": 0.2,
    "volume_price": 0.2,
    "market_structure": 0.15,
    "fibonacci": 0.15,
    "harmonic": 0.1,
}


def _normalize_display_text(value: Any) -> str:
    """标准化展示文本，过滤 null/unknown 一类脏值。"""
    text = str(value or "").strip()
    if not text:
        return ""
    if text.lower() in {"null", "none", "undefined", "unknown", "nan"}:
        return ""
    return text


def _normalize_task_sort_time(value: Any) -> datetime:
    """将任务时间统一转换为可排序的 datetime。"""
    if isinstance(value, datetime):
        if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    if isinstance(value, str):
        text = value.strip()
        if text:
            try:
                parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
                if parsed.tzinfo is None or parsed.tzinfo.utcoffset(parsed) is None:
                    return parsed.replace(tzinfo=timezone.utc)
                return parsed.astimezone(timezone.utc)
            except ValueError:
                pass

    return datetime.min.replace(tzinfo=timezone.utc)


async def get_provider_by_model_name(model_name: str) -> str:
    """
    根据模型名称从数据库配置中查找对应的供应商（异步版本）
    
    🔥 支持 "provider::model_name" 格式，精确匹配provider和模型

    Args:
        model_name: 模型名称，支持 "model_name" 或 "provider::model_name" 格式

    Returns:
        str: 供应商名称，如 'dashscope', 'openai' 等
    """
    from app.services.core.config.llm_resolver import ConfigError

    try:
        # 🔥 解析模型名称，支持 "provider::model_name" 格式
        provider = None
        pure_model_name = model_name
        if "::" in model_name:
            provider, pure_model_name = model_name.split("::", 1)
            logger.info(f"🔍 解析模型规格: {model_name} -> provider={provider}, model_name={pure_model_name}")
        
        # 从配置服务获取系统配置
        system_config = await config_service.get_system_config()
        if not system_config or not system_config.llm_configs:
            if provider:
                logger.warning(f"⚠️ 系统配置为空，使用指定的provider: {provider}")
                return provider
            raise ConfigError(
                f"系统未配置任何 LLM 模型。"
                f"请先在'配置管理-大模型厂家'中添加模型配置。"
            )

        # 在LLM配置中查找匹配的模型
        # 如果指定了provider，必须同时匹配；否则只匹配model_name
        for llm_config in system_config.llm_configs:
            if llm_config.model_name == pure_model_name:
                config_provider = llm_config.provider.value if hasattr(llm_config.provider, 'value') else str(llm_config.provider)

                if provider is None or config_provider == provider:
                    logger.info(f"✅ 从数据库找到模型 {model_name} 的供应商: {config_provider}")
                    return config_provider

        # 如果数据库中没有找到
        if provider:
            logger.warning(f"⚠️ 数据库中未找到模型 {model_name}，使用指定的provider: {provider}")
            return provider
        else:
            raise ConfigError(
                f"未在数据库中找到模型 '{pure_model_name}' 的配置。"
                f"请先在'配置管理-大模型厂家'中添加模型配置。"
            )

    except ConfigError:
        raise
    except Exception as e:
        logger.error(f"❌ 查找模型供应商失败: {e}")
        if provider:
            return provider
        raise ConfigError(
            f"查找模型 '{model_name}' 供应商失败: {e}"
        ) from e

class SimpleAnalysisService:
    """简化的交易分析服务类"""

    def __init__(self):
        self._trading_graph_cache = {}
        self.memory_manager = get_memory_state_manager()
        self.analysis_memory_service = AnalysisMemoryService()
        self.result_persistence_service = AnalysisResultPersistenceService(
            resolve_stock_name=self._resolve_stock_name,
            save_memory_summary=self.save_memory_summary,
        )

        # 进度跟踪器缓存
        self._progress_trackers: Dict[str, RedisProgressTracker] = {}

        # 🔧 创建共享的线程池，支持并发执行多个分析任务
        # 默认最多同时执行3个分析任务（可根据服务器资源调整）
        import concurrent.futures
        self._thread_pool = concurrent.futures.ThreadPoolExecutor(max_workers=3)

        logger.info(f"🔧 [服务初始化] SimpleAnalysisService 实例ID: {id(self)}")
        logger.info(f"🔧 [服务初始化] 内存管理器实例ID: {id(self.memory_manager)}")
        logger.info(f"🔧 [服务初始化] 线程池最大并发数: 3")

        # 设置 WebSocket 管理器
        # 简单的股票名称缓存，减少重复查询
        self._stock_name_cache: Dict[str, str] = {}

        # 设置 WebSocket 管理器
        try:
            from app.services.core.websocket_manager import get_websocket_manager
            self.memory_manager.set_websocket_manager(get_websocket_manager())
        except ImportError:
            logger.warning("⚠️ WebSocket 管理器不可用")

    async def _update_progress_async(self, task_id: str, progress: int, message: str):
        """异步更新进度（内存和MongoDB）"""
        try:
            # 更新内存
            await self.memory_manager.update_task_status(
                task_id=task_id,
                status=TaskStatus.RUNNING,
                progress=progress,
                message=message,
                current_step=message
            )

            # 更新 MongoDB
            from app.core.database import get_mongo_db
            from datetime import datetime
            db = get_mongo_db()
            await db.analysis_tasks.update_one(
                {"task_id": task_id},
                {
                    "$set": {
                        "progress": progress,
                        "current_step": message,
                        "message": message,
                        "updated_at": now_utc_naive()
                    }
                }
            )
            logger.debug(f"✅ [异步更新] 已更新内存和MongoDB: {progress}%")
        except Exception as e:
            logger.warning(f"⚠️ [异步更新] 失败: {e}")

    def _resolve_stock_name(self, code: Optional[str], market_id: Optional[str] = None) -> str:
        """解析标的名称（带缓存），统一按 market_id 处理"""
        if not code:
            return ""
        cache_key = f"{market_id or ''}:{code}"
        if cache_key in self._stock_name_cache:
            return self._stock_name_cache[cache_key]

        name = None
        normalized_code = str(code).strip().zfill(6)  # 补齐6位
        
        if market_id:
            try:
                from app.core.market_rules import validate_and_normalize_market_sync
                resolved = validate_and_normalize_market_sync(market_id, normalized_code)
                normalized_code = resolved.get("normalized_code") or normalized_code
            except Exception:
                pass

        # 仅对非 crypto 尝试从数据库获取名称
        if market_id and market_id != "crypto":
            try:
                info = _get_stock_info_from_db(normalized_code)
                if info:
                    cand = str(info.get("name") or info.get("stock_name") or "").strip()
                    if cand:
                        name = cand
            except Exception as e:
                logger.debug(f"获取{normalized_code}股票名称(数据源)失败: {e}")

            try:
                # 🔥 直接从数据库按优先级查询股票名称
                from app.core.database import get_mongo_db_sync
                db = get_mongo_db_sync()
                
                # 按数据源优先级查询：tushare > akshare > baostock
                for source in ['tushare', 'akshare', 'baostock']:
                    doc = db.stock_basic_info.find_one(
                        {
                            "$or": [{"code": normalized_code}, {"symbol": normalized_code}],
                            "source": source,
                        },
                        {"name": 1}
                    )
                    if doc and doc.get('name'):
                        name = doc['name']
                        logger.debug(f"✅ 从 {source} 获取股票名称: {normalized_code} -> {name}")
                        break
                
                # 如果所有数据源都没有，尝试不带 source 条件查询（兼容旧数据）
                if not name:
                    doc = db.stock_basic_info.find_one(
                        {"$or": [{"code": normalized_code}, {"symbol": normalized_code}]},
                        {"name": 1}
                    )
                    if doc and doc.get('name'):
                        name = doc['name']
                        logger.debug(f"✅ 从旧数据获取股票名称: {normalized_code} -> {name}")
                        
            except Exception as e:
                logger.warning(f"⚠️ 从数据库获取股票名称失败: {normalized_code} - {e}")

        if not name:
            if market_id == "crypto":
                name = f"数字货币{normalized_code}"
            else:
                name = f"股票{normalized_code}"

        self._stock_name_cache[cache_key] = name
        return name

    def _enrich_running_tasks_with_steps(self, tasks: List[Dict[str, Any]]):
        """为 running 状态的任务注入步骤详情（steps 数组）"""
        from app.services.progress.tracker import get_progress_by_id
        for task in tasks:
            if task.get("status") in ("running", "processing"):
                try:
                    prog = get_progress_by_id(task["task_id"])
                    if prog:
                        if prog.get("steps"):
                            task["steps"] = prog["steps"]
                        task["current_step"] = task.get("current_step") or prog.get("current_step_name", "")
                        task["remaining_time"] = prog.get("remaining_time", 0)
                        task["estimated_total_time"] = prog.get("estimated_total_time", 0)
                except Exception:
                    pass

    def _enrich_stock_names(self, tasks: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """为任务列表补齐股票名称(就地更新)"""
        try:
            for t in tasks:
                t.update(self._normalize_research_task_payload(t))
        except Exception as e:
            logger.warning(f"⚠️ 补齐股票名称时出现异常: {e}")
        return tasks

    def _normalize_research_task_payload(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """为智能投研输出统一的任务标准字段。"""
        params = task.get("parameters") or {}
        result_data = task.get("result_data") or {}

        stock_code = _normalize_display_text(
            task.get("stock_code")
            or task.get("stock_symbol")
            or task.get("symbol")
            or params.get("stock_code")
            or params.get("symbol")
            or result_data.get("stock_code")
            or result_data.get("stock_symbol")
        )
        stock_name = _normalize_display_text(
            task.get("stock_name")
            or result_data.get("stock_name")
        )
        if not stock_name and stock_code:
            stock_name = self._resolve_stock_name(stock_code, params.get("market_type"))

        analysis_type = _normalize_display_text(
            task.get("analysis_type")
            or result_data.get("analysis_type")
        )
        if analysis_type == "news":
            analysis_type = "sentiment"
        if analysis_type not in {"multi_agent", "technical", "sentiment"}:
            if isinstance(result_data, dict) and result_data.get("comprehensive_report"):
                analysis_type = "technical"
            else:
                analysis_type = "multi_agent"

        return {
            **task,
            "stock_code": stock_code,
            "stock_name": stock_name or stock_code,
            "analysis_type": analysis_type,
        }

    def _convert_user_id(self, user_id: str) -> PyObjectId:
        """将字符串用户ID转换为PyObjectId"""
        try:
            logger.info(f"🔄 开始转换用户ID: {user_id} (类型: {type(user_id)})")

            # 特殊用户：使用固定的ObjectId
            if user_id == "admin":
                return PyObjectId(ObjectId("507f1f77bcf86cd799439011"))
            if user_id == "default":
                return PyObjectId(ObjectId("507f1f77bcf86cd799439010"))
            else:
                # 尝试将字符串转换为ObjectId
                object_id = ObjectId(user_id)
                logger.info(f"🔄 转换用户ID: {user_id} -> {object_id}")
                return PyObjectId(object_id)
        except Exception as e:
            logger.error(f"❌ 用户ID转换失败: {user_id} -> {e}")
            # 如果转换失败，生成一个新的ObjectId
            new_object_id = ObjectId()
            logger.warning(f"⚠️ 生成新的用户ID: {new_object_id}")
            return PyObjectId(new_object_id)

    def _get_trading_graph(self, config: Dict[str, Any]) -> TradingAgentsGraph:
        """获取或创建TradingAgents实例

        ⚠️ 注意：为了避免并发执行时的数据混淆，每次都创建新实例
        虽然这会增加一些初始化开销，但可以确保线程安全

        TradingAgentsGraph 实例包含可变状态（self.ticker, self.curr_state等），
        如果多个线程共享同一个实例，会导致数据混淆。
        """
        # 🔧 [并发安全] 每次都创建新实例，避免多线程共享状态
        # 不再使用缓存，因为 TradingAgentsGraph 有可变的实例变量
        logger.info(f"🔧 创建新的TradingAgents实例（并发安全模式）...")

        trading_graph = TradingAgentsGraph(
            selected_analysts=config.get("selected_analysts", ["market", "fundamentals"]),
            debug=config.get("debug", False),
            config=config
        )

        logger.info(f"✅ TradingAgents实例创建成功（实例ID: {id(trading_graph)}）")

        return trading_graph

    async def create_analysis_task(
        self,
        user_id: str,
        request: SingleAnalysisRequest,
        task_id: Optional[str] = None,
        entitlement_snapshot: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """创建分析任务（立即返回，不执行分析）"""
        try:
            # 生成任务ID（允许外部传入，便于额度预扣/幂等）
            if not task_id:
                task_id = str(uuid.uuid4())

            # 🔧 使用 get_symbol() 方法获取股票代码（兼容 symbol 和 stock_code 字段）
            stock_code = request.get_symbol()
            if not stock_code:
                raise ValueError("股票代码不能为空")

            market_id = None
            if request.parameters and getattr(request.parameters, "market_type", None):
                market_id = request.parameters.market_type
            if not market_id:
                market_id = "a_shares"

            # 🔥 统一校验+规范化（不兼容中文market，必须是 market_id）
            from app.core.market_rules import validate_and_normalize_market
            resolved = await validate_and_normalize_market(market_id, stock_code)
            stock_code = resolved.get("normalized_code") or stock_code

            logger.info(f"📝 创建分析任务: {task_id} - {stock_code}")
            logger.info(f"🔍 内存管理器实例ID: {id(self.memory_manager)}")

            # 在内存中创建任务状态
            task_state = await self.memory_manager.create_task(
                task_id=task_id,
                user_id=user_id,
                stock_code=stock_code,
                parameters=request.parameters.model_dump() if request.parameters else {},
                stock_name=(self._resolve_stock_name(stock_code, market_id) if hasattr(self, '_resolve_stock_name') else None),
            )

            logger.info(f"✅ 任务状态已创建: {task_state.task_id}")

            # 立即验证任务是否可以查询到
            verify_task = await self.memory_manager.get_task(task_id)
            if verify_task:
                logger.info(f"✅ 任务创建验证成功: {verify_task.task_id}")
            else:
                logger.error(f"❌ 任务创建验证失败: 无法查询到刚创建的任务 {task_id}")

            # 补齐股票名称并写入数据库任务文档的初始记录
            code = stock_code
            name = self._resolve_stock_name(code, market_id) if hasattr(self, '_resolve_stock_name') else f"股票{code}"

            try:
                db = get_mongo_db()
                await db.analysis_tasks.update_one(
                    {"task_id": task_id},
                    {
                        "$setOnInsert": {
                            "task_id": task_id,
                            "user_id": user_id,
                            "stock_code": code,
                            "stock_symbol": code,
                            "stock_name": name,
                            "market_type": market_id,
                            "status": "pending",
                            "progress": 0,
                            "created_at": now_utc_naive(),
                            "updated_at": now_utc_naive(),
                            "parameters": request.parameters.model_dump() if request.parameters else {},
                            "entitlement_snapshot": entitlement_snapshot,
                        }
                    },
                    upsert=True,
                )
            except Exception as e:
                logger.error(f"❌ 创建任务时写入MongoDB失败: {e}")
                # 这里不应该忽略错误，因为没有MongoDB记录会导致状态查询失败
                # 但为了不影响任务执行，我们记录错误但继续执行
                import traceback
                logger.error(f"❌ MongoDB保存详细错误: {traceback.format_exc()}")

            return {
                "task_id": task_id,
                "status": "pending",
                "message": "任务已创建，等待执行"
            }

        except Exception as e:
            logger.error(f"❌ 创建分析任务失败: {e}")
            raise

    async def execute_analysis_background(
        self,
        task_id: str,
        user_id: str,
        request: SingleAnalysisRequest
    ):
        """在后台执行分析任务"""
        # 🔧 使用 get_symbol() 方法获取股票代码（兼容 symbol 和 stock_code 字段）
        stock_code = request.get_symbol()

        # 添加最外层的异常捕获，确保所有异常都被记录
        try:
            logger.info(f"🎯🎯🎯 [ENTRY] execute_analysis_background 方法被调用: {task_id}")
            logger.info(f"🎯🎯🎯 [ENTRY] user_id={user_id}, stock_code={stock_code}")
        except Exception as entry_error:
            print(f"❌❌❌ [CRITICAL] 日志记录失败: {entry_error}")
            import traceback
            traceback.print_exc()

        progress_tracker = None
        try:
            logger.info(f"🚀 开始后台执行分析任务: {task_id}")

            # 🔍 验证股票代码是否存在
            logger.info(f"🔍 开始验证股票代码: {stock_code}")
            from tradingagents.utils.stock_validator import prepare_stock_data_async
            from datetime import datetime

            # 获取市场类型
            market_type = request.parameters.market_type if request.parameters else "a_shares"

            # 🔥 以用户选择市场为主：统一校验+规范化（market_type 允许传 market_id 或中文显示名）
            from app.core.market_rules import validate_and_normalize_market
            resolved_market = await validate_and_normalize_market(market_type, stock_code)
            market_type = resolved_market.get("market_id") or market_type
            stock_code = resolved_market.get("normalized_code") or stock_code
            logger.info(f"📊 [市场类型] 使用市场类型: {resolved_market.get('market_display_name')} ({market_type})")

            # 获取分析日期并转换为字符串格式
            analysis_date = request.parameters.analysis_date if request.parameters else None
            if analysis_date:
                # 如果是 datetime 对象，转换为字符串
                if isinstance(analysis_date, datetime):
                    analysis_date = analysis_date.strftime('%Y-%m-%d')
                # 如果是字符串，确保格式正确
                elif isinstance(analysis_date, str):
                    # 尝试解析并重新格式化，确保格式统一
                    try:
                        parsed_date = datetime.strptime(analysis_date, '%Y-%m-%d')
                        analysis_date = parsed_date.strftime('%Y-%m-%d')
                    except ValueError:
                        # 如果格式不对，使用今天
                        analysis_date = datetime.now().strftime('%Y-%m-%d')
                        logger.warning(f"⚠️ 分析日期格式不正确，使用今天: {analysis_date}")

            # 🔥 使用异步版本，直接 await，避免事件循环冲突
            validation_result = await prepare_stock_data_async(
                stock_code=stock_code,
                market_type=market_type,
                period_days=30,
                analysis_date=analysis_date
            )

            if not validation_result.is_valid:
                error_msg = f"❌ 股票代码验证失败: {validation_result.error_message}"
                logger.error(error_msg)
                logger.error(f"💡 建议: {validation_result.suggestion}")

                # 构建用户友好的错误消息
                user_friendly_error = (
                    f"❌ 股票代码无效\n\n"
                    f"{validation_result.error_message}\n\n"
                    f"💡 {validation_result.suggestion}"
                )

                # 更新任务状态为失败
                await self.memory_manager.update_task_status(
                    task_id=task_id,
                    status=AnalysisStatus.FAILED,
                    progress=0,
                    error_message=user_friendly_error
                )

                # 更新MongoDB状态
                await self._update_task_status(
                    task_id,
                    AnalysisStatus.FAILED,
                    0,
                    error_message=user_friendly_error
                )

                # 额度回滚（预扣 -> 释放）
                try:
                    await quota_service.release_reservation(user_id=user_id, task_id=task_id)
                except Exception as e:
                    logger.error(f"⚠️ 额度回滚失败: task_id={task_id} - {e}")

                return

            logger.info(f"✅ 股票代码验证通过: {stock_code} - {validation_result.stock_name}")
            logger.info(f"📊 市场类型: {validation_result.market_type}")
            logger.info(f"📈 历史数据: {'有' if validation_result.has_historical_data else '无'}")
            logger.info(f"📋 基本信息: {'有' if validation_result.has_basic_info else '无'}")

            # 🔥 验证数据源可用性（在分析开始前检查）
            logger.info(f"🔍 开始验证数据源可用性: {market_type}")
            try:
                from tradingagents.dataflows.config_manager import get_config_manager
                config_manager = get_config_manager()
                
                # 获取该市场的数据源优先级列表
                priority_list = config_manager.get_priority_list(market_type)
                
                if not priority_list:
                    error_msg = f"❌ 未配置 {market_type} 市场的数据源"
                    logger.error(error_msg)
                    
                    # 更新任务状态为失败
                    await self.memory_manager.update_task_status(
                        task_id=task_id,
                        status=AnalysisStatus.FAILED,
                        progress=0,
                        error_message=error_msg
                    )
                    
                    await self._update_task_status(
                        task_id,
                        AnalysisStatus.FAILED,
                        0,
                        error_message=error_msg
                    )
                    
                    # 额度回滚
                    try:
                        await quota_service.release_reservation(user_id=user_id, task_id=task_id)
                    except Exception as e:
                        logger.error(f"⚠️ 额度回滚失败: task_id={task_id} - {e}")
                    
                    return
                
                # 检查是否有启用的数据源
                enabled_sources = [ds for ds in priority_list if config_manager.is_enabled(ds)]
                
                if not enabled_sources:
                    error_msg = f"❌ {market_type} 市场的所有数据源都已禁用（共 {len(priority_list)} 个数据源）\n\n💡 请在系统设置中启用至少一个数据源"
                    logger.error(error_msg)
                    
                    # 更新任务状态为失败
                    await self.memory_manager.update_task_status(
                        task_id=task_id,
                        status=AnalysisStatus.FAILED,
                        progress=0,
                        error_message=error_msg
                    )
                    
                    await self._update_task_status(
                        task_id,
                        AnalysisStatus.FAILED,
                        0,
                        error_message=error_msg
                    )
                    
                    # 额度回滚
                    try:
                        await quota_service.release_reservation(user_id=user_id, task_id=task_id)
                    except Exception as e:
                        logger.error(f"⚠️ 额度回滚失败: task_id={task_id} - {e}")
                    
                    return
                
                logger.info(f"✅ 数据源可用性验证通过: {market_type} - 找到 {len(enabled_sources)} 个启用的数据源: {' > '.join(enabled_sources)}")
                
            except Exception as e:
                error_msg = f"❌ 数据源可用性验证失败: {str(e)}"
                logger.error(error_msg)
                
                # 更新任务状态为失败
                await self.memory_manager.update_task_status(
                    task_id=task_id,
                    status=AnalysisStatus.FAILED,
                    progress=0,
                    error_message=error_msg
                )
                
                await self._update_task_status(
                    task_id,
                    AnalysisStatus.FAILED,
                    0,
                    error_message=error_msg
                )
                
                # 额度回滚
                try:
                    await quota_service.release_reservation(user_id=user_id, task_id=task_id)
                except Exception as e:
                    logger.error(f"⚠️ 额度回滚失败: task_id={task_id} - {e}")
                
                return

            # 在线程池中创建Redis进度跟踪器（避免阻塞事件循环）
            def create_progress_tracker():
                """在线程中创建进度跟踪器"""
                logger.info(f"📊 [线程] 创建进度跟踪器: {task_id}")
                from app.services.core.config.llm_resolver import resolve_llm_config
                from app.services.analysis.analysis_runtime_config import load_analysis_params_sync
                try:
                    resolved = resolve_llm_config(request.parameters.model)
                    provider = resolved.provider
                except Exception:
                    provider = ""
                analysis_runtime = load_analysis_params_sync("analysis")
                normalized_analysts = normalize_selected_analysts(
                    request.parameters.selected_analysts if request.parameters else None,
                    request.parameters.research_depth if request.parameters else "标准",
                )
                tracker = RedisProgressTracker(
                    task_id=task_id,
                    analysts=normalized_analysts,
                    research_depth=request.parameters.research_depth or "标准",
                    llm_provider=provider or "",
                    max_debate_rounds=analysis_runtime.get("max_debate_rounds"),
                    max_risk_discuss_rounds=analysis_runtime.get("max_risk_discuss_rounds"),
                )
                logger.info(f"✅ [线程] 进度跟踪器创建完成: {task_id}")
                return tracker

            progress_tracker = await asyncio.to_thread(create_progress_tracker)

            # 缓存进度跟踪器
            self._progress_trackers[task_id] = progress_tracker

            # 注册到日志监控
            register_analysis_tracker(task_id, progress_tracker)

            # 初始化进度（在线程中执行）
            await asyncio.to_thread(
                progress_tracker.update_progress,
                {
                    "progress_percentage": 10,
                    "last_message": "🚀 开始交易分析"
                }
            )

            # 更新状态为运行中
            await self.memory_manager.update_task_status(
                task_id=task_id,
                status=TaskStatus.RUNNING,
                progress=10,
                message="分析开始...",
                current_step="initialization"
            )

            # 同步更新MongoDB状态
            await self._update_task_status(task_id, AnalysisStatus.PROCESSING, 10)

            # 数据准备阶段（在线程中执行）
            await asyncio.to_thread(
                progress_tracker.update_progress,
                {
                    "progress_percentage": 20,
                    "last_message": "🔧 检查环境配置"
                }
            )
            await self.memory_manager.update_task_status(
                task_id=task_id,
                status=TaskStatus.RUNNING,
                progress=20,
                message="准备分析数据...",
                current_step="data_preparation"
            )

            # 同步更新MongoDB状态
            await self._update_task_status(task_id, AnalysisStatus.PROCESSING, 20)

            # 执行实际的分析
            result = await self._execute_analysis_sync(task_id, user_id, request, progress_tracker)

            # 标记进度跟踪器完成（在线程中执行）
            await asyncio.to_thread(progress_tracker.mark_completed)

            # 保存分析结果到文件和数据库
            try:
                logger.info(f"💾 开始保存分析结果: {task_id}")
                await self.result_persistence_service.save_analysis_results_complete(task_id, result)
                logger.info(f"✅ 分析结果保存完成: {task_id}")
            except Exception as save_error:
                logger.error(f"❌ 保存分析结果失败: {task_id} - {save_error}")
                # 保存失败不影响分析完成状态

            # 🔍 调试：检查即将保存到内存的result
            logger.info(f"🔍 [DEBUG] 即将保存到内存的result键: {list(result.keys())}")
            logger.info(f"🔍 [DEBUG] 即将保存到内存的decision: {bool(result.get('decision'))}")
            if result.get('decision'):
                logger.info(f"🔍 [DEBUG] 即将保存的decision内容: {result['decision']}")

            # 更新状态为完成
            await self.memory_manager.update_task_status(
                task_id=task_id,
                status=TaskStatus.COMPLETED,
                progress=100,
                message="分析完成",
                current_step="completed",
                result_data=result
            )

            # 同步更新MongoDB状态为完成
            await self._update_task_status(task_id, AnalysisStatus.COMPLETED, 100)

            # 额度确认（预扣 -> 确认）
            try:
                await quota_service.commit_reservation(user_id=user_id, task_id=task_id)
            except Exception as e:
                logger.error(f"⚠️ 额度确认失败: task_id={task_id} - {e}")

            # 创建通知：分析完成（方案B：REST+SSE）
            try:
                from app.services.system.notifications_service import get_notifications_service
                svc = get_notifications_service()
                stock_code = request.get_symbol()
                stock_name = str(result.get("stock_name") or "").strip()
                title_prefix = f"{stock_name} {stock_code}".strip() if stock_name else stock_code
                summary = str(result.get("summary", ""))[:120]
                await svc.create_and_publish(
                    payload=NotificationCreate(
                        user_id=str(user_id),
                        type='analysis',
                        title=f"{title_prefix} 分析完成",
                        content=summary,
                        link=(f"/stocks/{stock_code}" if stock_code else None),
                        source='analysis'
                    )
                )
            except Exception as notif_err:
                logger.warning(f"⚠️ 创建通知失败(忽略): {notif_err}")

            logger.info(f"✅ 后台分析任务完成: {task_id}")

        except Exception as e:
            logger.error(f"❌ 分析任务执行失败: {task_id} - {e}")

            # 格式化错误信息为用户友好的提示
            from app.utils.error_formatter import ErrorFormatter

            # 收集上下文信息
            error_context = {}
            if hasattr(request, 'parameters') and request.parameters:
                if hasattr(request.parameters, 'model'):
                    error_context['model'] = request.parameters.model

            # 格式化错误
            formatted_error = ErrorFormatter.format_error(str(e), error_context)

            # 构建用户友好的错误消息
            user_friendly_error = (
                f"{formatted_error['title']}\n\n"
                f"{formatted_error['message']}\n\n"
                f"💡 {formatted_error['suggestion']}"
            )

            # 标记进度跟踪器失败
            if progress_tracker:
                progress_tracker.mark_failed(user_friendly_error)

            # 更新状态为失败
            await self.memory_manager.update_task_status(
                task_id=task_id,
                status=TaskStatus.FAILED,
                progress=0,
                message="分析失败",
                current_step="failed",
                error_message=user_friendly_error
            )

            # 同步更新MongoDB状态为失败
            await self._update_task_status(task_id, AnalysisStatus.FAILED, 0, user_friendly_error)

            # 额度回滚（预扣 -> 释放）
            try:
                await quota_service.release_reservation(user_id=user_id, task_id=task_id)
            except Exception as e:
                logger.error(f"⚠️ 额度回滚失败: task_id={task_id} - {e}")
        finally:
            # 清理进度跟踪器缓存
            if task_id in self._progress_trackers:
                del self._progress_trackers[task_id]

            # 从日志监控中注销
            unregister_analysis_tracker(task_id)

    # ==================== 记忆管理方法 ====================

    async def get_recent_memory(
        self,
        user_id: str,
        stock_symbol: str,
        time_horizon: Optional[str] = None,
        max_days: int = 30
    ) -> Optional[Dict[str, Any]]:
        return await self.analysis_memory_service.get_recent_memory(
            user_id=user_id,
            stock_symbol=stock_symbol,
            time_horizon=time_horizon,
            max_days=max_days,
        )

    async def save_memory_summary(
        self,
        analysis_id: str,
        decision: Dict[str, Any],
        memory_data: Optional[Dict[str, Any]] = None,
        research_depth: Optional[str] = None,
        previous_memory: Optional[Dict[str, Any]] = None
    ) -> bool:
        return await self.analysis_memory_service.save_memory_summary(
            analysis_id=analysis_id,
            decision=decision,
            memory_data=memory_data,
            research_depth=research_depth,
            previous_memory=previous_memory,
            db_override=getattr(self, "db", None),
        )

    async def get_technical_conclusion(
        self,
        stock_code: str,
        market_type: str,
        analysis_date: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """生成可注入多智能体综合决策的高级技术结论"""
        normalized_code = str(stock_code or "").strip()
        if not normalized_code:
            return None

        if market_type != "a_shares":
            logger.info(f"ℹ️ [TechnicalConclusion] 当前仅为 A 股注入高级技术结论: market_type={market_type}")
            return None

        if len(normalized_code) != 6 or not normalized_code.isdigit():
            logger.info(f"ℹ️ [TechnicalConclusion] 跳过非 6 位股票代码: {normalized_code}")
            return None

        service = TechnicalAnalysisService(
            db=get_mongo_db(),
            config={
                "technical_analysis": {
                    "enabled_analyzers": [
                        "candlestick",
                        "pattern",
                        "volume_price",
                        "market_structure",
                        "fibonacci",
                        "harmonic",
                    ]
                },
                "ai": {"enabled": False},
                "cache": {"enabled": False},
            },
        )

        tech_result = await service.analyze_stock(
            stock_code=normalized_code,
            start_date=None,
            end_date=analysis_date,
            analyzers=None,
            use_ai=False,
        )
        return self._build_technical_conclusion_payload(tech_result)

    def _build_technical_conclusion_payload(self, tech_result: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """将高级技术分析结果压缩成适合多智能体消费的结构化摘要"""
        if not isinstance(tech_result, dict):
            return None

        technical_results = tech_result.get("technical_results") or {}
        indicator_snapshot = tech_result.get("indicator_snapshot") or {}
        if not isinstance(technical_results, dict) or not technical_results:
            return None

        theory_scores: Dict[str, float] = {}
        all_signals: List[Dict[str, Any]] = []
        key_levels: Dict[str, List[float]] = {"support": [], "resistance": []}

        for theory_id, theory_data in technical_results.items():
            if not isinstance(theory_data, dict):
                continue

            signals = theory_data.get("signals") or []
            confidence = float(theory_data.get("confidence", 0.5) or 0.5)
            if not signals:
                continue

            total_strength = 0.0
            for signal in signals:
                if not isinstance(signal, dict):
                    continue
                strength = float(signal.get("strength", 50.0) or 50.0)
                total_strength += strength
                all_signals.append(
                    {
                        "theory": theory_id,
                        "theory_label": _TECHNICAL_THEORY_LABELS.get(theory_id, theory_id),
                        "type": signal.get("type", ""),
                        "strength": round(strength, 1),
                        "description": signal.get("description", ""),
                    }
                )

            theory_scores[theory_id] = round((total_strength / len(signals)) * confidence, 1)

            level_payload = theory_data.get("key_levels") or {}
            if isinstance(level_payload, dict):
                for level_type in ("support", "resistance"):
                    for value in level_payload.get(level_type, []) or []:
                        if isinstance(value, (int, float)):
                            key_levels[level_type].append(round(float(value), 4))

        if not theory_scores:
            return None

        weight_sum = sum(_TECHNICAL_THEORY_WEIGHTS.get(theory_id, 0.0) for theory_id in theory_scores)
        weighted_sum = sum(
            theory_scores[theory_id] * _TECHNICAL_THEORY_WEIGHTS.get(theory_id, 0.0)
            for theory_id in theory_scores
        )
        technical_score = round((weighted_sum / weight_sum) if weight_sum > 0 else 0.0, 1)

        if technical_score >= 65:
            technical_bias = "偏多"
            recommendation = "买入"
        elif technical_score <= 35:
            technical_bias = "偏空"
            recommendation = "卖出"
        else:
            technical_bias = "中性"
            recommendation = "持有"

        all_signals.sort(key=lambda item: item.get("strength", 0), reverse=True)
        key_levels["support"] = sorted(set(key_levels["support"]))
        key_levels["resistance"] = sorted(set(key_levels["resistance"]))
        technical_summary = "；".join(
            f"{_TECHNICAL_THEORY_LABELS.get(theory_id, theory_id)}:{score:.0f}"
            for theory_id, score in sorted(theory_scores.items(), key=lambda item: item[1], reverse=True)
        )

        return {
            "technical_score": technical_score,
            "technical_bias": technical_bias,
            "recommendation": recommendation,
            "technical_summary": technical_summary or "暂未识别有效技术信号",
            "indicator_snapshot": indicator_snapshot if isinstance(indicator_snapshot, dict) else {},
            "key_signals": all_signals[:5],
            "key_levels": key_levels,
            "data_date": tech_result.get("data_date"),
        }

    async def _execute_analysis_sync(
        self,
        task_id: str,
        user_id: str,
        request: SingleAnalysisRequest,
        progress_tracker: Optional[RedisProgressTracker] = None
    ) -> Dict[str, Any]:
        """同步执行分析（在共享线程池中运行）"""
        # 🔧 使用共享线程池，支持多个任务并发执行
        # 不再每次创建新的线程池，避免串行执行
        loop = asyncio.get_event_loop()
        logger.info(f"🚀 [线程池] 提交分析任务到共享线程池: {task_id} - {request.get_symbol()}")
        result = await loop.run_in_executor(
            self._thread_pool,  # 使用共享线程池
            self._run_analysis_sync,
            task_id,
            user_id,
            request,
            progress_tracker
        )
        logger.info(f"✅ [线程池] 分析任务执行完成: {task_id}")
        return result

    def _run_analysis_sync(
        self,
        task_id: str,
        user_id: str,
        request: SingleAnalysisRequest,
        progress_tracker: Optional[RedisProgressTracker] = None
    ) -> Dict[str, Any]:
        """同步执行分析的具体实现"""
        try:
            # 在线程中重新初始化日志系统
            from tradingagents.utils.logging_init import init_logging, get_logger
            init_logging()
            thread_logger = get_logger('analysis_thread')

            thread_logger.info(f"🔄 [线程池] 开始执行分析: {task_id} - {request.get_symbol()}")
            logger.info(f"🔄 [线程池] 开始执行分析: {task_id} - {request.get_symbol()}")

            # 🔧 根据 RedisProgressTracker 的步骤权重计算准确的进度
            # 基础准备阶段 (10%): 0.03 + 0.02 + 0.01 + 0.02 + 0.02 = 0.10
            # 步骤索引 0-4 对应 0-10%

            # 异步更新进度（在线程池中调用）
            def update_progress_sync(progress: int, message: str, step: str):
                """在线程池中同步更新进度"""
                try:
                    # 同时更新 Redis 进度跟踪器
                    if progress_tracker:
                        progress_tracker.update_progress({
                            "progress_percentage": progress,
                            "last_message": message
                        })

                    # 🔥 使用同步方式更新内存和 MongoDB，避免事件循环冲突
                    # 1. 更新内存中的任务状态（使用新事件循环）
                    import asyncio
                    loop = asyncio.new_event_loop()
                    asyncio.set_event_loop(loop)
                    try:
                        loop.run_until_complete(
                            self.memory_manager.update_task_status(
                                task_id=task_id,
                                status=TaskStatus.RUNNING,
                                progress=progress,
                                message=message,
                                current_step=step
                            )
                        )
                    finally:
                        loop.close()

                    # 2. 更新 MongoDB
                    from app.core.database import get_mongo_db_sync
                    from datetime import datetime

                    sync_db = get_mongo_db_sync()

                    sync_db.analysis_tasks.update_one(
                        {"task_id": task_id},
                        {
                            "$set": {
                                "progress": progress,
                                "current_step": step,
                                "message": message,
                                "updated_at": now_utc_naive()
                            }
                        }
                    )

                except Exception as e:
                    logger.warning(f"⚠️ 进度更新失败: {e}")

            # 配置阶段 - 对应步骤3 "⚙️ 参数设置" (6-8%)
            update_progress_sync(7, "⚙️ 配置分析参数", "configuration")

            from app.services.core.config.llm_compat import get_provider_and_url_by_model_sync
            from app.core.market_rules import validate_and_normalize_market_sync

            prepared = prepare_analysis_run_sync(
                request=request,
                get_system_models_sync=get_system_models_sync,
                get_provider_and_url_by_model_sync=get_provider_and_url_by_model_sync,
                validate_and_normalize_market_sync=validate_and_normalize_market_sync,
                create_analysis_config=create_analysis_config,
            )
            model_name = prepared.model_name
            provider = prepared.provider
            provider_info = prepared.provider_info
            market_type = prepared.market_type
            config = prepared.config

            # 🔍 验证配置中的模型
            logger.info(f"🔍 [模型验证] 配置中的快速模型: {config.get('quick_think_llm')}")
            logger.info(f"🔍 [模型验证] 配置中的深度模型: {config.get('deep_think_llm')}")
            logger.info(f"🔍 [模型验证] 配置中的LLM供应商: {config.get('llm_provider')}")

            # 初始化分析引擎 - 对应步骤4 "🚀 启动引擎" (8-10%)
            update_progress_sync(9, "🚀 初始化AI分析引擎", "engine_initialization")
            graph_runner = AnalysisGraphRunner(
                graph_factory=self._get_trading_graph,
                progress_tracker=progress_tracker,
                update_progress_async=self._update_progress_async,
                memory_manager=self.memory_manager,
            )

            # 准备分析数据
            start_time = datetime.now()

            analysis_date = prepared.analysis_date
            data_start_date = prepared.data_start_date
            data_end_date = prepared.data_end_date

            logger.info(f"📅 分析目标日期: {analysis_date}")
            logger.info(f"📅 数据查询范围: {data_start_date} 至 {data_end_date} (最近10天)")
            logger.info(f"💡 说明: 获取10天数据可自动处理周末、节假日和数据延迟问题")

            # 开始分析 - 进度10%，即将进入分析师阶段
            update_progress_sync(10, "🤖 开始多智能体协作分析", "agent_analysis")

            stock_code = request.get_symbol()
            context_builder = AnalysisInputContextBuilder(
                providers=[
                    BaseGraphInputProvider(
                        stock_code=stock_code,
                        analysis_date=analysis_date,
                    ),
                    MarketContextProvider(
                        market_type=market_type,
                        market_display_name=prepared.market_display_name,
                    ),
                    DateRangeContextProvider(
                        analysis_date=analysis_date,
                        data_start_date=data_start_date,
                        data_end_date=data_end_date,
                    ),
                    CompanyDisplayNameProvider(
                        task_id=task_id,
                        stock_code=stock_code,
                        market_type=market_type,
                        resolve_stock_name=self._resolve_stock_name,
                    ),
                    HistoricalMemoryProvider(
                        user_id=user_id,
                        stock_code=stock_code,
                        get_recent_memory=self.get_recent_memory,
                    ),
                    TechnicalConclusionProvider(
                        stock_code=stock_code,
                        market_type=market_type,
                        analysis_date=analysis_date,
                        get_technical_conclusion=self.get_technical_conclusion,
                    ),
                    StaticExtraContextProvider(
                        name="technical_conclusion_slot",
                        payload={},
                    ),
                    StaticExtraContextProvider(
                        name="news_context_slot",
                        payload={"news_context": None},
                    ),
                    StaticExtraContextProvider(
                        name="fundamental_context_slot",
                        payload={"fundamental_context": None},
                    ),
                    StaticExtraContextProvider(
                        name="sentiment_context_slot",
                        payload={"sentiment_context": None},
                    ),
                ]
            )
            input_context = context_builder.build()
            resolved_name = input_context.graph_inputs.get("company_display_name", "")
            stable_stock_name = resolved_name or self._resolve_stock_name(stock_code, market_type)
            memory = input_context.graph_inputs.get("memory")
            logger.info(
                f"🧩 [InputContext] trace={input_context.trace}, "
                f"market={input_context.extra_context.get('market_type')}, "
                f"date_range={input_context.extra_context.get('data_start_date')}~{input_context.extra_context.get('data_end_date')}"
            )

            state, decision = graph_runner.run(
                config=config,
                run_context=GraphRunContext(
                    task_id=task_id,
                    ticker=input_context.graph_inputs.get("ticker", stock_code),
                    trade_date=input_context.graph_inputs.get("trade_date", analysis_date),
                    company_display_name=resolved_name,
                    memory=memory,
                    technical_conclusion=input_context.graph_inputs.get("technical_conclusion"),
                ),
                selected_analysts=prepared.selected_analysts,
            )

            # 🔍 调试：检查decision的结构
            logger.info(f"🔍 [DEBUG] Decision类型: {type(decision)}")
            logger.info(f"🔍 [DEBUG] Decision内容: {decision}")
            if isinstance(decision, dict):
                logger.info(f"🔍 [DEBUG] Decision键: {list(decision.keys())}")
            elif hasattr(decision, '__dict__'):
                logger.info(f"🔍 [DEBUG] Decision属性: {list(vars(decision).keys())}")

            # 处理结果
            if progress_tracker:
                progress_tracker.update_progress("📊 处理分析结果")
            update_progress_sync(90, "处理分析结果...", "result_processing")

            execution_time = (datetime.now() - start_time).total_seconds()

            extracted_outputs = extract_analysis_outputs(
                state=state,
                decision=decision,
                stock_code=stock_code,
                strict_reports=True,
            )
            reports = extracted_outputs["reports"]
            formatted_decision = extracted_outputs["decision"]
            summary = extracted_outputs["summary"]
            recommendation = extracted_outputs["recommendation"]
            previous_action = None
            if isinstance(memory, dict):
                prev_decision = memory.get("previous_decision", {}) if isinstance(memory.get("previous_decision"), dict) else {}
                previous_action = memory.get("previous_action") or prev_decision.get("action")
            current_action = formatted_decision.get("action") if isinstance(formatted_decision, dict) else None
            is_reversed = (
                (previous_action == "买入" and current_action == "卖出")
                or (previous_action == "卖出" and current_action == "买入")
            )
            action_changed = bool(previous_action and current_action and previous_action != current_action)

            logger.info(
                f"🔁 [Stability] previous_action={previous_action}, current_action={current_action}, "
                f"action_changed={action_changed}, reversed={is_reversed}"
            )

            # 从决策中提取模型信息
            model_info = decision.get('model_info', 'Unknown') if isinstance(decision, dict) else 'Unknown'

            # 构建结果
            result = {
                "analysis_id": str(uuid.uuid4()),
                "stock_code": stock_code,
                "stock_symbol": stock_code,  # 添加stock_symbol字段以保持兼容性
                "stock_name": stable_stock_name,
                "analysis_type": "multi_agent",
                "analysis_date": analysis_date,
                "summary": summary,
                "recommendation": recommendation,
                "confidence_score": formatted_decision.get("confidence", 0.0) if isinstance(formatted_decision, dict) else 0.0,
                "risk_level": "中等",  # 可以根据risk_score计算
                "key_points": [],  # 可以从reasoning中提取关键点
                "detailed_analysis": formatted_decision,
                "execution_time": execution_time,
                "tokens_used": decision.get("tokens_used", 0) if isinstance(decision, dict) else 0,
                "state": state,
                # 添加分析师信息
                "analysts": prepared.selected_analysts,
                "research_depth": prepared.research_depth,
                # 添加提取的报告内容
                "reports": reports,
                # 🔥 关键修复：添加格式化后的decision字段！
                "decision": formatted_decision,
                # 🔥 添加模型信息字段
                "model_info": model_info,
                # 🆕 性能指标数据
                "performance_metrics": state.get("performance_metrics", {}) if isinstance(state, dict) else {},
                # 🔥 Task 3.1 & 3.3: 添加 previous_memory，用于生成仓位建议
                "previous_memory": memory,
                "input_context": input_context.extra_context,
                "decision_stability": {
                    "previous_action": previous_action,
                    "current_action": current_action,
                    "action_changed": action_changed,
                    "reversed": is_reversed,
                },
            }

            # 🔍 调试：检查返回前的 result
            logger.info(f"🔍 [_execute_analysis_sync] 返回前检查:")
            logger.info(f"   - result中有previous_memory: {bool(result.get('previous_memory'))}")
            if result.get('previous_memory'):
                logger.info(f"   - previous_memory内容: {result['previous_memory']}")

            logger.info(f"✅ [线程池] 分析完成: {task_id} - 耗时{execution_time:.2f}秒")

            # 🔍 调试：检查返回的result结构
            logger.info(f"🔍 [DEBUG] 返回result的键: {list(result.keys())}")
            logger.info(f"🔍 [DEBUG] 返回result中有decision: {bool(result.get('decision'))}")
            if result.get('decision'):
                decision = result['decision']
                logger.info(f"🔍 [DEBUG] 返回decision内容: {decision}")

            return result

        except Exception as e:
            logger.error(f"❌ [线程池] 分析执行失败: {task_id} - {e}", exc_info=True)

            # 格式化错误信息为用户友好的提示
            from app.utils.error_formatter import ErrorFormatter

            # 收集上下文信息
            error_context = {}
            if request and hasattr(request, 'parameters') and request.parameters:
                if hasattr(request.parameters, 'model'):
                    error_context['model'] = request.parameters.model

            # 格式化错误
            formatted_error = ErrorFormatter.format_error(str(e), error_context)

            # 构建用户友好的错误消息
            user_friendly_error = (
                f"{formatted_error['title']}\n\n"
                f"{formatted_error['message']}\n\n"
                f"💡 {formatted_error['suggestion']}"
            )

            # 抛出包含友好错误信息的异常
            raise Exception(user_friendly_error) from e

    async def get_task_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """获取任务状态"""
        logger.info(f"🔍 查询任务状态: {task_id}")
        logger.info(f"🔍 当前服务实例ID: {id(self)}")
        logger.info(f"🔍 内存管理器实例ID: {id(self.memory_manager)}")

        # 强制使用全局内存管理器实例（临时解决方案）
        global_memory_manager = get_memory_state_manager()
        logger.info(f"🔍 全局内存管理器实例ID: {id(global_memory_manager)}")

        # 获取统计信息
        stats = await global_memory_manager.get_statistics()
        logger.info(f"📊 内存中任务统计: {stats}")

        result = await global_memory_manager.get_task_dict(task_id)
        if result:
            logger.info(f"✅ 找到任务: {task_id} - 状态: {result.get('status')}")

            # 🔍 调试：检查从内存获取的result_data
            result_data = result.get('result_data')
            logger.debug(f"🔍 [GET_STATUS] result_data存在: {bool(result_data)}")
            if result_data:
                logger.debug(f"🔍 [GET_STATUS] result_data键: {list(result_data.keys())}")
                logger.debug(f"🔍 [GET_STATUS] result_data中有decision: {bool(result_data.get('decision'))}")
                if result_data.get('decision'):
                    logger.debug(f"🔍 [GET_STATUS] decision内容: {result_data['decision']}")
            else:
                logger.debug(f"🔍 [GET_STATUS] result_data为空或不存在（任务运行中，这是正常的）")

            # 优先从Redis获取详细进度信息
            redis_progress = get_progress_by_id(task_id)
            if redis_progress:
                logger.info(f"📊 [Redis进度] 获取到详细进度: {task_id}")

                # 从 steps 数组中提取当前步骤的名称和描述
                current_step_index = redis_progress.get('current_step', 0)
                steps = redis_progress.get('steps', [])
                current_step_name = redis_progress.get('current_step_name', '')
                current_step_description = redis_progress.get('current_step_description', '')

                # 如果 Redis 中的名称/描述为空，从 steps 数组中提取
                if not current_step_name and steps and 0 <= current_step_index < len(steps):
                    current_step_info = steps[current_step_index]
                    current_step_name = current_step_info.get('name', '')
                    current_step_description = current_step_info.get('description', '')
                    logger.info(f"📋 从steps数组提取当前步骤信息: index={current_step_index}, name={current_step_name}")

                # 合并Redis进度数据
                result.update({
                    'progress': redis_progress.get('progress_percentage', result.get('progress', 0)),
                    'current_step': current_step_index,  # 使用索引而不是名称
                    'current_step_name': current_step_name,  # 步骤名称
                    'current_step_description': current_step_description,  # 步骤描述
                    'message': redis_progress.get('last_message', result.get('message', '')),
                    'elapsed_time': redis_progress.get('elapsed_time', 0),
                    'remaining_time': redis_progress.get('remaining_time', 0),
                    'estimated_total_time': redis_progress.get('estimated_total_time', result.get('estimated_duration', 300)),  # 🔧 修复：使用Redis中的预估总时长
                    'steps': steps,
                    'start_time': result.get('start_time'),  # 保持原有格式
                    'last_update': redis_progress.get('last_update', result.get('start_time'))
                })
            else:
                # 如果Redis中没有，尝试从内存中的进度跟踪器获取
                if task_id in self._progress_trackers:
                    progress_tracker = self._progress_trackers[task_id]
                    progress_data = progress_tracker.to_dict()

                    # 合并进度跟踪器的详细信息
                    result.update({
                        'progress': progress_data['progress'],
                        'current_step': progress_data['current_step'],
                        'message': progress_data['message'],
                        'elapsed_time': progress_data['elapsed_time'],
                        'remaining_time': progress_data['remaining_time'],
                        'estimated_total_time': progress_data.get('estimated_total_time', 0),
                        'steps': progress_data['steps'],
                        'start_time': progress_data['start_time'],
                        'last_update': progress_data['last_update']
                    })
                    logger.info(f"📊 合并内存进度跟踪器数据: {task_id}")
                else:
                    logger.info(f"⚠️ 未找到进度信息: {task_id}")
        else:
            logger.warning(f"❌ 未找到任务: {task_id}")

        return result

    async def list_all_tasks(
        self,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取所有任务列表（不限用户）
        - 合并内存和 MongoDB 数据
        - 按开始时间倒序排列
        """
        try:
            task_status = None
            if status:
                try:
                    status_mapping = {
                        "processing": "running",
                        "pending": "pending",
                        "completed": "completed",
                        "failed": "failed",
                        "cancelled": "cancelled"
                    }
                    mapped_status = status_mapping.get(status, status)
                    task_status = TaskStatus(mapped_status)
                except ValueError:
                    logger.warning(f"⚠️ [Tasks] 无效的状态值: {status}")
                    task_status = None

            # 1) 从内存读取所有任务
            logger.info(f"📋 [Tasks] 准备从内存读取所有任务: status={status}, limit={limit}, offset={offset}")
            tasks_in_mem = await self.memory_manager.list_all_tasks(
                status=task_status,
                limit=limit * 2,
                offset=0
            )
            logger.info(f"📋 [Tasks] 内存返回数量: {len(tasks_in_mem)}")

            # 2) 从 MongoDB 读取任务
            db = get_mongo_db()
            collection = db["analysis_tasks"]

            query = {}
            if task_status:
                query["status"] = task_status.value

            count = await collection.count_documents(query)
            logger.info(f"📋 [Tasks] MongoDB 任务总数: {count}")

            cursor = collection.find(query).sort("start_time", -1).limit(limit * 2)
            tasks_from_db = []
            async for doc in cursor:
                doc.pop("_id", None)
                tasks_from_db.append(doc)

            logger.info(f"📋 [Tasks] MongoDB 返回数量: {len(tasks_from_db)}")

            # 3) 合并任务（内存优先）
            task_dict = {}

            # 先添加 MongoDB 中的任务
            for task in tasks_from_db:
                task_id = task.get("task_id")
                if task_id:
                    task_dict[task_id] = task

            # 再添加内存中的任务（覆盖 MongoDB 中的同名任务）
            for task in tasks_in_mem:
                task_id = task.get("task_id")
                if task_id:
                    task_dict[task_id] = task

            # 转换为列表并按时间排序
            merged_tasks = list(task_dict.values())
            merged_tasks.sort(
                key=lambda x: _normalize_task_sort_time(x.get("start_time") or x.get("created_at")),
                reverse=True
            )

            # 分页
            results = merged_tasks[offset:offset + limit]

            # 为结果补齐股票名称
            results = self._enrich_stock_names(results)
            logger.info(f"📋 [Tasks] 合并后返回数量: {len(results)} (内存: {len(tasks_in_mem)}, MongoDB: {count})")
            return results
        except Exception as outer_e:
            logger.error(f"❌ list_all_tasks 外层异常: {outer_e}", exc_info=True)
            return []

    async def list_user_tasks(
        self,
        user_id: str,
        status: Optional[str] = None,
        limit: int = 20,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """获取用户任务列表
        - 对于 processing 状态：优先从内存读取（实时进度）
        - 对于 completed/failed/all 状态：合并内存和 MongoDB 数据
        """
        try:
            task_status = None
            if status:
                try:
                    # 前端传递的是 "processing"，但 TaskStatus 使用的是 "running"
                    # 需要做映射转换
                    status_mapping = {
                        "processing": "running",  # 前端使用 processing，内存使用 running
                        "pending": "pending",
                        "completed": "completed",
                        "failed": "failed",
                        "cancelled": "cancelled"
                    }
                    mapped_status = status_mapping.get(status, status)
                    task_status = TaskStatus(mapped_status)
                except ValueError:
                    logger.warning(f"⚠️ [Tasks] 无效的状态值: {status}")
                    task_status = None

            # 1) 从内存读取任务
            logger.info(f"📋 [Tasks] 准备从内存读取任务: user_id={user_id}, status={status} (mapped to {task_status}), limit={limit}, offset={offset}")
            tasks_in_mem = await self.memory_manager.list_user_tasks(
                user_id=user_id,
                status=task_status,
                limit=limit * 2,  # 多读一些，后面合并去重
                offset=0  # 内存中的任务不多，全部读取
            )
            logger.info(f"📋 [Tasks] 内存返回数量: {len(tasks_in_mem)}")

            # 2) 🔧 对于 processing/running 状态，需要合并 MongoDB 数据以获取最新进度
            # 因为 graph_progress_callback 可能直接更新了 MongoDB，而内存数据可能是旧的

            # 3) 从 MongoDB 读取历史任务（用于合并或兜底）
            logger.info(f"📋 [Tasks] 从 MongoDB 读取历史任务")
            mongo_tasks: List[Dict[str, Any]] = []
            count = 0
            try:
                db = get_mongo_db()

                # user_id 可能是字符串或 ObjectId，做兼容
                uid_candidates: List[Any] = [user_id]

                # 特殊处理 admin / default 用户（固定 ObjectId）
                if str(user_id) in ('admin', 'default'):
                    try:
                        from bson import ObjectId
                        fixed_oid = '507f1f77bcf86cd799439011' if str(user_id) == 'admin' else '507f1f77bcf86cd799439010'
                        uid_candidates.append(ObjectId(fixed_oid))
                        uid_candidates.append(fixed_oid)
                    except Exception as e:
                        logger.warning(f"⚠️ [Tasks] 固定用户ObjectId创建失败: {e}")
                else:
                    # 普通用户：尝试转换为 ObjectId
                    try:
                        from bson import ObjectId
                        uid_candidates.append(ObjectId(user_id))
                        logger.debug(f"📋 [Tasks] 用户ID已转换为ObjectId: {user_id}")
                    except Exception as conv_err:
                        logger.warning(f"⚠️ [Tasks] 用户ID转换ObjectId失败，按字符串匹配: {conv_err}")

                # 兼容 user_id 与 user 两种字段名
                base_condition = {"$in": uid_candidates}
                or_conditions: List[Dict[str, Any]] = [
                    {"user_id": base_condition},
                    {"user": base_condition}
                ]
                query = {"$or": or_conditions}

                if task_status:
                    # 使用映射后的状态值（TaskStatus枚举的value）
                    query["status"] = task_status.value
                    logger.info(f"📋 [Tasks] 添加状态过滤: {task_status.value}")

                logger.info(f"📋 [Tasks] MongoDB 查询条件: {query}")
                # 读取更多数据用于合并
                cursor = db.analysis_tasks.find(query).sort("created_at", -1).limit(limit * 2)
                async for doc in cursor:
                    count += 1
                    # 兼容 user_id 或 user 字段
                    user_field_val = doc.get("user_id", doc.get("user"))
                    params = doc.get("parameters") or {}
                    result = doc.get("result", {}) if isinstance(doc.get("result"), dict) else {}
                    raw_item = {
                        "task_id": doc.get("task_id"),
                        "user_id": str(user_field_val) if user_field_val is not None else None,
                        "symbol": doc.get("symbol"),
                        "stock_code": doc.get("stock_code"),
                        "stock_symbol": doc.get("stock_symbol"),
                        "stock_name": doc.get("stock_name"),
                        "status": str(doc.get("status", "pending")),
                        "progress": int(doc.get("progress", 0) or 0),
                        "message": doc.get("message", ""),
                        "current_step": doc.get("current_step", ""),
                        "remaining_time": doc.get("remaining_time", 0),
                        "estimated_total_time": doc.get("estimated_total_time", 0),
                        "analysis_type": doc.get("analysis_type"),
                        "start_time": doc.get("started_at") or doc.get("created_at"),
                        "created_at": doc.get("created_at"),
                        "started_at": doc.get("started_at"),
                        "end_time": doc.get("completed_at"),
                        "completed_at": doc.get("completed_at"),
                        "parameters": params,
                        "entitlement_snapshot": doc.get("entitlement_snapshot"),
                        "execution_time": doc.get("execution_time"),
                        "tokens_used": doc.get("tokens_used"),
                        "result_data": result,
                    }
                    # 时间格式转为 ISO 字符串（转换为配置时区）
                    # 保持 datetime 对象，不转换为字符串
                    mongo_tasks.append(self._normalize_research_task_payload(raw_item))

                logger.info(f"📋 [Tasks] MongoDB 返回数量: {count}")
            except Exception as mongo_e:
                logger.error(f"❌ MongoDB 查询任务列表失败: {mongo_e}", exc_info=True)
                # MongoDB 查询失败，继续使用内存数据

            # 4) 合并内存和 MongoDB 数据，去重
            # 🔧 对于 processing/running 状态，优先使用 MongoDB 中的进度数据
            # 因为 graph_progress_callback 直接更新 MongoDB，而内存数据可能是旧的
            task_dict = {}

            # 先添加内存中的任务
            for task in tasks_in_mem:
                task_id = task.get("task_id")
                if task_id:
                    task_dict[task_id] = task

            # 再添加 MongoDB 中的任务
            # 对于 processing/running 状态，使用 MongoDB 中的进度数据（更新）
            # 对于其他状态，如果内存中已有，则跳过（内存优先）
            for task in mongo_tasks:
                task_id = task.get("task_id")
                if not task_id:
                    continue

                # 如果内存中已有这个任务
                if task_id in task_dict:
                    mem_task = task_dict[task_id]
                    mongo_task = task

                    # 如果是 processing/running 状态，使用 MongoDB 中的进度数据
                    if mongo_task.get("status") in ["processing", "running"]:
                        # 保留内存中的基本信息，但更新进度相关字段
                        mem_task["progress"] = mongo_task.get("progress", mem_task.get("progress", 0))
                        mem_task["message"] = mongo_task.get("message", mem_task.get("message", ""))
                        mem_task["current_step"] = mongo_task.get("current_step", mem_task.get("current_step", ""))
                        logger.debug(f"🔄 [Tasks] 更新任务进度: {task_id}, progress={mem_task['progress']}%")
                    
                    # 🔧 始终使用 MongoDB 中的时间字段（确保时区格式正确）
                    if mongo_task.get("start_time"):
                        mem_task["start_time"] = mongo_task["start_time"]
                    if mongo_task.get("end_time"):
                        mem_task["end_time"] = mongo_task["end_time"]

                    # 始终补齐 entitlement_snapshot（内存不存该字段，以 MongoDB 为准）
                    if "entitlement_snapshot" not in mem_task or mem_task.get("entitlement_snapshot") is None:
                        mem_task["entitlement_snapshot"] = mongo_task.get("entitlement_snapshot")
                else:
                    # 内存中没有，直接添加 MongoDB 中的任务
                    task_dict[task_id] = task

            # 转换为列表并按时间排序
            merged_tasks = list(task_dict.values())
            merged_tasks.sort(
                key=lambda x: _normalize_task_sort_time(x.get("start_time") or x.get("created_at")),
                reverse=True
            )

            # 分页
            results = merged_tasks[offset:offset + limit]

            # 🔥 统一处理时区信息（确保所有时间字段都有时区标识）
            from app.utils.timezone import datetime_to_utc_str

            for task in results:
                for time_field in ("start_time", "end_time", "created_at", "started_at", "completed_at"):
                    value = task.get(time_field)
                    if value:
                        # 如果是 datetime 对象
                        if hasattr(value, "isoformat"):
                            task[time_field] = datetime_to_utc_str(value)
                        # 如果是字符串且没有时区标识，假定为 UTC 并添加 Z 后缀
                        elif isinstance(value, str) and value and not value.endswith(('Z', '+08:00', '+00:00')):
                            if 'T' in value or ' ' in value:
                                task[time_field] = value.replace(' ', 'T') + 'Z'

            # 🔥 为 running 任务注入步骤详情（steps 数组）
            self._enrich_running_tasks_with_steps(results)

            # 为结果补齐股票名称
            results = self._enrich_stock_names(results)
            results = [self._normalize_research_task_payload(task) for task in results]
            logger.info(f"📋 [Tasks] 合并后返回数量: {len(results)} (内存: {len(tasks_in_mem)}, MongoDB: {count})")
            return results
        except Exception as outer_e:
            logger.error(f"❌ list_user_tasks 外层异常: {outer_e}", exc_info=True)
            return []

    async def cancel_task(self, task_id: str) -> bool:
        """取消任务并同步更新内存态与数据库态。"""
        try:
            task_in_memory = await self.memory_manager.get_task(task_id)

            db = get_mongo_db()
            terminal_statuses = ["completed", "failed", "cancelled"]
            update_result = await db.analysis_tasks.update_one(
                {
                    "task_id": task_id,
                    "status": {"$nin": terminal_statuses}
                },
                {
                    "$set": {
                        "status": "cancelled",
                        "progress": 0,
                        "message": "任务已取消",
                        "current_step": "任务已取消",
                        "updated_at": now_utc_naive(),
                        "completed_at": now_utc_naive()
                    }
                }
            )

            if task_in_memory:
                await self.memory_manager.update_task_status(
                    task_id=task_id,
                    status=TaskStatus.CANCELLED,
                    progress=0,
                    message="任务已取消",
                    current_step="任务已取消"
                )

            ok = bool(task_in_memory) or (update_result.modified_count > 0 or update_result.matched_count > 0)
            if ok:
                logger.info(f"🛑 任务已标记取消: {task_id}")
            else:
                logger.warning(f"⚠️ 取消任务失败，未找到可取消任务: {task_id}")
            return ok
        except Exception as e:
            logger.error(f"❌ 取消任务失败: {task_id} - {e}", exc_info=True)
            return False

    async def cleanup_zombie_tasks(self, max_running_hours: int = 2) -> Dict[str, Any]:
        """清理僵尸任务（长时间处于 processing/running 状态的任务）

        Args:
            max_running_hours: 最大运行时长（小时），超过此时长的任务将被标记为失败

        Returns:
            清理结果统计
        """
        try:
            # 1) 清理内存中的僵尸任务
            memory_cleaned = await self.memory_manager.cleanup_zombie_tasks(max_running_hours)

            # 2) 清理 MongoDB 中的僵尸任务
            db = get_mongo_db()
            from datetime import timedelta
            cutoff_time = now_utc_naive() - timedelta(hours=max_running_hours)

            # 查找长时间处于 processing 状态的任务
            zombie_filter = {
                "status": {"$in": ["processing", "running", "pending"]},
                "$or": [
                    {"started_at": {"$lt": cutoff_time}},
                    {"created_at": {"$lt": cutoff_time, "started_at": None}}
                ]
            }

            # 更新为失败状态
            update_result = await db.analysis_tasks.update_many(
                zombie_filter,
                {
                    "$set": {
                        "status": "failed",
                        "last_error": f"任务超时（运行时间超过 {max_running_hours} 小时）",
                        "completed_at": now_utc_naive(),
                        "updated_at": now_utc_naive()
                    }
                }
            )

            mongo_cleaned = update_result.modified_count

            logger.info(f"🧹 僵尸任务清理完成: 内存={memory_cleaned}, MongoDB={mongo_cleaned}")

            return {
                "success": True,
                "memory_cleaned": memory_cleaned,
                "mongo_cleaned": mongo_cleaned,
                "total_cleaned": memory_cleaned + mongo_cleaned,
                "max_running_hours": max_running_hours
            }

        except Exception as e:
            logger.error(f"❌ 清理僵尸任务失败: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "memory_cleaned": 0,
                "mongo_cleaned": 0,
                "total_cleaned": 0
            }

    async def get_zombie_tasks(self, max_running_hours: int = 2) -> List[Dict[str, Any]]:
        """获取僵尸任务列表（不执行清理，仅查询）

        Args:
            max_running_hours: 最大运行时长（小时）

        Returns:
            僵尸任务列表
        """
        try:
            db = get_mongo_db()
            from datetime import timedelta
            cutoff_time = now_utc_naive() - timedelta(hours=max_running_hours)

            # 查找长时间处于 processing 状态的任务
            zombie_filter = {
                "status": {"$in": ["processing", "running", "pending"]},
                "$or": [
                    {"started_at": {"$lt": cutoff_time}},
                    {"created_at": {"$lt": cutoff_time, "started_at": None}}
                ]
            }

            cursor = db.analysis_tasks.find(zombie_filter).sort("created_at", -1)
            zombie_tasks = []

            async for doc in cursor:
                task = {
                    "task_id": doc.get("task_id"),
                    "user_id": str(doc.get("user_id", doc.get("user"))),
                    "stock_code": doc.get("stock_code"),
                    "stock_name": doc.get("stock_name"),
                    "status": doc.get("status"),
                    "created_at": doc.get("created_at").isoformat() if doc.get("created_at") else None,
                    "started_at": doc.get("started_at").isoformat() if doc.get("started_at") else None,
                    "running_hours": None
                }

                # 计算运行时长
                start_time = doc.get("started_at") or doc.get("created_at")
                if start_time:
                    running_seconds = (now_utc_naive() - start_time).total_seconds()
                    task["running_hours"] = round(running_seconds / 3600, 2)

                zombie_tasks.append(task)

            logger.info(f"📋 查询到 {len(zombie_tasks)} 个僵尸任务")
            return zombie_tasks

        except Exception as e:
            logger.error(f"❌ 查询僵尸任务失败: {e}", exc_info=True)
            return []



    async def _update_task_status(
        self,
        task_id: str,
        status: AnalysisStatus,
        progress: int,
        error_message: str = None
    ):
        """更新任务状态"""
        try:
            db = get_mongo_db()
            update_data = {
                "status": status,
                "progress": progress,
                "updated_at": now_utc_naive()
            }

            if status == AnalysisStatus.PROCESSING and progress == 10:
                update_data["started_at"] = now_utc_naive()
            elif status == AnalysisStatus.COMPLETED:
                update_data["completed_at"] = now_utc_naive()
            elif status == AnalysisStatus.FAILED:
                update_data["last_error"] = error_message
                update_data["completed_at"] = now_utc_naive()

            terminal_statuses = ["completed", "failed", "cancelled"]
            query = {"task_id": task_id}
            # 终态保护：如果当前已是终态，则不允许被写回 processing
            if str(status) in [str(AnalysisStatus.PROCESSING), "processing"]:
                query["status"] = {"$nin": terminal_statuses}

            await db.analysis_tasks.update_one(
                query,
                {"$set": update_data}
            )

            logger.debug(f"📊 任务状态已更新: {task_id} -> {status} ({progress}%)")

        except Exception as e:
            logger.error(f"❌ 更新任务状态失败: {task_id} - {e}")

# 重复的 get_task_status 方法已删除，使用第469行的内存版本


# 全局服务实例
_analysis_service = None

def get_simple_analysis_service() -> SimpleAnalysisService:
    """获取分析服务实例"""
    global _analysis_service
    if _analysis_service is None:
        logger.info("🔧 [单例] 创建新的 SimpleAnalysisService 实例")
        _analysis_service = SimpleAnalysisService()
    else:
        logger.info(f"🔧 [单例] 返回现有的 SimpleAnalysisService 实例: {id(_analysis_service)}")
    return _analysis_service
