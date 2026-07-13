from __future__ import annotations

from datetime import datetime, timedelta
from app.utils.timezone import now_utc_naive
from typing import Any, Dict, List, Optional

from app.core.database import get_mongo_db
from pymongo import ReturnDocument


class QuotaService:
    reservations_collection = "quota_reservations"
    subscriptions_collection = "user_subscriptions"
    usage_logs_collection = "quota_usage_logs"

    def __init__(self, reservation_ttl_minutes: int = 30):
        self.reservation_ttl_minutes = reservation_ttl_minutes

    async def reserve_analysis_quota(self, *, user_id: str, task_id: str) -> Dict[str, Any]:
        db = get_mongo_db()
        subs = db[self.subscriptions_collection]
        reservations = db[self.reservations_collection]

        now = now_utc_naive()
        expires_at = now + timedelta(minutes=self.reservation_ttl_minutes)

        # Idempotency: if already reserved/committed, return existing
        existing = await reservations.find_one({"task_id": task_id, "user_id": str(user_id)})
        if existing:
            await self._log_event(
                user_id=str(user_id),
                task_id=str(task_id),
                subscription_id=str(existing.get("subscription_id") or ""),
                action="reserve_idempotent",
                amount=0,
                status_before=str(existing.get("status") or ""),
                status_after=str(existing.get("status") or ""),
                reason="idempotent",
            )
            return {
                "ok": True,
                "status": existing.get("status"),
                "reservation_id": str(existing.get("_id")),
                "subscription_id": existing.get("subscription_id"),
            }

        # Atomically decrement quota_remaining on an active subscription
        query = {
            "user_id": str(user_id),
            "status": "active",
            "quota_remaining": {"$gt": 0},
            "$or": [{"ends_at": None}, {"ends_at": {"$gt": now}}],
        }

        update = {
            "$inc": {"quota_remaining": -1},
            "$set": {"updated_at": now},
        }

        doc = await subs.find_one_and_update(
            query,
            update,
            sort=[("created_at", -1)],
            return_document=ReturnDocument.AFTER,
        )
        if not doc:
            raise ValueError("额度不足或无有效订阅，无法提交分析")

        sub_id = str(doc.get("_id"))

        reservation_doc = {
            "user_id": str(user_id),
            "task_id": str(task_id),
            "subscription_id": sub_id,
            "amount": 1,
            "status": "reserved",  # reserved/committed/released
            "created_at": now,
            "updated_at": now,
            "expires_at": expires_at,
        }

        res = await reservations.insert_one(reservation_doc)

        await self._log_event(
            user_id=str(user_id),
            task_id=str(task_id),
            subscription_id=sub_id,
            action="reserve",
            amount=1,
            status_before="",
            status_after="reserved",
            reason="analysis_submit",
        )
        return {
            "ok": True,
            "status": "reserved",
            "reservation_id": str(res.inserted_id),
            "subscription_id": sub_id,
        }

    async def commit_reservation(self, *, user_id: str, task_id: str) -> None:
        db = get_mongo_db()
        reservations = db[self.reservations_collection]
        now = now_utc_naive()

        doc = await reservations.find_one({"task_id": str(task_id), "user_id": str(user_id)})
        if not doc:
            return
        if doc.get("status") == "committed":
            return
        if doc.get("status") != "reserved":
            return

        await reservations.update_one(
            {"_id": doc.get("_id"), "status": "reserved"},
            {"$set": {"status": "committed", "updated_at": now}},
        )

        await self._log_event(
            user_id=str(user_id),
            task_id=str(task_id),
            subscription_id=str(doc.get("subscription_id") or ""),
            action="commit",
            amount=int(doc.get("amount") or 1),
            status_before="reserved",
            status_after="committed",
            reason="analysis_success",
        )

    async def release_reservation(self, *, user_id: str, task_id: str) -> None:
        db = get_mongo_db()
        reservations = db[self.reservations_collection]
        subs = db[self.subscriptions_collection]
        now = now_utc_naive()

        doc = await reservations.find_one({"task_id": str(task_id), "user_id": str(user_id)})
        if not doc:
            return
        if doc.get("status") == "released":
            return
        if doc.get("status") != "reserved":
            return

        sub_id = doc.get("subscription_id")

        await reservations.update_one(
            {"_id": doc.get("_id"), "status": "reserved"},
            {"$set": {"status": "released", "updated_at": now}},
        )

        if sub_id:
            await subs.update_one(
                {"_id": self._maybe_object_id(sub_id)},
                {"$inc": {"quota_remaining": 1}, "$set": {"updated_at": now}},
            )

        await self._log_event(
            user_id=str(user_id),
            task_id=str(task_id),
            subscription_id=str(sub_id or ""),
            action="release",
            amount=int(doc.get("amount") or 1),
            status_before="reserved",
            status_after="released",
            reason="analysis_failed",
        )

    async def recover_expired_reservations(self, *, limit: int = 500) -> Dict[str, Any]:
        db = get_mongo_db()
        reservations = db[self.reservations_collection]
        subs = db[self.subscriptions_collection]

        now = now_utc_naive()
        recovered = 0

        for _ in range(int(limit)):
            doc = await reservations.find_one_and_update(
                {"status": "reserved", "expires_at": {"$lte": now}},
                {"$set": {"status": "released", "updated_at": now}},
                sort=[("expires_at", 1)],
                return_document=ReturnDocument.AFTER,
            )
            if not doc:
                break

            sub_id = doc.get("subscription_id")
            if sub_id:
                await subs.update_one(
                    {"_id": self._maybe_object_id(sub_id)},
                    {"$inc": {"quota_remaining": int(doc.get("amount") or 1)}, "$set": {"updated_at": now}},
                )

            recovered += 1
            await self._log_event(
                user_id=str(doc.get("user_id") or ""),
                task_id=str(doc.get("task_id") or ""),
                subscription_id=str(sub_id or ""),
                action="recover_expired",
                amount=int(doc.get("amount") or 1),
                status_before="reserved",
                status_after="released",
                reason="expired_timeout",
            )

        return {"recovered": recovered, "checked_limit": int(limit)}

    async def get_reservation(self, *, user_id: str, task_id: str) -> Optional[Dict[str, Any]]:
        db = get_mongo_db()
        reservations = db[self.reservations_collection]
        doc = await reservations.find_one({"task_id": str(task_id), "user_id": str(user_id)})
        if not doc:
            return None

        def _iso(v: Any):
            if isinstance(v, datetime):
                return v.isoformat()
            return v

        return {
            "id": str(doc.get("_id")),
            "user_id": str(doc.get("user_id") or ""),
            "task_id": str(doc.get("task_id") or ""),
            "subscription_id": str(doc.get("subscription_id") or ""),
            "amount": int(doc.get("amount") or 0),
            "status": str(doc.get("status") or ""),
            "created_at": _iso(doc.get("created_at")),
            "updated_at": _iso(doc.get("updated_at")),
            "expires_at": _iso(doc.get("expires_at")),
        }

    async def list_stale_reserved_reservations(
        self,
        *,
        min_age_minutes: int = 30,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        db = get_mongo_db()
        reservations = db[self.reservations_collection]

        now = now_utc_naive()
        threshold = now - timedelta(minutes=int(min_age_minutes))
        cursor = (
            reservations.find({"status": "reserved", "created_at": {"$lte": threshold}})
            .sort("created_at", 1)
            .limit(int(limit))
        )

        docs = await cursor.to_list(length=int(limit))
        records: List[Dict[str, Any]] = []
        for d in docs or []:
            created_at = d.get("created_at")
            updated_at = d.get("updated_at")
            expires_at = d.get("expires_at")
            if isinstance(created_at, datetime):
                created_at = created_at.isoformat()
            if isinstance(updated_at, datetime):
                updated_at = updated_at.isoformat()
            if isinstance(expires_at, datetime):
                expires_at = expires_at.isoformat()
            records.append(
                {
                    "id": str(d.get("_id")),
                    "user_id": str(d.get("user_id") or ""),
                    "task_id": str(d.get("task_id") or ""),
                    "subscription_id": str(d.get("subscription_id") or ""),
                    "amount": int(d.get("amount") or 0),
                    "status": str(d.get("status") or ""),
                    "created_at": created_at,
                    "updated_at": updated_at,
                    "expires_at": expires_at,
                }
            )

        return records

    async def list_usage_logs(
        self,
        *,
        user_id: str,
        limit: int = 200,
        task_id: Optional[str] = None,
        subscription_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        db = get_mongo_db()
        col = db[self.usage_logs_collection]

        query: Dict[str, Any] = {"user_id": str(user_id)}
        if task_id:
            query["task_id"] = str(task_id)
        if subscription_id:
            query["subscription_id"] = str(subscription_id)

        docs = await (
            col.find(query)
            .sort("created_at", -1)
            .limit(int(limit))
            .to_list(length=int(limit))
        )

        records: List[Dict[str, Any]] = []
        for d in docs or []:
            created_at = d.get("created_at")
            if isinstance(created_at, datetime):
                created_at = created_at.isoformat()
            records.append(
                {
                    "id": str(d.get("_id")),
                    "user_id": str(d.get("user_id") or ""),
                    "task_id": str(d.get("task_id") or ""),
                    "subscription_id": str(d.get("subscription_id") or ""),
                    "action": str(d.get("action") or ""),
                    "amount": int(d.get("amount") or 0),
                    "status_before": str(d.get("status_before") or ""),
                    "status_after": str(d.get("status_after") or ""),
                    "reason": str(d.get("reason") or ""),
                    "created_at": created_at,
                }
            )

        return records

    async def _log_event(
        self,
        *,
        user_id: str,
        task_id: str,
        subscription_id: str,
        action: str,
        amount: int,
        status_before: str,
        status_after: str,
        reason: str,
    ) -> None:
        try:
            db = get_mongo_db()
            col = db[self.usage_logs_collection]
            now = now_utc_naive()
            await col.insert_one(
                {
                    "user_id": str(user_id),
                    "task_id": str(task_id),
                    "subscription_id": str(subscription_id),
                    "action": str(action),
                    "amount": int(amount),
                    "status_before": str(status_before),
                    "status_after": str(status_after),
                    "reason": str(reason),
                    "created_at": now,
                }
            )
        except Exception:
            # 审计日志失败不应影响主流程
            return

    def _maybe_object_id(self, value: Any):
        try:
            from bson import ObjectId

            if isinstance(value, ObjectId):
                return value
            return ObjectId(str(value))
        except Exception:
            return value


quota_service = QuotaService()
