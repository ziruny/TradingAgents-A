"""
三维维度构建器

从 MongoDB 读取原始数据，构建 SentimentDimension / FundamentalDimension / TechnicalDimension。
各构建器独立容错，单个维度失败不影响其他维度。
"""

import logging
import math
from typing import Optional, Dict, Any, List
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.unified_analysis import (
    SentimentDimension,
    FundamentalDimension,
    FScoreCriterion,
    TechnicalDimension,
    AnalysisSource,
)
from tradingagents.utils.market_cap_utils import (
    build_daily_price_filter,
    build_daily_basic_metric_filter,
    extract_latest_market_caps_from_daily_quote,
    extract_latest_quote_metrics,
    merge_latest_quote_with_metrics,
)

logger = logging.getLogger(__name__)


class SentimentDimensionBuilder:
    """
    舆情维度构建器 - 行业级数据

    数据流：
    stock_basic_info.industry
      → hot_spot_sentiment.report.industry_impact[].related_standard_industries
      → 匹配到的行业影响数据
    """

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db

    async def build(self, stock_code: str) -> Optional[SentimentDimension]:
        try:
            # Step 1: 获取股票所属标准行业
            stock_info = await self.db.stock_basic_info.find_one(
                {"code": stock_code},
                {"industry": 1, "_id": 0}
            )
            if not stock_info or not stock_info.get("industry"):
                logger.debug(f"股票 {stock_code} 无行业信息，跳过舆情维度")
                return None

            stock_industry = stock_info["industry"]

            # Step 2: 获取最新的全局舆情分析报告
            latest_report = await self.db.hot_spot_sentiment.find_one(
                {"analysis_type": "global", "status": "completed"},
                sort=[("analyzed_at", -1)]
            )
            if not latest_report or not latest_report.get("report"):
                logger.debug("无全局舆情分析报告")
                return None

            report = latest_report["report"]
            industry_impact = report.get("industry_impact", [])
            analyzed_at = latest_report.get("analyzed_at")

            # Step 3: 在 industry_impact 中查找匹配的标准行业
            for ai_item in industry_impact:
                related_standards = ai_item.get("related_standard_industries", [])
                for standard in related_standards:
                    if standard.get("industry") == stock_industry:
                        return SentimentDimension(
                            score=float(ai_item.get("impact_score", 0)),
                            sentiment=ai_item.get("sentiment", "neutral"),
                            event_count=int(ai_item.get("event_count", 0)),
                            keywords=ai_item.get("key_drivers", []),
                            summary=standard.get("reasoning", ""),
                            ai_industry=ai_item.get("industry", ""),
                            matched_industry=stock_industry,
                            confidence=float(standard.get("confidence", 0)),
                            source=AnalysisSource.CACHE,
                            data_date=str(analyzed_at) if analyzed_at else None,
                        )

            logger.debug(f"股票 {stock_code} 行业 '{stock_industry}' 未命中舆情数据")
            return None

        except Exception as e:
            logger.error(f"构建舆情维度失败 ({stock_code}): {e}", exc_info=True)
            return None


