"""
统一分析引擎核心

薄编排层：组合三个维度构建器，计算综合评分，提供快速扫描和批量扫描能力。
不包含分析逻辑，所有分析能力来自现有服务。
"""

import json
import logging
import asyncio
from typing import Optional, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.unified_analysis import (
    UnifiedStockProfile,
    CompositeScore,
    SentimentDimension,
    FundamentalDimension,
    TechnicalDimension,
    DeepAnalysisResult,
)
from app.services.engine.dimension_builders import (
    SentimentDimensionBuilder,
    FundamentalDimensionBuilder,
    TechnicalDimensionBuilder,
)
from app.services.engine.deep_analysis_orchestrator import DeepAnalysisOrchestrator

logger = logging.getLogger(__name__)

# 默认综合评分权重（舆情不参与加权，仅作信息展示）
DEFAULT_WEIGHTS = {"fundamental": 0.5, "technical": 0.5}

# Redis 缓存配置
CACHE_TTL = 300  # 5分钟
CACHE_KEY_PREFIX = "engine:quick-scan:v2:"


class UnifiedAnalysisEngine:
    """统一分析引擎"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.sentiment_builder = SentimentDimensionBuilder(db)
        self.fundamental_builder = FundamentalDimensionBuilder(db)
        self.technical_builder = TechnicalDimensionBuilder(db)
        self.deep_orchestrator = DeepAnalysisOrchestrator(db)
        self._cache = None  # lazy init

    async def _get_cache(self) -> Optional[Any]:
        """惰性初始化 Redis 客户端"""
        if self._cache is None:
            try:
                from app.core.redis_client import redis_client as _r
                self._cache = _r
            except Exception:
                self._cache = False  # Redis 不可用
        return self._cache if self._cache else None

    async def _cache_get(self, key: str) -> Optional[Dict]:
        """读取缓存"""
        r = await self._get_cache()
        if not r:
            return None
        try:
            val = await r.get(f"{CACHE_KEY_PREFIX}{key}")
            return json.loads(val) if val else None
        except Exception:
            return None

    async def _cache_set(self, key: str, data: Dict):
        """写入缓存"""
        r = await self._get_cache()
        if not r:
            return
        try:
            await r.setex(f"{CACHE_KEY_PREFIX}{key}", CACHE_TTL, json.dumps(data, ensure_ascii=False))
        except Exception:
            pass

    async def _cache_invalidate(self, key: str):
        """清除缓存"""
        r = await self._get_cache()
        if not r:
            return
        try:
            await r.delete(f"{CACHE_KEY_PREFIX}{key}")
        except Exception:
            pass

    async def quick_scan(
        self,
        stock_code: str,
        dimensions: Optional[Dict[str, bool]] = None,
        weights: Optional[Dict[str, float]] = None,
    ) -> UnifiedStockProfile:
        """
        快速扫描：返回融合舆情/基本面/技术面的三维画像

        各维度独立容错，单个维度失败不影响其他维度。
        结果缓存 5 分钟，Redis 不可用时自动降级为实时查询。
        """
        # 尝试从缓存读取
        cached = await self._cache_get(stock_code)
        if cached:
            return UnifiedStockProfile(**cached)

        dim_flags = dimensions or {"sentiment": True, "fundamental": True, "technical": True}
        w = weights or DEFAULT_WEIGHTS

        # 并行构建三个维度
        tasks = {}
        if dim_flags.get("sentiment", True):
            tasks["sentiment"] = self.sentiment_builder.build(stock_code)
        if dim_flags.get("fundamental", True):
            tasks["fundamental"] = self.fundamental_builder.build(stock_code)
        if dim_flags.get("technical", True):
            tasks["technical"] = self.technical_builder.build(stock_code)

        results = {}
        if tasks:
            keys = list(tasks.keys())
            values = await asyncio.gather(*tasks.values(), return_exceptions=True)
            for key, val in zip(keys, values):
                if isinstance(val, Exception):
                    logger.error(f"维度 {key} 构建异常 ({stock_code}): {val}")
                else:
                    results[key] = val

        sentiment = results.get("sentiment")
        fundamental = results.get("fundamental")
        technical = results.get("technical")

        # 从基本面获取股票名称和行业
        stock_name = fundamental.stock_name if fundamental else ""
        industry = fundamental.industry if fundamental else ""

        # 计算综合评分
        composite = self._compute_composite(sentiment, fundamental, technical, w)

        # 数据新鲜度描述
        freshness = self._describe_freshness(sentiment, fundamental, technical)

        profile = UnifiedStockProfile(
            stock_code=stock_code,
            stock_name=stock_name,
            industry=industry,
            sentiment=sentiment,
            fundamental=fundamental,
            technical=technical,
            composite=composite,
            data_freshness=freshness,
        )

        # 异步写入缓存（不阻塞）
        asyncio.ensure_future(self._cache_set(stock_code, profile.model_dump()))

        return profile

    def _compute_composite(
        self,
        sentiment: Optional[SentimentDimension],
        fundamental: Optional[FundamentalDimension],
        technical: Optional[TechnicalDimension],
        weights: Dict[str, float],
    ) -> CompositeScore:
        """计算二维加权综合评分（舆情仅展示，不参与加权）"""
        s_score = sentiment.score if sentiment else 0.0
        f_score = self._fundamental_to_score(fundamental)
        t_score = technical.composite_score if technical else 0.0

        # 只用有数据的维度参与加权（基本面 + 技术面）
        active_weights = {}
        if fundamental:
            active_weights["fundamental"] = weights.get("fundamental", 0.5)
        if technical:
            active_weights["technical"] = weights.get("technical", 0.5)

        total_weight = sum(active_weights.values())
        if total_weight <= 0:
            return CompositeScore(sentiment_score=round(s_score, 1))

        overall = 0.0
        if "fundamental" in active_weights:
            overall += f_score * active_weights["fundamental"] / total_weight
        if "technical" in active_weights:
            overall += t_score * active_weights["technical"] / total_weight

        return CompositeScore(
            overall=round(overall, 1),
            sentiment_score=round(s_score, 1),
            fundamental_score=round(f_score, 1),
            technical_score=round(t_score, 1),
            recommendation=self._score_to_recommendation(overall),
            weights=weights,
        )

    @staticmethod
    def _fundamental_to_score(fundamental: Optional[FundamentalDimension]) -> float:
        """
        基本面 → 0-100 评分

        优先使用维度构建器计算的评分（Piotroski F-Score / 估值分位），
        否则降级为简单启发式。
        """
        if not fundamental:
            return 0.0

        # F-Score 或估值分位已在 builder 中计算
        if fundamental.scoring_method in ("piotroski", "valuation_percentile"):
            if fundamental.fscore_total is not None:
                return fundamental.fscore_total

        # 兜底：简单启发式
        score = 60.0
        chg = fundamental.change_percent or 0.0
        score += max(-20, min(20, chg * 2))

        pe = fundamental.pe_ttm or fundamental.pe
        if pe is not None and pe > 0:
            if pe < 15:
                score += 5
            elif pe < 30:
                score += 0
            elif pe < 60:
                score -= 5
            else:
                score -= 10

        return max(0, min(100, score))

    @staticmethod
    def _score_to_recommendation(score: float) -> str:
        if score >= 80:
            return "强烈推荐"
        elif score >= 70:
            return "推荐"
        elif score >= 60:
            return "关注"
        elif score >= 50:
            return "观望"
        else:
            return "不推荐"

    @staticmethod
    def _describe_freshness(
        sentiment: Optional[SentimentDimension],
        fundamental: Optional[FundamentalDimension],
        technical: Optional[TechnicalDimension],
    ) -> str:
        parts = []
        if sentiment and sentiment.data_date:
            parts.append(f"舆情:{sentiment.data_date[:10]}")
        if fundamental and fundamental.data_date:
            parts.append(f"行情:{fundamental.data_date}")
        if technical and technical.data_date:
            parts.append(f"技术:{technical.data_date}")
        return " | ".join(parts) if parts else "暂无数据"

    # ========= 深度分析 =========

    async def deep_analysis(
        self,
        stock_code: str,
        analysis_mode: str = "comprehensive",
        user_id: str = "default",
        parameters: Optional[Dict[str, Any]] = None,
    ) -> DeepAnalysisResult:
        """
        提交深度分析任务

        先执行快速扫描获取画像，再提交异步深度分析任务。
        """
        # 快速画像
        quick_profile = await self.quick_scan(stock_code)

        # 提交深度分析
        result = await self.deep_orchestrator.orchestrate(
            stock_code=stock_code,
            analysis_mode=analysis_mode,
            user_id=user_id,
            parameters=parameters,
        )

        return DeepAnalysisResult(
            task_id=result["task_id"],
            stock_code=stock_code,
            stock_name=quick_profile.stock_name,
            status=result["status"],
            analysis_mode=analysis_mode,
            quick_profile=quick_profile,
        )

    async def get_deep_status(self, task_id: str) -> Optional[Dict[str, Any]]:
        """查询深度分析任务状态"""
        return await self.deep_orchestrator.get_status(task_id)

    # ========= 概念搜索（返回基础股票列表，不含画像） =========

    async def concept_to_stocks(
        self,
        concept: str,
        max_results: int = 20,
    ) -> Dict[str, Any]:
        """
        概念搜索：输入概念/关键词，返回关联股票基础列表

        搜索策略：
        1. 在 hot_spot_sentiment 的行业影响数据中匹配 AI 行业名
        2. 获取关联的标准行业，查询 stock_basic_info
        3. 回退：直接在 stock_basic_info 的 industry 和 name 字段模糊搜索

        返回基础股票信息（不含画像），用户点击个股后调用 quick_scan。
        """
        matched_codes = set()
        matched_industries = []

        # 策略1：从舆情行业影响数据中匹配
        sentiment_industries = await self._search_sentiment_industries(concept)
        if sentiment_industries:
            matched_industries = sentiment_industries
            for industry in sentiment_industries:
                codes = await self._get_industry_stock_codes(industry)
                matched_codes.update(codes)

        # 策略2：直接在 stock_basic_info 模糊搜索（回退）
        if len(matched_codes) < max_results:
            basic_codes = await self._search_basic_info(concept)
            matched_codes.update(basic_codes)

        if not matched_codes:
            return {
                "concept": concept,
                "matched_industries": matched_industries,
                "stocks": [],
                "total": 0,
            }

        codes_list = list(matched_codes)[:max_results]

        # 只返回基础信息
        stocks = []
        cursor = self.db.stock_basic_info.find(
            {"code": {"$in": codes_list}},
            {"code": 1, "name": 1, "industry": 1, "_id": 0},
        )
        async for doc in cursor:
            stocks.append({
                "stock_code": doc.get("code", ""),
                "stock_name": doc.get("name", ""),
                "industry": doc.get("industry", ""),
            })

        return {
            "concept": concept,
            "matched_industries": matched_industries,
            "stocks": stocks,
            "total": len(stocks),
        }

    async def _search_sentiment_industries(self, concept: str) -> list[str]:
        """在 hot_spot_sentiment 的行业影响数据中搜索匹配的 AI 行业"""
        try:
            latest = await self.db.hot_spot_sentiment.find_one(
                {"analysis_type": "global", "status": "completed"},
                sort=[("analyzed_at", -1)],
            )
            if not latest or not latest.get("report"):
                return []

            industries = []
            for item in latest["report"].get("industry_impact", []):
                ai_name = item.get("industry", "")
                if concept in ai_name or ai_name in concept:
                    # 获取关联的标准行业
                    for std in item.get("related_standard_industries", []):
                        name = std.get("industry", "")
                        if name:
                            industries.append(name)

            return list(set(industries))
        except Exception as e:
            logger.error(f"搜索舆情行业失败: {e}")
            return []

    async def _get_industry_stock_codes(self, industry: str) -> list[str]:
        """获取行业下的股票代码"""
        try:
            cursor = self.db.stock_basic_info.find(
                {"industry": industry, "list_status": "L"},
                {"code": 1, "_id": 0},
            )
            docs = await cursor.to_list(length=200)
            return [d["code"] for d in docs if d.get("code")]
        except Exception:
            return []

    async def _search_basic_info(self, concept: str) -> list[str]:
        """在 stock_basic_info 的 industry 和 name 字段模糊搜索"""
        try:
            regex = {"$regex": concept, "$options": "i"}
            cursor = self.db.stock_basic_info.find(
                {"$or": [{"industry": regex}, {"name": regex}], "list_status": "L"},
                {"code": 1, "_id": 0},
            ).limit(200)
            docs = await cursor.to_list(length=200)
            return [d["code"] for d in docs if d.get("code")]
        except Exception:
            return []
