from __future__ import annotations

from datetime import datetime
from app.utils.timezone import now_utc_naive
from typing import Any, Dict, List, Optional

from bson import ObjectId
from pymongo import ReturnDocument

from app.core.database import get_mongo_db
from app.models.subscription_plan import (
    SubscriptionPlanCreateRequest,
    SubscriptionPlanDoc,
    SubscriptionPlanUpdateRequest,
)


class SubscriptionPlanService:
    collection_name = "subscription_plans"

    async def list_plans(
        self, *, enabled_only: bool = False, include_deleted: bool = False, limit: int = 200
    ) -> List[SubscriptionPlanDoc]:
        db = get_mongo_db()
        col = db[self.collection_name]

        query: Dict[str, Any] = {}
        if enabled_only:
            query["enabled"] = True
        if not include_deleted:
            query["$or"] = [{"deleted_at": None}, {"deleted_at": {"$exists": False}}]

        cursor = col.find(query).sort("created_at", -1).limit(int(limit))
        items: List[SubscriptionPlanDoc] = []
        async for doc in cursor:
            doc["_id"] = str(doc.get("_id"))
            items.append(SubscriptionPlanDoc(**doc))
        return items

    async def get_plan_by_id(self, plan_id: str) -> Optional[SubscriptionPlanDoc]:
        db = get_mongo_db()
        col = db[self.collection_name]

        try:
            oid = ObjectId(str(plan_id))
        except Exception:
            return None

        doc = await col.find_one({"_id": oid, "$or": [{"deleted_at": None}, {"deleted_at": {"$exists": False}}]})
        if not doc:
            return None
        doc["_id"] = str(doc.get("_id"))
        return SubscriptionPlanDoc(**doc)

    async def delete_plan(self, plan_id: str, *, hard: bool = False) -> bool:
        db = get_mongo_db()
        col = db[self.collection_name]

        try:
            oid = ObjectId(str(plan_id))
        except Exception:
            return False

        subs_col = db["user_subscriptions"]
        used = await subs_col.count_documents({"plan_id": str(plan_id)})
        if used and used > 0:
            raise ValueError("该套餐已被用户订阅引用，禁止删除；如需下架请禁用")

        if hard:
            res = await col.delete_one({"_id": oid})
            return bool(res.deleted_count)

        now = now_utc_naive()
        res = await col.update_one(
            {"_id": oid},
            {"$set": {"enabled": False, "deleted_at": now, "updated_at": now}},
        )
        return bool(res.matched_count)

    async def restore_plan(self, plan_id: str) -> bool:
        db = get_mongo_db()
        col = db[self.collection_name]

        try:
            oid = ObjectId(str(plan_id))
        except Exception:
            return False

        subs_col = db["user_subscriptions"]
        used = await subs_col.count_documents({"plan_id": str(plan_id)})
        if used and used > 0:
            raise ValueError("该套餐已被用户订阅引用，禁止恢复；如需使用请复制后新建")

        now = now_utc_naive()
        res = await col.update_one(
            {"_id": oid},
            {"$set": {"deleted_at": None, "enabled": False, "updated_at": now}},
        )
        return bool(res.matched_count)

    async def get_plan_by_code(self, plan_code: str) -> Optional[SubscriptionPlanDoc]:
        db = get_mongo_db()
        col = db[self.collection_name]

        doc = await col.find_one({"plan_code": str(plan_code), "$or": [{"deleted_at": None}, {"deleted_at": {"$exists": False}}]})
        if not doc:
            return None
        doc["_id"] = str(doc.get("_id"))
        return SubscriptionPlanDoc(**doc)

    async def create_plan(self, req: SubscriptionPlanCreateRequest) -> SubscriptionPlanDoc:
        db = get_mongo_db()
        col = db[self.collection_name]

        existing = await col.find_one({"plan_code": str(req.plan_code)})
        if existing:
            raise ValueError("plan_code 已存在")

        now = now_utc_naive()
        doc: Dict[str, Any] = {
            "plan_code": str(req.plan_code),
            "plan_name": str(req.plan_name),
            "billing_type": str(req.billing_type),
            "price_cents": int(req.price_cents) if req.price_cents is not None else None,
            "currency": str(req.currency) if req.currency is not None else None,
            "duration_days": int(req.duration_days) if req.duration_days is not None else None,
            "quota_total": int(req.quota_total) if req.quota_total is not None else None,
            "markets_allowed": list(req.markets_allowed or []),
            "models_allowed": [m.model_dump() for m in (req.models_allowed or [])],
            "enabled": bool(req.enabled),
            "deleted_at": None,
            "created_at": now,
            "updated_at": now,
        }

        res = await col.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        return SubscriptionPlanDoc(**doc)

    async def update_plan(self, plan_id: str, req: SubscriptionPlanUpdateRequest) -> Optional[SubscriptionPlanDoc]:
        db = get_mongo_db()
        col = db[self.collection_name]

        try:
            oid = ObjectId(str(plan_id))
        except Exception:
            return None

        update: Dict[str, Any] = {"updated_at": now_utc_naive()}

        if req.plan_name is not None:
            update["plan_name"] = str(req.plan_name)
        if req.billing_type is not None:
            update["billing_type"] = str(req.billing_type)

        if req.price_cents is not None:
            update["price_cents"] = int(req.price_cents)
        if req.currency is not None:
            update["currency"] = str(req.currency)

        if req.duration_days is not None:
            update["duration_days"] = int(req.duration_days)

        if req.quota_total is not None:
            update["quota_total"] = int(req.quota_total)
        if req.markets_allowed is not None:
            update["markets_allowed"] = list(req.markets_allowed)
        if req.models_allowed is not None:
            update["models_allowed"] = [m.model_dump() for m in list(req.models_allowed)]

        if req.enabled is not None:
            update["enabled"] = bool(req.enabled)

        doc = await col.find_one_and_update(
            {"_id": oid},
            {"$set": update},
            return_document=ReturnDocument.AFTER,
        )
        if not doc:
            return None
        doc["_id"] = str(doc.get("_id"))
        return SubscriptionPlanDoc(**doc)


subscription_plan_service = SubscriptionPlanService()