class FundamentalDimensionBuilder:
    """
    基本面维度构建器 - 个股级数据

    数据源：
    - stock_basic_info：名称、行业、市场等静态信息
    - stock_daily_quotes：最新价格、市值、估值、换手率等时间敏感指标
    - stock_financial_data：F-Score 所需财务报表数据

    评分链路：
    1. Piotroski F-Score (8项版) — 需要≥4项可计算
    2. PE/PB 行业分位法 — F-Score不可用时
    3. 简单启发式
    """

    # F-Score 8项指标定义
    FSCORE_CRITERIA = [
        ("roa_positive", "ROA > 0", "总资产收益率"),
        ("cfo_positive", "经营现金流 > 0", "经营活动现金流"),
        ("roa_increasing", "ROA 同比上升", "盈利能力改善"),
        ("accrual_quality", "现金流 > 净利润", "盈利质量"),
        ("leverage_decreasing", "负债率同比下降", "财务杠杆降低"),
        ("liquidity_increasing", "流动比率同比上升", "流动性改善"),
        ("margin_increasing", "毛利率同比上升", "经营效率改善"),
        ("turnover_increasing", "资产周转率同比上升", "资产效率提升"),
    ]

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db

    async def build(self, stock_code: str) -> Optional[FundamentalDimension]:
        try:
            # Step 1: 获取基础信息
            basic_info = await self.db.stock_basic_info.find_one({"code": stock_code})
            if not basic_info:
                logger.debug(f"股票 {stock_code} 无基础信息")
                return None

            # Step 2: 获取最新行情/日指标数据
            latest_quote = await self._get_latest_quote(stock_code)
            price = latest_quote.get("price")
            change_pct = latest_quote.get("change_pct")
            turnover = latest_quote.get("turnover")
            trade_date = latest_quote.get("trade_date")

            # 最新市值唯一取自 stock_daily_quotes 最新 trade_date，单位固定为万元。
            market_caps = extract_latest_market_caps_from_daily_quote(latest_quote)
            latest_metrics = extract_latest_quote_metrics(latest_quote)

            base_fields = dict(
                stock_name=basic_info.get("name", ""),
                industry=basic_info.get("industry", ""),
                market=basic_info.get("market", ""),
                total_mv=market_caps.get("total_mv_wan"),
                circ_mv=market_caps.get("circ_mv_wan"),
                pe=latest_metrics.get("pe"),
                pe_ttm=latest_metrics.get("pe_ttm"),
                pb=latest_metrics.get("pb"),
                current_price=price,
                change_percent=change_pct,
                turnover_rate=latest_metrics.get("turnover_rate") if latest_metrics.get("turnover_rate") is not None else turnover,
                source=AnalysisSource.CACHE,
                data_date=trade_date,
            )

            # Step 3: 尝试 F-Score
            fscore_result = await self._try_fscore(stock_code)
            if fscore_result:
                return FundamentalDimension(**base_fields, **fscore_result)

            # Step 4: PE/PB 行业分位
            percentile_result = await self._try_valuation_percentile(basic_info, latest_quote)
            if percentile_result:
                return FundamentalDimension(**base_fields, **percentile_result)

            # Step 5: 简单启发式（不做额外计算，前端用 useCompositeScore）
            return FundamentalDimension(**base_fields, scoring_method="heuristic")

        except Exception as e:
            logger.error(f"构建基本面维度失败 ({stock_code}): {e}", exc_info=True)
            return None

    # ============ F-Score ============

    async def _try_fscore(self, stock_code: str) -> Optional[dict]:
        """尝试计算 Piotroski F-Score，返回评分结果或 None（数据不足）"""
        try:
            records = await self.db.stock_financial_data.find(
                {"code": stock_code}
            ).sort("report_period", -1).to_list(length=2)

            if len(records) < 2:
                logger.debug(f"{stock_code}: 财务数据不足2期，无法计算F-Score")
                return None

            curr, prior = records[0], records[1]
            criteria = self._compute_fscore_criteria(curr, prior)
            computable = [c for c in criteria if c["computable"]]

            if len(computable) < 4:
                logger.debug(f"{stock_code}: F-Score 仅{len(computable)}项可计算，降级")
                return None

            passed = sum(1 for c in computable if c["passed"])
            total = len(computable)
            score = round(passed / total * 100, 1)

            return dict(
                scoring_method="piotroski",
                fscore_total=round(score, 1),
                fscore_computable=total,
                fscore_criteria=[
                    FScoreCriterion(
                        name=c["name"], passed=c["passed"],
                        computable=c["computable"],
                        value=c.get("value"), prior_value=c.get("prior_value"),
                    )
                    for c in criteria
                ],
                fscore_report_period=curr.get("report_period"),
                # score 通过 composite 传递，这里先不设
            )
        except Exception as e:
            logger.error(f"F-Score 计算异常 ({stock_code}): {e}")
            return None

    def _compute_fscore_criteria(self, curr: dict, prior: dict) -> List[dict]:
        """计算 8 项 F-Score 指标"""
        results = []

        # 辅助：安全取值
        def _val(d: dict, field: str):
            return d.get(field) if d.get(field) is not None else None

        def _ratio(numerator: Optional[float], denominator: Optional[float]) -> Optional[float]:
            if numerator is None or denominator is None or denominator == 0:
                return None
            return numerator / denominator * 100

        # 1. ROA > 0（优先直接字段，其次 net_income/total_assets）
        roa = _val(curr, "roa")
        roa_prior = _val(prior, "roa")
        if roa is None:
            roa = _ratio(_val(curr, "net_income"), _val(curr, "total_assets"))
        if roa_prior is None:
            roa_prior = _ratio(_val(prior, "net_income"), _val(prior, "total_assets"))
        results.append(dict(
            key="roa_positive", name="ROA > 0", desc="总资产收益率",
            passed=roa is not None and roa > 0, computable=roa is not None,
            value=roa, prior_value=roa_prior,
        ))

        # 2. 经营现金流 > 0
        cfo = _val(curr, "n_cashflow_act")
        results.append(dict(
            key="cfo_positive", name="经营现金流 > 0", desc="经营活动现金流",
            passed=cfo is not None and cfo > 0, computable=cfo is not None,
            value=cfo,
        ))

        # 3. ΔROA > 0
        roa_inc = None
        if roa is not None and roa_prior is not None:
            roa_inc = roa > roa_prior
        results.append(dict(
            key="roa_increasing", name="ROA 同比上升", desc="盈利能力改善",
            passed=roa_inc is True, computable=roa_inc is not None,
            value=roa, prior_value=roa_prior,
        ))

        # 4. 现金流 > 净利润（盈利质量）
        ni = _val(curr, "net_income")
        accrual_quality = None
        if cfo is not None and ni is not None:
            accrual_quality = cfo > ni
        results.append(dict(
            key="accrual_quality", name="现金流 > 净利润", desc="盈利质量",
            passed=accrual_quality is True, computable=accrual_quality is not None,
            value=cfo, prior_value=ni,
        ))

        # 5. 资产负债率同比下降
        debt = _val(curr, "debt_to_assets")
        debt_prior = _val(prior, "debt_to_assets")
        lev_dec = None
        if debt is not None and debt_prior is not None:
            lev_dec = debt < debt_prior
        results.append(dict(
            key="leverage_decreasing", name="负债率同比下降", desc="财务杠杆降低",
            passed=lev_dec is True, computable=lev_dec is not None,
            value=debt, prior_value=debt_prior,
        ))

        # 6. 流动比率同比上升
        cr = _val(curr, "current_ratio")
        cr_prior = _val(prior, "current_ratio")
        if cr is None:
            cr = _ratio(_val(curr, "total_cur_assets"), _val(curr, "total_cur_liab"))
        if cr_prior is None:
            cr_prior = _ratio(_val(prior, "total_cur_assets"), _val(prior, "total_cur_liab"))
        liq_inc = None
        if cr is not None and cr_prior is not None:
            liq_inc = cr > cr_prior
        results.append(dict(
            key="liquidity_increasing", name="流动比率同比上升", desc="流动性改善",
            passed=liq_inc is True, computable=liq_inc is not None,
            value=cr, prior_value=cr_prior,
        ))

        # 7. 毛利率同比上升
        gm = _val(curr, "gross_margin")
        gm_prior = _val(prior, "gross_margin")
        if gm is None:
            rev_c = _val(curr, "revenue")
            cost_c = _val(curr, "oper_cost")
            gm = ((rev_c - cost_c) / rev_c * 100) if rev_c and cost_c and rev_c != 0 else None
        if gm_prior is None:
            rev_p = _val(prior, "revenue")
            cost_p = _val(prior, "oper_cost")
            gm_prior = ((rev_p - cost_p) / rev_p * 100) if rev_p and cost_p and rev_p != 0 else None
        gm_inc = None
        if gm is not None and gm_prior is not None:
            gm_inc = gm > gm_prior
        results.append(dict(
            key="margin_increasing", name="毛利率同比上升", desc="经营效率改善",
            passed=gm_inc is True, computable=gm_inc is not None,
            value=gm, prior_value=gm_prior,
        ))

        # 8. 资产周转率同比上升
        at = _ratio(_val(curr, "revenue"), _val(curr, "total_assets"))
        at_prior = _ratio(_val(prior, "revenue"), _val(prior, "total_assets"))
        at_inc = None
        if at is not None and at_prior is not None:
            at_inc = at > at_prior
        results.append(dict(
            key="turnover_increasing", name="资产周转率同比上升", desc="资产效率提升",
            passed=at_inc is True, computable=at_inc is not None,
            value=at, prior_value=at_prior,
        ))

        return results

    # ============ 估值分位法 ============

    async def _try_valuation_percentile(self, basic_info: dict, latest_quote: Optional[dict] = None) -> Optional[dict]:
        """PE/PB 行业分位法：用同行业股票的 PE/PB 排名给出评分"""
        try:
            industry = basic_info.get("industry", "")
            latest_metrics = extract_latest_quote_metrics(latest_quote)
            pe = latest_metrics.get("pe_ttm") or latest_metrics.get("pe")
            pb = latest_metrics.get("pb")

            if not industry or (pe is None and pb is None):
                return None

            peer_docs = await self.db.stock_basic_info.find(
                {"industry": industry, "list_status": "L"},
                {"code": 1, "_id": 0}
            ).to_list(length=500)
            peer_codes = [str(doc.get("code") or "").zfill(6) for doc in peer_docs if doc.get("code")]
            if len(peer_codes) < 3:
                logger.debug(f"{industry} 行业样本不足，无法计算分位")
                return None

            pipeline = [
                {"$match": {"symbol": {"$in": peer_codes}, **build_daily_basic_metric_filter()}},
                {"$sort": {"symbol": 1, "trade_date": -1}},
                {
                    "$group": {
                        "_id": "$symbol",
                        "pe": {"$first": "$pe"},
                        "pe_ttm": {"$first": "$pe_ttm"},
                        "pb": {"$first": "$pb"},
                        "pb_mrq": {"$first": "$pb_mrq"},
                    }
                },
            ]
            peer_latest_quotes = await self.db.stock_daily_quotes.aggregate(pipeline).to_list(length=len(peer_codes))
            peers = []
            for item in peer_latest_quotes:
                item_metrics = extract_latest_quote_metrics(item)
                peer_pe = item_metrics.get("pe_ttm") or item_metrics.get("pe")
                peer_pb = item_metrics.get("pb")
                if peer_pe is None and peer_pb is None:
                    continue
                peers.append({"pe": peer_pe, "pb": peer_pb})

            if len(peers) < 3:
                logger.debug(f"{industry} 行业样本不足，无法计算分位")
                return None

            score = 50.0
            pe_pct = None
            pb_pct = None

            # PE 分位（越低越好）
            if pe and pe > 0:
                pe_values = sorted([p.get("pe", 0) for p in peers if p.get("pe", 0) > 0])
                pe_rank = sum(1 for v in pe_values if v <= pe) / len(pe_values) * 100 if pe_values else 50
                pe_pct = round(pe_rank, 1)
                score += (50 - pe_rank) * 0.5

            # PB 分位（越低越好）
            if pb and pb > 0:
                pb_values = sorted([p.get("pb", 0) for p in peers if p.get("pb", 0) > 0])
                pb_rank = sum(1 for v in pb_values if v <= pb) / len(pb_values) * 100 if pb_values else 50
                pb_pct = round(pb_rank, 1)
                score += (50 - pb_rank) * 0.3

            score = max(0, min(100, score))

            return dict(
                scoring_method="valuation_percentile",
                fscore_criteria=[
                    FScoreCriterion(
                        name="PE 行业分位", passed=pe_pct is not None and pe_pct < 50,
                        computable=pe_pct is not None, value=pe_pct,
                    ),
                    FScoreCriterion(
                        name="PB 行业分位", passed=pb_pct is not None and pb_pct < 50,
                        computable=pb_pct is not None, value=pb_pct,
                    ),
                ],
                fscore_total=round(score, 1),
                fscore_computable=len([x for x in [pe_pct, pb_pct] if x is not None]),
            )
        except Exception as e:
            logger.error(f"估值分位计算异常: {e}")
            return None

    # ============ 行情 ============

    async def _get_latest_quote(self, stock_code: str):
        """获取最新行情价格，并为日指标回退到最近一个有值的交易日。"""
        quote_data = {
            "price": None,
            "change_pct": None,
            "turnover": None,
            "trade_date": None,
            "total_mv": None,
            "circ_mv": None,
            "pe": None,
            "pe_ttm": None,
            "pb": None,
        }

        try:
            latest = await self.db.stock_daily_quotes.find_one(
                {"symbol": stock_code, **build_daily_price_filter()},
                sort=[("trade_date", -1)]
            )
            latest_metrics_doc = await self.db.stock_daily_quotes.find_one(
                {
                    "symbol": stock_code,
                    **build_daily_basic_metric_filter(),
                },
                sort=[("trade_date", -1)]
            )
            merged_quote = merge_latest_quote_with_metrics(latest, latest_metrics_doc)
            if merged_quote:
                quote_data["price"] = merged_quote.get("close")
                quote_data["change_pct"] = merged_quote.get("pct_chg")
                quote_data["turnover"] = merged_quote.get("turnover_rate")
                quote_data["trade_date"] = merged_quote.get("trade_date")
                quote_data["total_mv"] = merged_quote.get("total_mv")
                quote_data["circ_mv"] = merged_quote.get("circ_mv")
                quote_data["pe"] = merged_quote.get("pe")
                quote_data["pe_ttm"] = merged_quote.get("pe_ttm")
                quote_data["pb"] = merged_quote.get("pb_mrq") or merged_quote.get("pb")
        except Exception:
            pass

        return quote_data


