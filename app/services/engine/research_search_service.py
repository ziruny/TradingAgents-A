"""
智能投研智能搜索服务

职责：
1. 股票代码直通
2. 非股票代码统一走大模型解析
3. 结合热点行业映射落地到标准行业
4. 提供候选行业结果缓存与用户级限流
5. 提供行业股票列表聚合结果
"""

from __future__ import annotations

import json
import logging
import re
import time
from typing import Any, Dict, List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.redis_client import get_redis_service
from app.services.core.config.llm_resolver import resolve_llm_config
from tradingagents.agents.utils.response_handler import ResponseHandler
from tradingagents.graph.trading_graph import create_llm_by_provider
from tradingagents.utils.market_cap_utils import (
    build_daily_price_filter,
    build_daily_basic_metric_filter,
    extract_latest_market_caps_from_daily_quote,
    extract_latest_quote_metrics,
)

logger = logging.getLogger(__name__)


SEARCH_CACHE_TTL_SECONDS = 300
SEARCH_CACHE_VERSION = "v4"
SEARCH_RATE_LIMIT_10S = 2
SEARCH_RATE_LIMIT_60S = 6


class ResearchSearchService:
    SYSTEM_PROMPT = """你是一位A股投研搜索助手。

你的任务是理解用户输入的自然语言、简称、口语化表达，并直接输出最相关的标准行业候选。

要求：
1. 只输出严格 JSON
2. 不要输出 markdown，不要输出解释文字
3. 必须优先理解用户真实意图，避免链路过长或弱相关扩散
4. 候选行业要尽量使用给定的标准行业名称
5. 如果搜索场景偏消费、旅游、住宿、礼赠、情侣、节日，请优先保留直接受益行业
6. 不要因为“出行”就机械联想到航空；只有在用户明确涉及航旅运输时才提高航空权重
7. 输出 0 到 6 个候选行业；如果没有把握，可以少输出

输出格式：
{
  "normalized_query": "规范化后的搜索意图",
  "intent_type": "industry_concept",
  "concepts": [
    {
      "name": "酒店住宿",
      "confidence": 0.88,
      "reason": "520场景直接关联约会住宿消费"
    }
  ],
  "candidates": [
    {
      "industry": "酒店餐饮",
      "ai_concept": "酒店住宿",
      "confidence": 0.9,
      "reason": "520约会与住宿消费更直接利好酒店餐饮",
      "source_concepts": ["520", "情侣", "住宿"]
    }
  ]
}
"""

    def __init__(self, db: AsyncIOMotorDatabase):
        self.db = db
        self.redis_service = None

    @staticmethod
    def is_stock_code(text: str) -> bool:
        return bool(re.fullmatch(r"\d{6}", (text or "").strip()))

    @staticmethod
    def normalize_query(text: str) -> str:
        value = str(text or "").strip().lower()
        value = re.sub(r"\s+", " ", value)
        return value

    async def resolve_query(self, *, user_id: str, query: str, max_candidates: int = 6) -> Dict[str, Any]:
        text = str(query or "").strip()
        if not text:
            raise ValueError("搜索内容不能为空")

        if self.is_stock_code(text):
            return {
                "type": "stock_code",
                "query": text,
                "stock_code": text,
            }

        normalized_query = self.normalize_query(text)
        cache_key = f"engine:research-search:{SEARCH_CACHE_VERSION}:{user_id}:{normalized_query}"

        cached = await self._get_cache(cache_key)
        if cached:
            cached["cache_hit"] = True
            return cached

        await self._enforce_rate_limit(user_id=user_id, endpoint="research-search-resolve")

        standard_industry_meta = await self._load_standard_industry_meta()
        standard_industries = await self._load_all_standard_industries()

        model_payload = await self._resolve_with_llm(
            query=text,
            max_candidates=max_candidates,
            standard_industry_meta=standard_industry_meta,
            standard_industries=standard_industries,
        )
        concepts = model_payload.get("concepts") or []
        candidates = self._normalize_llm_candidates(
            candidates=model_payload.get("candidates") or [],
            standard_industry_meta=standard_industry_meta,
            standard_industries=standard_industries,
            raw_query=text,
            normalized_query=model_payload.get("normalized_query") or normalized_query,
            max_candidates=max_candidates,
        )
        if not candidates:
            candidates = await self._map_concepts_to_industries(
            concepts,
            raw_query=text,
            normalized_query=model_payload.get("normalized_query") or normalized_query,
            standard_industry_meta=standard_industry_meta,
            standard_industries=standard_industries,
            max_candidates=max_candidates,
        )
        candidates = self._review_candidates_with_rules(
            query=text,
            normalized_query=model_payload.get("normalized_query") or normalized_query,
            candidates=candidates,
            max_candidates=max_candidates,
        )

        result = {
            "type": "industry_candidates",
            "query": text,
            "normalized_query": model_payload.get("normalized_query") or text,
            "candidates": candidates,
            "cache_hit": False,
        }

        await self._set_cache(cache_key, result, ttl=SEARCH_CACHE_TTL_SECONDS)
        return result

    async def get_industry_stocks(
        self,
        *,
        user_id: str,
        industry: str,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        normalized_industry = str(industry or "").strip()
        if not normalized_industry:
            raise ValueError("行业不能为空")

        skip = max(page - 1, 0) * page_size

        query = {"industry": normalized_industry, "list_status": "L"}
        projection = {"_id": 0, "code": 1, "name": 1, "industry": 1, "market": 1}

        total = await self.db.stock_basic_info.count_documents(query)
        docs = await self.db.stock_basic_info.find(query, projection).to_list(length=2000)

        codes = [str(doc.get("code") or "").zfill(6) for doc in docs if doc.get("code")]
        quotes_map = await self._get_latest_quotes_map(codes)
        favorite_codes = await self._get_favorite_codes(user_id=user_id, codes=codes)

        sorted_docs = sorted(
            docs,
            key=lambda doc: (
                quotes_map.get(str(doc.get("code") or "").zfill(6), {}).get("total_mv") or -1
            ),
            reverse=True,
        )
        page_docs = sorted_docs[skip: skip + page_size]

        items: List[Dict[str, Any]] = []
        for doc in page_docs:
            code = str(doc.get("code") or "").zfill(6)
            quote = quotes_map.get(code, {})
            price = quote.get("close")
            change_percent = quote.get("pct_chg")
            trade_date = quote.get("trade_date")
            items.append(
                {
                    "stock_code": code,
                    "stock_name": doc.get("name") or code,
                    "industry": doc.get("industry") or normalized_industry,
                    "market": doc.get("market") or "A股",
                    "trade_date": trade_date,
                    "price": price,
                    "change_percent": change_percent,
                    "total_mv": quote.get("total_mv"),
                    "pe": quote.get("pe_ttm") or quote.get("pe"),
                    "is_favorite": code in favorite_codes,
                }
            )

        return {
            "industry": normalized_industry,
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": items,
        }

    async def _resolve_with_llm(
        self,
        *,
        query: str,
        max_candidates: int,
        standard_industry_meta: List[Dict[str, Any]],
        standard_industries: List[str],
    ) -> Dict[str, Any]:
        model_name = await self._get_default_model_name()
        resolved = resolve_llm_config(model_name)
        llm = create_llm_by_provider(
            provider=resolved.provider,
            model=resolved.model_name,
            backend_url=resolved.api_base or "",
            temperature=0.2,
            max_tokens=min(resolved.max_tokens, 1200),
            timeout=min(resolved.timeout, 90),
            api_key=resolved.api_key,
            interface_type=resolved.interface_type,
            disable_thinking=True,
        )

        industry_reference = self._build_industry_reference_context(
            standard_industry_meta=standard_industry_meta,
            standard_industries=standard_industries,
        )
        user_prompt = (
            f"用户搜索词：{query}\n"
            f"最多输出 {max(3, min(max_candidates, 6))} 个候选行业。\n"
            f"可用标准行业列表：{industry_reference['standard_industries']}\n"
            f"热点行业映射参考：{industry_reference['industry_mappings']}\n"
            "请只返回 JSON。"
        )
        response = await llm.ainvoke(
            [
                SystemMessage(content=self.SYSTEM_PROMPT),
                HumanMessage(content=user_prompt),
            ]
        )
        text = ResponseHandler.extract_text(response)
        result = ResponseHandler.parse_json(text)
        if not isinstance(result, dict):
            raise ValueError("智能搜索解析结果无效")
        if not isinstance(result.get("concepts"), list):
            result["concepts"] = []
        if not isinstance(result.get("candidates"), list):
            result["candidates"] = []
        return result

    async def _map_concepts_to_industries(
        self,
        concepts: List[Dict[str, Any]],
        *,
        raw_query: str,
        normalized_query: str,
        standard_industry_meta: List[Dict[str, Any]],
        standard_industries: List[str],
        max_candidates: int,
    ) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        seen: set[str] = set()

        for concept in concepts:
            concept_name = str((concept or {}).get("name") or "").strip()
            if not concept_name:
                continue
            concept_confidence = self._safe_float((concept or {}).get("confidence"), default=0.5)
            concept_reason = str((concept or {}).get("reason") or "").strip()

            for item in standard_industry_meta:
                ai_industry = item.get("ai_industry") or ""
                standard_industry = item.get("industry") or ""
                reasoning = item.get("reasoning") or ""
                mapping_conf = self._safe_float(item.get("confidence"), default=0.6)

                if not standard_industry or standard_industry in seen:
                    continue

                if self._concept_matches_industry(concept_name, ai_industry, standard_industry):
                    seen.add(standard_industry)
                    results.append(
                        {
                            "industry": standard_industry,
                            "ai_concept": ai_industry or concept_name,
                            "reason": concept_reason or reasoning or f"{concept_name} 与 {standard_industry} 相关",
                            "confidence": round(min(0.99, max(concept_confidence, mapping_conf)), 2),
                            "source_concepts": list({concept_name, ai_industry} - {""}),
                        }
                    )

                if len(results) >= max_candidates:
                    break
            if len(results) >= max_candidates:
                break

        if results:
            results.sort(key=lambda x: x.get("confidence", 0), reverse=True)
            return results[:max_candidates]

        # 回退 1：如果模型没有命中热点映射，则尝试直接用 concept 命中标准行业
        fallback_results: List[Dict[str, Any]] = []
        seen_fallback: set[str] = set()
        for concept in concepts:
            concept_name = str((concept or {}).get("name") or "").strip()
            if not concept_name:
                continue
            concept_reason = str((concept or {}).get("reason") or "").strip()
            concept_confidence = self._safe_float((concept or {}).get("confidence"), default=0.5)
            for standard_industry in standard_industries:
                if not standard_industry or standard_industry in seen_fallback:
                    continue
                if concept_name.lower() in standard_industry.lower() or standard_industry.lower() in concept_name.lower():
                    count = await self.db.stock_basic_info.count_documents({"industry": standard_industry, "list_status": "L"})
                    if count <= 0:
                        continue
                    seen_fallback.add(standard_industry)
                    fallback_results.append(
                        {
                            "industry": standard_industry,
                            "ai_concept": concept_name,
                            "reason": concept_reason or f"{concept_name} 可映射到标准行业 {standard_industry}",
                            "confidence": round(concept_confidence, 2),
                            "source_concepts": [concept_name],
                        }
                    )
                    if len(fallback_results) >= max_candidates:
                        break
            if len(fallback_results) >= max_candidates:
                break

        if fallback_results:
            return fallback_results[:max_candidates]

        # 回退 2：使用原始 query + 归一化 query + 别名词库，直接映射标准行业
        direct_results = await self._fallback_by_query_aliases(
            raw_query=raw_query,
            normalized_query=normalized_query,
            standard_industries=standard_industries,
            max_candidates=max_candidates,
        )
        return direct_results

    def _normalize_llm_candidates(
        self,
        *,
        candidates: List[Dict[str, Any]],
        standard_industry_meta: List[Dict[str, Any]],
        standard_industries: List[str],
        raw_query: str,
        normalized_query: str,
        max_candidates: int,
    ) -> List[Dict[str, Any]]:
        if not candidates:
            return []

        standard_industry_set = {item.lower(): item for item in standard_industries}
        meta_by_ai_industry: Dict[str, List[Dict[str, Any]]] = {}
        for item in standard_industry_meta:
            ai_industry = str(item.get("ai_industry") or "").strip().lower()
            if ai_industry:
                meta_by_ai_industry.setdefault(ai_industry, []).append(item)

        results: List[Dict[str, Any]] = []
        seen: set[str] = set()
        query_terms = self._expand_query_terms(raw_query, normalized_query)

        for candidate in candidates:
            raw_industry = str((candidate or {}).get("industry") or "").strip()
            ai_concept = str((candidate or {}).get("ai_concept") or "").strip()
            reason = str((candidate or {}).get("reason") or "").strip()
            confidence = round(self._safe_float((candidate or {}).get("confidence"), default=0.0), 2)
            source_concepts = [
                str(item).strip() for item in ((candidate or {}).get("source_concepts") or []) if str(item).strip()
            ]

            resolved_industry = ""
            if raw_industry.lower() in standard_industry_set:
                resolved_industry = standard_industry_set[raw_industry.lower()]
            else:
                for standard_industry in standard_industries:
                    if raw_industry and self._concept_matches_industry(raw_industry, raw_industry, standard_industry):
                        resolved_industry = standard_industry
                        break

            if not resolved_industry and ai_concept:
                meta_matches = meta_by_ai_industry.get(ai_concept.lower(), [])
                if meta_matches:
                    meta_matches = sorted(
                        meta_matches,
                        key=lambda item: self._safe_float(item.get("confidence"), default=0.0),
                        reverse=True,
                    )
                    resolved_industry = str(meta_matches[0].get("industry") or "").strip()

            if not resolved_industry and ai_concept:
                for standard_industry in standard_industries:
                    if self._concept_matches_industry(ai_concept, ai_concept, standard_industry):
                        resolved_industry = standard_industry
                        break

            if not resolved_industry or resolved_industry in seen:
                continue

            seen.add(resolved_industry)
            results.append(
                {
                    "industry": resolved_industry,
                    "ai_concept": ai_concept or raw_industry or normalized_query or raw_query,
                    "reason": reason or f"{raw_query} 与 {resolved_industry} 相关",
                    "confidence": confidence if confidence > 0 else 0.62,
                    "source_concepts": list(dict.fromkeys(source_concepts or query_terms[:3] or [raw_query])),
                }
            )

            if len(results) >= max_candidates:
                break

        results.sort(key=lambda x: x.get("confidence", 0), reverse=True)
        return results[:max_candidates]

    @staticmethod
    def _build_industry_reference_context(
        *,
        standard_industry_meta: List[Dict[str, Any]],
        standard_industries: List[str],
    ) -> Dict[str, str]:
        compact_mappings: List[str] = []
        seen_pairs: set[str] = set()
        for item in sorted(
            standard_industry_meta,
            key=lambda value: ResearchSearchService._safe_float(value.get("confidence"), default=0.0),
            reverse=True,
        ):
            ai_industry = str(item.get("ai_industry") or "").strip()
            standard_industry = str(item.get("industry") or "").strip()
            if not ai_industry or not standard_industry:
                continue
            pair_key = f"{ai_industry}->{standard_industry}"
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)
            compact_mappings.append(pair_key)
            if len(compact_mappings) >= 60:
                break

        return {
            "standard_industries": "、".join(standard_industries),
            "industry_mappings": "；".join(compact_mappings),
        }

    def _review_candidates_with_rules(
        self,
        *,
        query: str,
        normalized_query: str,
        candidates: List[Dict[str, Any]],
        max_candidates: int,
    ) -> List[Dict[str, Any]]:
        query_terms = self._expand_query_terms(query, normalized_query)
        reviewed: List[Dict[str, Any]] = []

        direct_benefit_aliases = {
            "住宿": ["酒店餐饮", "旅游服务"],
            "酒店": ["酒店餐饮", "旅游服务"],
            "旅游": ["旅游服务", "酒店餐饮", "景点"],
            "出行": ["旅游服务", "酒店餐饮", "汽车服务", "航空"],
            "情侣": ["酒店餐饮", "旅游服务", "黄金", "珠宝首饰"],
            "520": ["酒店餐饮", "旅游服务", "黄金", "珠宝首饰"],
            "节日": ["食品饮料", "酒店餐饮", "旅游服务", "黄金"],
        }

        for candidate in candidates:
            industry = str(candidate.get("industry") or "").strip()
            if not industry:
                continue

            base_score = self._safe_float(candidate.get("confidence"), default=0.0)
            review_score = base_score

            for term in query_terms:
                if term and term in industry.lower():
                    review_score += 0.15

            for term, preferred_industries in direct_benefit_aliases.items():
                if term in query.lower():
                    if industry in preferred_industries:
                        review_score += 0.12
                    elif industry == "航空" and any(key in query for key in ("住宿", "酒店", "情侣")):
                        review_score -= 0.18

            if review_score < 0.45:
                continue

            reviewed.append(
                {
                    **candidate,
                    "confidence": round(min(0.99, review_score), 2),
                }
            )

        reviewed.sort(key=lambda x: x.get("confidence", 0), reverse=True)
        return reviewed[:max_candidates]

    async def _load_standard_industry_meta(self) -> List[Dict[str, Any]]:
        latest = await self.db.hot_spot_sentiment.find_one(
            {"analysis_type": "global", "status": "completed"},
            sort=[("analyzed_at", -1)],
        )
        if not latest:
            return []
        report = latest.get("report") or {}
        industry_impact = report.get("industry_impact") or []
        records: List[Dict[str, Any]] = []
        for ai_item in industry_impact:
            ai_industry = str(ai_item.get("industry") or "").strip()
            related = ai_item.get("related_standard_industries") or []
            for standard in related:
                industry_name = str((standard or {}).get("industry") or "").strip()
                if not industry_name:
                    continue
                count = await self.db.stock_basic_info.count_documents({"industry": industry_name, "list_status": "L"})
                if count <= 0:
                    continue
                records.append(
                    {
                        "ai_industry": ai_industry,
                        "industry": industry_name,
                        "confidence": standard.get("confidence"),
                        "reasoning": standard.get("reasoning"),
                    }
                )
        return records

    async def _load_all_standard_industries(self) -> List[str]:
        pipeline = [
            {"$match": {"industry": {"$exists": True, "$nin": [None, ""]}, "list_status": "L"}},
            {"$group": {"_id": "$industry"}},
            {"$sort": {"_id": 1}},
        ]
        docs = await self.db.stock_basic_info.aggregate(pipeline).to_list(length=None)
        return [str(doc.get("_id") or "").strip() for doc in docs if str(doc.get("_id") or "").strip()]

    async def _fallback_by_query_aliases(
        self,
        *,
        raw_query: str,
        normalized_query: str,
        standard_industries: List[str],
        max_candidates: int,
    ) -> List[Dict[str, Any]]:
        query_terms = self._expand_query_terms(raw_query, normalized_query)
        alias_targets = self._expand_alias_targets(query_terms)

        ranked_results: List[Dict[str, Any]] = []
        seen: set[str] = set()

        for standard_industry in standard_industries:
            if not standard_industry or standard_industry in seen:
                continue

            score = 0.0
            matched_terms: List[str] = []

            for term in query_terms:
                if term and (term in standard_industry.lower() or standard_industry.lower() in term):
                    score = max(score, 0.72)
                    matched_terms.append(term)

            for alias, industries in alias_targets.items():
                if standard_industry in industries:
                    score = max(score, 0.82 if alias in {"ai", "人工智能"} else 0.75)
                    matched_terms.append(alias)

            if score <= 0:
                continue

            count = await self.db.stock_basic_info.count_documents({"industry": standard_industry, "list_status": "L"})
            if count <= 0:
                continue

            seen.add(standard_industry)
            ranked_results.append(
                {
                    "industry": standard_industry,
                    "ai_concept": normalized_query or raw_query,
                    "reason": f"根据搜索词“{raw_query}”的语义别名映射到标准行业 {standard_industry}",
                    "confidence": round(score, 2),
                    "source_concepts": list(dict.fromkeys(matched_terms or [raw_query])),
                }
            )

        ranked_results.sort(key=lambda x: x.get("confidence", 0), reverse=True)
        return ranked_results[:max_candidates]

    async def _get_latest_quotes_map(self, codes: List[str]) -> Dict[str, Dict[str, Any]]:
        if not codes:
            return {}
        latest_price_pipeline = [
            {"$match": {"symbol": {"$in": codes}, **build_daily_price_filter()}},
            {"$sort": {"symbol": 1, "trade_date": -1}},
            {
                "$group": {
                    "_id": "$symbol",
                    "close": {"$first": "$close"},
                    "pct_chg": {"$first": "$pct_chg"},
                    "trade_date": {"$first": "$trade_date"},
                }
            },
        ]
        latest_metrics_pipeline = [
            {
                "$match": {
                    "symbol": {"$in": codes},
                    **build_daily_basic_metric_filter(),
                }
            },
            {"$sort": {"symbol": 1, "trade_date": -1}},
            {
                "$group": {
                    "_id": "$symbol",
                    "total_mv": {"$first": "$total_mv"},
                    "pe": {"$first": "$pe"},
                    "pe_ttm": {"$first": "$pe_ttm"},
                }
            },
        ]
        quotes = await self.db.stock_daily_quotes.aggregate(latest_price_pipeline).to_list(length=len(codes))
        metric_quotes = await self.db.stock_daily_quotes.aggregate(latest_metrics_pipeline).to_list(length=len(codes))
        metric_map = {str(item.get("_id") or "").zfill(6): item for item in metric_quotes}
        latest_map: Dict[str, Dict[str, Any]] = {}
        for item in quotes:
            code = str(item.get("_id") or "").zfill(6)
            merged_item = {**item, **metric_map.get(code, {})}
            market_caps = extract_latest_market_caps_from_daily_quote(merged_item)
            latest_metrics = extract_latest_quote_metrics(merged_item)
            latest_map[code] = {
                "close": latest_metrics.get("close"),
                "pct_chg": latest_metrics.get("pct_chg"),
                "trade_date": latest_metrics.get("trade_date"),
                "total_mv": market_caps.get("total_mv_wan"),
                "pe": latest_metrics.get("pe"),
                "pe_ttm": latest_metrics.get("pe_ttm"),
            }
        return latest_map

    async def _get_favorite_codes(self, *, user_id: str, codes: List[str]) -> set[str]:
        if not codes:
            return set()
        cursor = self.db.user_favorites.find(
            {"user_id": str(user_id), "symbol": {"$in": codes}},
            {"_id": 0, "symbol": 1, "stock_code": 1},
        )
        docs = await cursor.to_list(length=len(codes))
        result: set[str] = set()
        for doc in docs:
            symbol = doc.get("symbol") or doc.get("stock_code")
            if symbol:
                result.add(str(symbol).zfill(6))
        return result

    async def _enforce_rate_limit(self, *, user_id: str, endpoint: str) -> None:
        redis_service = await self._get_redis_service()
        now_bucket = int(time.time())

        if redis_service:
            short_key = f"engine:research-search:limit10:{user_id}:{endpoint}:{now_bucket // 10}"
            long_key = f"engine:research-search:limit60:{user_id}:{endpoint}:{now_bucket // 60}"
            short_count = await redis_service.increment_with_ttl(short_key, ttl=12)
            long_count = await redis_service.increment_with_ttl(long_key, ttl=65)
            if short_count > SEARCH_RATE_LIMIT_10S or long_count > SEARCH_RATE_LIMIT_60S:
                raise ValueError("搜索过于频繁，请稍后再试")
            return

        raise ValueError("智能搜索依赖 Redis 限流，请先初始化 Redis")

    async def _get_cache(self, key: str) -> Optional[Dict[str, Any]]:
        redis_service = await self._get_redis_service()
        if not redis_service:
            return None
        try:
            return await redis_service.get_json(key)
        except Exception as exc:
            logger.warning(f"读取智能搜索缓存失败: {exc}")
            return None

    async def _set_cache(self, key: str, value: Dict[str, Any], *, ttl: int) -> None:
        redis_service = await self._get_redis_service()
        if not redis_service:
            return
        try:
            await redis_service.set_json(key, value, ttl=ttl)
        except Exception as exc:
            logger.warning(f"写入智能搜索缓存失败: {exc}")

    async def _get_redis_service(self):
        if self.redis_service is not None:
            return self.redis_service
        try:
            self.redis_service = get_redis_service()
        except Exception as exc:
            logger.warning(f"获取Redis服务失败: {exc}")
            self.redis_service = False
        return self.redis_service if self.redis_service else None

    async def _get_default_model_name(self) -> str:
        from app.services.core.config import config_service

        model_name = await config_service.system.get_default_scheduled_task_model()
        if not model_name:
            raise ValueError("系统未配置默认模型，无法执行智能搜索")
        return model_name

    @staticmethod
    def _concept_matches_industry(concept_name: str, ai_industry: str, standard_industry: str) -> bool:
        concept = concept_name.lower()
        ai_value = ai_industry.lower()
        standard = standard_industry.lower()
        if concept in ai_value or ai_value in concept:
            return True
        if concept in standard or standard in concept:
            return True

        alias_map = {
            "ai": ["人工智能", "ai算力", "软件服务", "半导体", "计算机设备"],
            "算力": ["人工智能", "半导体", "计算机设备", "通信设备"],
            "机器人": ["机器人", "自动化设备", "专用机械"],
            "芯片": ["半导体", "元器件", "计算机设备"],
            "无人驾驶": ["自动驾驶", "汽车配件", "软件服务"],
        }
        aliases = alias_map.get(concept, [])
        return any(alias.lower() in ai_value or alias.lower() == standard for alias in aliases)

    @staticmethod
    def _expand_query_terms(raw_query: str, normalized_query: str) -> List[str]:
        base_terms = {
            str(raw_query or "").strip().lower(),
            str(normalized_query or "").strip().lower(),
        }
        result = {term for term in base_terms if term}

        alias_synonyms = {
            "ai": ["人工智能", "ai算力", "大模型", "算力", "机器人"],
            "人工智能": ["ai", "ai算力", "大模型", "机器人"],
            "算力": ["ai", "人工智能", "半导体", "服务器"],
            "机器人": ["人工智能", "自动化", "专用机械"],
            "芯片": ["半导体", "元器件", "计算机设备"],
            "无人驾驶": ["自动驾驶", "汽车配件", "软件服务"],
        }

        for term in list(result):
            for synonym in alias_synonyms.get(term, []):
                result.add(str(synonym).lower())
        return list(result)

    @staticmethod
    def _expand_alias_targets(query_terms: List[str]) -> Dict[str, List[str]]:
        industry_alias_map = {
            "ai": ["软件服务", "半导体", "计算机设备", "通信设备", "互联网"],
            "人工智能": ["软件服务", "半导体", "计算机设备", "通信设备", "互联网"],
            "ai算力": ["半导体", "计算机设备", "通信设备"],
            "大模型": ["软件服务", "互联网", "计算机设备"],
            "算力": ["半导体", "计算机设备", "通信设备"],
            "机器人": ["自动化设备", "专用机械", "电气设备", "软件服务"],
            "自动化": ["自动化设备", "专用机械"],
            "芯片": ["半导体", "元器件", "计算机设备"],
            "服务器": ["计算机设备", "通信设备"],
            "自动驾驶": ["汽车配件", "软件服务", "通信设备"],
            "无人驾驶": ["汽车配件", "软件服务", "通信设备"],
        }
        result: Dict[str, List[str]] = {}
        for term in query_terms:
            if term in industry_alias_map:
                result[term] = industry_alias_map[term]
        return result

    @staticmethod
    def _safe_float(value: Any, *, default: float = 0.0) -> float:
        try:
            return float(value)
        except Exception:
            return default
