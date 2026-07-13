from __future__ import annotations

from datetime import datetime, timedelta
from app.utils.timezone import now_utc_naive
from typing import Any, Dict, Optional, Tuple

from bson import ObjectId

from pymongo import ReturnDocument

from app.core.database import get_mongo_db
from app.models.subscription import (
    SubscriptionDoc,
    AllowedModelRef,
    SubscriptionCreateRequest,
)
from app.services.utils.config_provider import provider as config_provider


class SubscriptionService:
    collection_name = "user_subscriptions"

    async def get_active_subscription(self, user_id: str) -> Optional[SubscriptionDoc]:
        db = get_mongo_db()
        col = db[self.collection_name]
        now = now_utc_naive()

        query: Dict[str, Any] = {
            "user_id": str(user_id),
            "status": "active",
            "$or": [
                {"ends_at": None},
                {"ends_at": {"$gt": now}},
            ],
        }

        doc = await col.find_one(query, sort=[("created_at", -1)])
        if not doc:
            return None

        doc["_id"] = str(doc.get("_id"))
        return SubscriptionDoc(**doc)

    async def create_subscription(self, req: SubscriptionCreateRequest) -> SubscriptionDoc:
        db = get_mongo_db()
        col = db[self.collection_name]

        now = now_utc_naive()
        starts_at = req.starts_at or now

        # Ensure only one active subscription per user.
        # We keep history by marking previous active subscriptions as canceled.
        await col.update_many(
            {
                "user_id": str(req.user_id),
                "status": "active",
                "$or": [
                    {"ends_at": None},
                    {"ends_at": {"$gt": starts_at}},
                ],
            },
            {
                "$set": {
                    "status": "canceled",
                    "ends_at": starts_at,
                    "updated_at": now,
                }
            },
        )

        doc: Dict[str, Any] = {
            "user_id": str(req.user_id),
            "plan_id": str(req.plan_id) if req.plan_id else None,
            "plan_snapshot": dict(req.plan_snapshot) if isinstance(req.plan_snapshot, dict) else req.plan_snapshot,
            "plan_code": req.plan_code,
            "plan_name": req.plan_name,
            "is_trial": bool(req.is_trial),
            "starts_at": starts_at,
            "ends_at": req.ends_at,
            "markets_allowed": list(req.markets_allowed or []),
            "models_allowed": [m.model_dump() for m in (req.models_allowed or [])],
            "quota_total": int(req.quota_total or 0),
            "quota_remaining": int(req.quota_total or 0),
            "status": "active",
            "created_at": now,
            "updated_at": now,
        }

        res = await col.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        return SubscriptionDoc(**doc)

    async def ensure_trial_subscription(self, user_id: str) -> SubscriptionDoc:
        existing = await self.get_active_subscription(user_id)
        if existing:
            return existing

        eff = {}
        try:
            eff = await config_provider.get_effective_system_settings()
        except Exception:
            eff = {}

        default_market = str(eff.get("trial_default_market", "a_shares"))
        analysis_model = str(eff.get("default_scheduled_task_model") or "").strip()
        quota_total = int(eff.get("trial_quota_total", 0) or 0)
        duration_days = int(eff.get("trial_duration_days", 0) or 0)

        if not analysis_model:
            raise ValueError("系统未配置默认模型，无法自动创建试用订阅")

        from app.services.core.config.llm_resolver import resolve_llm_config
        default_provider = resolve_llm_config(analysis_model).provider
        if quota_total <= 0:
            quota_total = 5
        if duration_days <= 0:
            duration_days = 7

        ends_at = now_utc_naive() + timedelta(days=duration_days)

        req = SubscriptionCreateRequest(
            user_id=str(user_id),
            plan_code="trial",
            plan_name="试用",
            is_trial=True,
            markets_allowed=[default_market],
            models_allowed=[
                AllowedModelRef(provider=default_provider, model_name=analysis_model),
            ],
            quota_total=quota_total,
            starts_at=now_utc_naive(),
            ends_at=ends_at,
        )
        return await self.create_subscription(req)

    async def validate_entitlement(
        self,
        user_id: str,
        market_id: str,
        provider: str,
        model: str,
    ) -> SubscriptionDoc:
        sub = await self.ensure_trial_subscription(user_id)

        if market_id not in (sub.markets_allowed or []):
            raise ValueError(f"当前订阅不允许该市场: {market_id}")

        allowed: set[Tuple[str, str]] = set()
        for m in sub.models_allowed or []:
            try:
                allowed.add((str(m.provider), str(m.model_name)))
            except Exception:
                continue

        if (provider, model) not in allowed:
            raise ValueError(f"当前订阅不允许使用模型: {provider}/{model}")

        return sub

    async def list_user_subscriptions(self, user_id: str, *, limit: int = 100) -> list[SubscriptionDoc]:
        db = get_mongo_db()
        col = db[self.collection_name]

        cursor = col.find({"user_id": str(user_id)}).sort("created_at", -1).limit(int(limit))
        items: list[SubscriptionDoc] = []
        async for doc in cursor:
            doc["_id"] = str(doc.get("_id"))
            items.append(SubscriptionDoc(**doc))
        return items

    async def update_subscription(
        self,
        subscription_id: str,
        *,
        ends_at: Optional[datetime] = None,
        markets_allowed: Optional[list[str]] = None,
        models_allowed: Optional[list[AllowedModelRef]] = None,
        quota_total: Optional[int] = None,
        quota_remaining: Optional[int] = None,
        status: Optional[str] = None,
    ) -> Optional[SubscriptionDoc]:
        db = get_mongo_db()
        col = db[self.collection_name]

        update: Dict[str, Any] = {"updated_at": now_utc_naive()}

        if ends_at is not None:
            update["ends_at"] = ends_at
        if markets_allowed is not None:
            update["markets_allowed"] = list(markets_allowed)
        if models_allowed is not None:
            update["models_allowed"] = [m.model_dump() for m in list(models_allowed)]
        if quota_total is not None:
            update["quota_total"] = int(quota_total)
        if quota_remaining is not None:
            update["quota_remaining"] = int(quota_remaining)
        if status is not None:
            update["status"] = str(status)

        if "quota_total" in update and update["quota_total"] < 0:
            raise ValueError("quota_total 不能为负数")
        if "quota_remaining" in update and update["quota_remaining"] < 0:
            raise ValueError("quota_remaining 不能为负数")

        # 验证：quota_remaining 不能大于 quota_total
        if "quota_total" in update and "quota_remaining" in update:
            if update["quota_remaining"] > update["quota_total"]:
                raise ValueError("quota_remaining 不能大于 quota_total")
        elif "quota_remaining" in update:
            # 如果只更新 quota_remaining，需要从数据库获取 quota_total 进行验证
            existing_doc = await col.find_one({"_id": ObjectId(str(subscription_id))})
            if existing_doc and update["quota_remaining"] > existing_doc.get("quota_total", 0):
                raise ValueError(f"quota_remaining ({update['quota_remaining']}) 不能大于 quota_total ({existing_doc.get('quota_total', 0)})")
        elif "quota_total" in update:
            # 如果只更新 quota_total，需要从数据库获取 quota_remaining 进行验证
            existing_doc = await col.find_one({"_id": ObjectId(str(subscription_id))})
            if existing_doc and existing_doc.get("quota_remaining", 0) > update["quota_total"]:
                # 自动调整 quota_remaining 为 quota_total
                update["quota_remaining"] = update["quota_total"]

        doc = await col.find_one_and_update(
            {"_id": ObjectId(str(subscription_id))},
            {"$set": update},
            return_document=ReturnDocument.AFTER,
        )
        if not doc:
            return None
        doc["_id"] = str(doc.get("_id"))
        return SubscriptionDoc(**doc)


subscription_service = SubscriptionService()