class TechnicalDimensionBuilder:
    """
    技术面维度构建器 - 个股级数据

    直接调用 TechnicalAnalysisService 实时计算，不依赖 hot_spot_technical 缓存。
    纯数值运算（OHLCV → 6 个分析器 → 信号评分），不调 LLM，秒级返回。
    """

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db

    async def build(self, stock_code: str) -> Optional[TechnicalDimension]:
        try:
            from app.services.analysis.technical_analysis_service import TechnicalAnalysisService

            service = TechnicalAnalysisService(
                db=self.db,
                config={
                    'technical_analysis': {
                        'enabled_analyzers': [
                            'candlestick', 'pattern', 'volume_price',
                            'market_structure', 'fibonacci', 'harmonic'
                        ]
                    },
                    'ai': {'enabled': False},
                    'cache': {'enabled': False},  # 纯计算不缓存，每次实时算
                }
            )

            result = await service.analyze_stock(
                stock_code=stock_code,
                start_date=None,
                end_date=None,
                analyzers=None,  # 使用全部启用的分析器
                use_ai=False,
            )

            technical_results = result.get('technical_results', {})

            # 提取各理论评分（与 _extract_theory_scores 逻辑一致）
            theory_scores: Dict[str, float] = {}
            all_signals: List[Dict[str, Any]] = []
            key_levels: Dict[str, List[float]] = {"support": [], "resistance": []}

            for theory_id, theory_data in technical_results.items():
                signals = theory_data.get('signals', [])
                confidence = theory_data.get('confidence', 0.5)

                if not signals:
                    continue

                total_strength = 0.0
                for sig in signals:
                    total_strength += sig.get('strength', 50.0)
                    all_signals.append({
                        "theory": theory_id,
                        "type": sig.get("type", ""),
                        "strength": sig.get("strength", 0),
                        "description": sig.get("description", ""),
                        "timestamp": sig.get("timestamp"),
                        "position": sig.get("position"),
                        "pattern_points": sig.get("pattern_points"),
                    })

                avg_strength = total_strength / len(signals)
                theory_scores[theory_id] = round(avg_strength * confidence, 1)

                # 提取关键价位
                for level_type in ("support", "resistance"):
                    for val in theory_data.get(level_type, []):
                        if isinstance(val, (int, float)):
                            key_levels[level_type].append(float(val))

            # 二级理论默认权重（可在高级技术分析 config 中覆写）
            theory_weights: Dict[str, float] = {}
            for tid in theory_scores:
                theory_weights[tid] = _DEFAULT_THEORY_WEIGHTS.get(tid, round(1.0 / len(theory_scores), 2))

            # 加权综合分 = Σ(得分 × 权重) / Σ权重
            weighted_sum = sum(theory_scores[t] * theory_weights.get(t, 0) for t in theory_scores)
            weight_sum = sum(theory_weights.get(t, 0) for t in theory_scores)
            composite = (weighted_sum / weight_sum) if weight_sum > 0 else 0.0

            # top_signals 按强度降序取前5
            all_signals.sort(key=lambda x: x.get("strength", 0), reverse=True)

            # 关键价位去重排序
            key_levels["support"] = sorted(set(key_levels["support"]))
            key_levels["resistance"] = sorted(set(key_levels["resistance"]))

            # 生成摘要
            summary_parts = []
            for tid, score in sorted(theory_scores.items(), key=lambda x: x[1], reverse=True):
                label = _THEORY_LABELS.get(tid, tid)
                summary_parts.append(f"{label}:{score:.0f}")
            summary = "；".join(summary_parts) if summary_parts else "暂未识别有效技术信号"

            return TechnicalDimension(
                composite_score=round(composite, 1),
                theory_scores=theory_scores,
                summary=summary,
                top_signals=all_signals[:5],
                key_levels=key_levels,
                source=AnalysisSource.REALTIME,
                data_date=result.get('data_date'),
                theory_weights=theory_weights,  # 二级权重
            )

        except Exception as e:
            logger.error(f"构建技术维度失败 ({stock_code}): {e}", exc_info=True)
            return None


_THEORY_LABELS = {
    "candlestick": "K线形态",
    "pattern": "形态识别",
    "harmonic": "和谐交易",
    "fibonacci": "斐波那契",
    "market_structure": "市场结构",
    "volume_price": "量价分析",
}

_DEFAULT_THEORY_WEIGHTS = {
    "candlestick": 0.2,
    "pattern": 0.2,
    "volume_price": 0.2,
    "market_structure": 0.15,
    "fibonacci": 0.15,
    "harmonic": 0.1,
}
