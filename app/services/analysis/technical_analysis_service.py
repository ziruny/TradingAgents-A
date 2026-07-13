"""
技术分析服务

提供技术分析功能，包括：
1. 执行技术分析（使用技术分析引擎）
2. AI 解读（可选）
3. 结果缓存
"""

import logging
import asyncio
import numpy as np
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from app.utils.timezone import now_utc_naive
from motor.motor_asyncio import AsyncIOMotorDatabase

from tradingagents.technical_analysis.engine import TechnicalAnalysisEngine
from tradingagents.technical_analysis.utils.data_loader import load_stock_data
from tradingagents.agents.technical_analyst.agent import TechnicalAnalysisAgent
from tradingagents.tools.analysis.indicators import add_all_indicators
from tradingagents.utils.market_cap_utils import (
    build_daily_basic_metric_filter,
    build_daily_price_filter,
    extract_latest_market_caps_from_daily_quote,
    merge_latest_quote_with_metrics,
)
from app.core.redis_client import get_redis_service

logger = logging.getLogger(__name__)


class TechnicalAnalysisService:
    """技术分析服务"""
    
    def __init__(
        self,
        db: AsyncIOMotorDatabase,
        config: Optional[Dict] = None
    ):
        """
        初始化服务
        
        Args:
            db: MongoDB 数据库实例
            config: 配置参数
        """
        self.db = db
        self.config = config or {}
        
        # 初始化技术分析引擎
        engine_config = self.config.get('technical_analysis', {
            'enabled_analyzers': ['candlestick', 'harmonic', 'fibonacci', 'market_structure', 'pattern', 'volume_price'],
            'analyzer_configs': {}
        })
        self.engine = TechnicalAnalysisEngine(config=engine_config)
        
        # ✅ 只标记是否启用 AI，不创建智能体（延迟创建）
        self.ai_enabled = self.config.get('ai', {}).get('enabled', False)
        self.ai_agent = None  # 延迟创建
        
        # 保存 AI 配置（用于后续创建）
        self.ai_config = self.config.get('ai', {})
        
        # 初始化 Redis 缓存
        self.cache_enabled = self.config.get('cache', {}).get('enabled', True)
        self.cache_ttl = self.config.get('cache', {}).get('ttl', 600)  # 默认10分钟
        self.redis_service = None
        
        if self.cache_enabled:
            try:
                self.redis_service = get_redis_service()
                logger.info(f"✅ Redis 缓存已启用 (TTL: {self.cache_ttl}秒)")
            except Exception as e:
                logger.warning(f"⚠️ Redis 初始化失败，缓存功能禁用: {e}")
                self.cache_enabled = False
        
        if self.ai_enabled:
            logger.info("✅ AI 功能已启用（智能体将在首次使用时创建）")
    
    async def _get_or_create_ai_agent(self) -> Optional[TechnicalAnalysisAgent]:
        """
        获取或创建 AI 智能体（延迟创建 + 动态配置）
        
        Returns:
            TechnicalAnalysisAgent 实例，如果未启用则返回 None
        """
        if not self.ai_enabled:
            return None
        
        # 如果已经创建，直接返回
        if self.ai_agent is not None:
            return self.ai_agent
        
        try:
            # 🆕 从数据库读取场景配置（从 system_configs 集合）
            config_doc = await self.db.system_configs.find_one(
                {"is_active": True},
                sort=[("version", -1)]
            )
            
            # 默认参数
            tech_params = {
                "temperature": 0.3,
                "max_tokens": 4096,
                "timeout": 300
            }
            
            # 如果有配置，使用配置中的参数
            if config_doc and "analysis_params" in config_doc:
                analysis_params = config_doc["analysis_params"]
                tech_params = analysis_params.get('technical_analysis', tech_params)
                logger.info(f"📊 从数据库加载技术分析场景参数")
            else:
                logger.info(f"📊 使用默认技术分析场景参数")
            
            # 🆕 从配置中读取模型信息
            provider = self.ai_config.get('provider', 'minimax')
            model_name = self.ai_config.get('model', 'MiniMax-M2.7')  # 🔥 修正模型名称
            api_key = self.ai_config.get('api_key')
            base_url = self.ai_config.get('base_url')
            
            # 🆕 场景配置覆盖默认配置
            temperature = tech_params.get('temperature', self.ai_config.get('temperature', 0.3))
            max_tokens = tech_params.get('max_tokens', self.ai_config.get('max_tokens', 4096))
            timeout = tech_params.get('timeout', self.ai_config.get('timeout', 300))
            
            logger.info(f"📊 技术分析场景参数: temperature={temperature}, max_tokens={max_tokens}, timeout={timeout}")
            
            # 创建智能体
            self.ai_agent = TechnicalAnalysisAgent(
                provider=provider,
                model_name=model_name,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
                api_key=api_key,
                base_url=base_url,
                disable_thinking=True  # 🆕 技术分析禁用 thinking（提高速度）
            )
            
            logger.info("✅ AI 智能体已创建（使用场景配置）")
            return self.ai_agent
            
        except Exception as e:
            logger.error(f"❌ 创建 AI 智能体失败: {e}", exc_info=True)
            return None
    
    def _convert_numpy_types(self, obj: Any) -> Any:
        """
        递归转换numpy类型为Python原生类型
        
        Args:
            obj: 要转换的对象
        
        Returns:
            转换后的对象
        """
        if isinstance(obj, np.bool_):
            return bool(obj)
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        elif isinstance(obj, dict):
            return {key: self._convert_numpy_types(value) for key, value in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [self._convert_numpy_types(item) for item in obj]
        else:
            return obj
    
    def _get_cache_key(self, stock_code: str, analyzers: Optional[List[str]], use_ai: bool) -> str:
        """
        生成缓存键
        
        Args:
            stock_code: 股票代码
            analyzers: 分析器列表
            use_ai: 是否使用 AI
        
        Returns:
            缓存键
        """
        # 如果没有指定分析器，使用 "all"
        if analyzers is None:
            analyzers_str = "all"
        else:
            analyzers_str = ','.join(sorted(analyzers))
        
        ai_flag = '1' if use_ai else '0'
        return f"ta:{stock_code}:{analyzers_str}:{ai_flag}"

    def _build_indicator_snapshot(self, stock_data) -> Dict[str, Any]:
        """从历史 OHLCV 构建最新一根K线的结构化技术指标快照。"""
        try:
            if stock_data is None or len(stock_data) == 0:
                return {}

            indicator_df = stock_data.copy()
            indicator_df = add_all_indicators(
                indicator_df,
                close_col='close',
                high_col='high',
                low_col='low',
            )

            latest = indicator_df.iloc[-1]

            def _num(key: str) -> Optional[float]:
                value = latest.get(key)
                if value is None:
                    return None
                try:
                    if np.isnan(value):
                        return None
                except Exception:
                    pass
                try:
                    return float(value)
                except Exception:
                    return None

            return {
                "current_price": _num("close"),
                "open": _num("open"),
                "high": _num("high"),
                "low": _num("low"),
                "volume": _num("volume"),
                "ma5": _num("ma5"),
                "ma10": _num("ma10"),
                "ma20": _num("ma20"),
                "ma60": _num("ma60"),
                "rsi": _num("rsi"),
                "dif": _num("macd_dif"),
                "dea": _num("macd_dea"),
                "macd": _num("macd"),
                "boll_mid": _num("boll_mid"),
                "boll_upper": _num("boll_upper"),
                "boll_lower": _num("boll_lower"),
                "data_date": stock_data.index[-1].strftime('%Y-%m-%d') if hasattr(stock_data.index[-1], 'strftime') else None,
            }
        except Exception as e:
            logger.warning(f"⚠️ 构建技术指标快照失败: {e}")
            return {}
    
    async def _get_from_cache(self, cache_key: str) -> Optional[Dict]:
        """
        从缓存获取结果
        
        Args:
            cache_key: 缓存键
        
        Returns:
            缓存的结果，如果不存在返回 None
        """
        if not self.cache_enabled or not self.redis_service:
            return None
        
        try:
            cached_data = await self.redis_service.get_json(cache_key)
            if cached_data:
                logger.info(f"✅ 从缓存获取技术分析结果: {cache_key}")
                return cached_data
        except Exception as e:
            logger.warning(f"⚠️ 从缓存获取失败: {e}")
        
        return None
    
    async def _save_to_cache(self, cache_key: str, data: Dict) -> None:
        """
        保存结果到缓存
        
        Args:
            cache_key: 缓存键
            data: 要缓存的数据
        """
        if not self.cache_enabled or not self.redis_service:
            return
        
        try:
            await self.redis_service.set_json(cache_key, data, ttl=self.cache_ttl)
            logger.info(f"✅ 保存技术分析结果到缓存: {cache_key} (TTL: {self.cache_ttl}秒)")
        except Exception as e:
            logger.warning(f"⚠️ 保存到缓存失败: {e}")
    
    async def invalidate_cache(self, stock_code: str) -> int:
        """
        使指定股票的所有缓存失效
        
        Args:
            stock_code: 股票代码
        
        Returns:
            删除的缓存数量
        """
        if not self.cache_enabled or not self.redis_service:
            return 0
        
        try:
            # 删除该股票的所有缓存
            pattern = f"ta:{stock_code}:*"
            redis = self.redis_service.redis
            
            # 使用 SCAN 命令查找匹配的键
            cursor = 0
            deleted_count = 0
            while True:
                cursor, keys = await redis.scan(cursor, match=pattern, count=100)
                if keys:
                    await redis.delete(*keys)
                    deleted_count += len(keys)
                if cursor == 0:
                    break
            
            if deleted_count > 0:
                logger.info(f"✅ 清除股票 {stock_code} 的 {deleted_count} 个缓存")
            
            return deleted_count
        except Exception as e:
            logger.warning(f"⚠️ 清除缓存失败: {e}")
            return 0
    
    async def analyze_stock(
        self,
        stock_code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        analyzers: Optional[List[str]] = None,
        use_ai: bool = True,
        analyzer_configs: Optional[Dict] = None  # 🔥 添加分析器配置参数
    ) -> Dict:
        """
        分析股票
        
        Args:
            stock_code: 股票代码（6位，如 "000001"）
            start_date: 开始日期（YYYY-MM-DD）
            end_date: 结束日期（YYYY-MM-DD）
            analyzers: 要使用的分析器列表（None 表示使用所有启用的分析器）
            use_ai: 是否使用 AI 解读
            analyzer_configs: 分析器配置参数（如 {'volume_price': {'vwap_period': 20}}）
        
        Returns:
            Dict: 分析结果，包含：
                - stock_code: 股票代码
                - analysis_date: 分析时间
                - technical_results: 技术分析结果
                - ai_report: AI 解读报告（如果启用）
                - data_date: 数据截至日期
        """
        logger.info(f"开始分析股票: {stock_code}")
        
        # 生成缓存键
        cache_key = self._get_cache_key(stock_code, analyzers, use_ai)
        
        # 尝试从缓存获取
        cached_result = await self._get_from_cache(cache_key)
        if cached_result:
            logger.info(f"✅ 使用缓存结果: {stock_code}")
            return cached_result
        
        try:
            # 1. 加载股票数据
            logger.info(f"加载股票数据: {stock_code}")
            stock_data = await load_stock_data(
                self.db,
                stock_code,
                start_date=start_date,
                end_date=end_date
            )
            
            if stock_data is None or len(stock_data) == 0:
                raise ValueError(f"股票 {stock_code} 没有数据")
            
            # 获取数据截至日期
            data_date = stock_data.index[-1].strftime('%Y-%m-%d')
            logger.info(f"数据截至日期: {data_date}")
            indicator_snapshot = self._build_indicator_snapshot(stock_data)
            
            # 2. 执行技术分析
            logger.info(f"执行技术分析，使用分析器: {analyzers or '全部'}")
            # 🔥 传递analyzer_configs到引擎
            technical_results = self.engine.analyze(
                stock_data, 
                analyzers=analyzers,
                analyzer_configs=analyzer_configs  # 🔥 传递配置参数
            )
            
            # 转换为字典格式
            technical_results_dict = {}
            for analyzer_name, result in technical_results.items():
                technical_results_dict[analyzer_name] = {
                    'theory_type': result.theory_type,
                    'signals': [
                        {
                            'type': s.type,
                            'strength': s.strength,
                            'description': s.description,
                            'position': s.position,
                            'timestamp': s.timestamp if isinstance(s.timestamp, str) else None,
                            'pattern_points': s.pattern_points,  # 形态关键点
                            'theory_type': result.theory_type  # 🔥 添加理论类型（用于前端过滤）
                        }
                        for s in result.signals
                    ],
                    'summary': result.summary,
                    'key_levels': result.key_levels,
                    'metadata': self._convert_numpy_types(result.metadata),  # 🔥 转换numpy类型
                    'confidence': result.confidence
                }
            
            # 3. AI 解读（可选）
            ai_report = None
            if use_ai and self.ai_enabled:
                try:
                    logger.info("调用 AI 解读...")
                    
                    # ✅ 动态获取或创建智能体
                    ai_agent = await self._get_or_create_ai_agent()
                    
                    if ai_agent:
                        ai_report_obj = await ai_agent.interpret_technical_analysis(technical_results)
                        
                        # 转换为字典
                        ai_report = {
                            'summary': ai_report_obj.summary,
                            'signals': [
                                {
                                    'signal_type': s.signal_type,
                                    'strength': s.strength,
                                    'explanation': s.explanation,
                                    'importance': s.importance
                                }
                                for s in ai_report_obj.signals
                            ],
                            'trend': ai_report_obj.trend,
                            'key_levels': ai_report_obj.key_levels,
                            'beginner_advice': ai_report_obj.beginner_advice,
                            'generated_at': ai_report_obj.generated_at.isoformat(),
                            'model_used': ai_report_obj.model_used
                        }
                        logger.info("✅ AI 解读完成")
                    else:
                        logger.warning("⚠️ AI 智能体创建失败，跳过 AI 解读")
                except Exception as e:
                    logger.error(f"AI 解读失败: {e}", exc_info=True)
                    ai_report = None
            
            # 4. 构建结果
            result = {
                'stock_code': stock_code,
                'analysis_date': now_utc_naive().isoformat(),
                'data_date': data_date,
                'indicator_snapshot': indicator_snapshot,
                'technical_results': technical_results_dict,
                'ai_report': ai_report
            }
            
            # 5. 保存到缓存
            await self._save_to_cache(cache_key, result)
            
            logger.info(f"✅ 股票 {stock_code} 分析完成")
            return result
            
        except Exception as e:
            logger.error(f"分析股票 {stock_code} 失败: {e}", exc_info=True)
            raise
    
    def get_available_analyzers(self) -> List[str]:
        """
        获取可用的分析器列表
        
        Returns:
            List[str]: 分析器名称列表
        """
        return self.engine.get_available_analyzers()

    async def comprehensive_analyze_stock(
        self,
        stock_code: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        analyzers: Optional[List[str]] = None,
        include_fundamental: bool = True,
        include_sentiment: bool = True
    ) -> Dict:
        """
        综合分析股票（Stage 2）
        
        整合技术分析、基本面数据、情绪面数据，给出全面的投资建议。
        
        Args:
            stock_code: 股票代码（6位，如 "000001"）
            start_date: 开始日期（YYYY-MM-DD）
            end_date: 结束日期（YYYY-MM-DD）
            analyzers: 要使用的分析器列表（None 表示使用所有启用的分析器）
            include_fundamental: 是否包含基本面数据
            include_sentiment: 是否包含情绪面数据
        
        Returns:
            Dict: 综合分析结果，包含：
                - stock_code: 股票代码
                - analysis_date: 分析时间
                - technical_results: 技术分析结果
                - fundamental_data: 基本面数据（如果启用）
                - sentiment_data: 情绪面数据（如果启用）
                - comprehensive_report: AI 综合分析报告
                - data_date: 数据截至日期
        """
        logger.info(f"开始综合分析股票: {stock_code}")
        
        if not self.ai_enabled:
            raise ValueError("AI 功能未启用，无法执行综合分析")
        
        try:
            # ✅ 动态获取或创建智能体
            ai_agent = await self._get_or_create_ai_agent()
            if not ai_agent:
                raise ValueError("AI 智能体创建失败")
            
            # 1. 执行技术分析（包含基础指标和高级技术分析）
            logger.info("步骤 1/4: 执行技术分析...")
            tech_result = await self.analyze_stock(
                stock_code=stock_code,
                start_date=start_date,
                end_date=end_date,
                analyzers=analyzers,
                use_ai=False  # 不需要 Stage 1 解读
            )
            
            # 2. 获取基本面数据（从 stock_daily_quotes 集合）
            fundamental_data = None
            if include_fundamental:
                logger.info("步骤 2/4: 获取基本面数据...")
                fundamental_data = await self._get_fundamental_data(stock_code)
            
            # 3. 获取情绪面数据（从 sentiment_analysis 集合）
            sentiment_data = None
            if include_sentiment:
                logger.info("步骤 3/4: 获取情绪面数据...")
                sentiment_data = await self._get_sentiment_data(stock_code)
            
            # 4. 调用 AI 综合分析
            logger.info("步骤 4/4: 调用 AI 综合分析...")
            
            # 直接使用技术分析结果（包含高级技术分析）
            technical_results_for_ai = {
                'indicators': tech_result.get('indicator_snapshot', {}) or {},
                'score': {},
                'recommendation_summary': '',
                'advanced_technical_analysis': tech_result['technical_results']
            }
            
            # 获取当前价格（从技术分析结果中）
            current_price = (tech_result.get('indicator_snapshot') or {}).get('current_price')
            
            # 调用 AI 综合分析（使用异步方法）
            comprehensive_report_obj = await ai_agent.comprehensive_analysis(
                technical_results=technical_results_for_ai,
                fundamental_data=fundamental_data,
                sentiment_data=sentiment_data,
                current_price=current_price
            )
            
            # 转换为字典
            comprehensive_report = {
                'score': comprehensive_report_obj.score,
                'recommendation': comprehensive_report_obj.recommendation,
                'confidence': comprehensive_report_obj.confidence,
                'reasons': comprehensive_report_obj.reasons,
                'entry_point': comprehensive_report_obj.entry_point,
                'target_price': comprehensive_report_obj.target_price,
                'stop_loss': comprehensive_report_obj.stop_loss,
                'risk_warnings': comprehensive_report_obj.risk_warnings,
                'holding_period': comprehensive_report_obj.holding_period,
                'technical_score': comprehensive_report_obj.technical_score,
                'fundamental_score': comprehensive_report_obj.fundamental_score,
                'sentiment_score': comprehensive_report_obj.sentiment_score,
                'conflicts': comprehensive_report_obj.conflicts,
                'conflict_resolution': comprehensive_report_obj.conflict_resolution,
                'generated_at': comprehensive_report_obj.generated_at.isoformat(),
                'model_used': comprehensive_report_obj.model_used
            }
            
            logger.info("✅ AI 综合分析完成")
            
            # 5. 构建结果
            result = {
                'stock_code': stock_code,
                'analysis_date': now_utc_naive().isoformat(),
                'data_date': tech_result['data_date'],
                'technical_results': tech_result['technical_results'],
                'fundamental_data': fundamental_data,
                'sentiment_data': sentiment_data,
                'comprehensive_report': comprehensive_report
            }
            
            logger.info(f"✅ 股票 {stock_code} 综合分析完成")
            return result
            
        except Exception as e:
            logger.error(f"综合分析股票 {stock_code} 失败: {e}", exc_info=True)
            raise
    
    async def _get_fundamental_data(self, stock_code: str) -> Optional[Dict]:
        """
        获取基本面数据
        
        从 stock_daily_quotes 集合获取最新的市值、PE、PB 等数据。
        
        Args:
            stock_code: 股票代码
        
        Returns:
            Optional[Dict]: 基本面数据
        """
        try:
            latest_daily_doc = await self.db.stock_daily_quotes.find_one(
                {'symbol': stock_code, **build_daily_price_filter()},
                sort=[('trade_date', -1)],
                projection={
                    'trade_date': 1,
                    'close': 1,
                    'pct_chg': 1,
                    '_id': 0
                }
            )
            latest_metrics_doc = await self.db.stock_daily_quotes.find_one(
                {'symbol': stock_code, **build_daily_basic_metric_filter()},
                sort=[('trade_date', -1)],
                projection={
                    'trade_date': 1,
                    'total_mv': 1,
                    'circ_mv': 1,
                    'pe': 1,
                    'pe_ttm': 1,
                    'pb': 1,
                    'pb_mrq': 1,
                    'turnover_rate': 1,
                    '_id': 0
                }
            )
            doc = merge_latest_quote_with_metrics(latest_daily_doc, latest_metrics_doc)
            
            if doc:
                market_caps = extract_latest_market_caps_from_daily_quote(doc)
                return {
                    'total_mv': market_caps.get('total_mv_wan'),
                    'circ_mv': market_caps.get('circ_mv_wan'),
                    'pe': doc.get('pe'),
                    'pe_ttm': doc.get('pe_ttm'),
                    'pb': doc.get('pb_mrq') if doc.get('pb_mrq') is not None else doc.get('pb'),
                    'turnover_rate': doc.get('turnover_rate'),
                    'market_cap_trade_date': market_caps.get('trade_date'),
                    'market_cap_source': market_caps.get('source'),
                }
            
            return None
            
        except Exception as e:
            logger.error(f"获取基本面数据失败: {e}", exc_info=True)
            return None
    
    async def _get_sentiment_data(self, stock_code: str) -> Optional[Dict]:
        """
        获取情绪面数据
        
        从 sentiment_analysis 集合获取最新的情绪分析数据。
        
        Args:
            stock_code: 股票代码
        
        Returns:
            Optional[Dict]: 情绪面数据
        """
        try:
            # 查询最新的情绪分析数据
            doc = await self.db.sentiment_analysis.find_one(
                {'stock_code': stock_code},
                sort=[('analysis_date', -1)],
                projection={
                    'sentiment_score': 1,
                    'sentiment_label': 1,
                    'news_summary': 1,
                    'heat_index': 1,
                    '_id': 0
                }
            )
            
            if doc:
                return {
                    'sentiment_score': doc.get('sentiment_score'),
                    'sentiment_label': doc.get('sentiment_label'),
                    'news_summary': doc.get('news_summary'),
                    'heat_index': doc.get('heat_index')
                }
            
            return None
            
        except Exception as e:
            logger.error(f"获取情绪面数据失败: {e}", exc_info=True)
            return None
