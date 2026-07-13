"""
模拟交易 API

为前端 /paper 页面提供最小可用接口：
- GET /api/paper/account
- GET /api/paper/positions
- GET /api/paper/orders
- POST /api/paper/order
- POST /api/paper/reset
"""

from datetime import datetime
import re
from typing import Any, Dict, List, Optional, Tuple

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.database import get_mongo_db
from app.core.response import ok
from app.routers.core.auth import get_current_user
from app.services.data.stock.unified_stock_service import UnifiedStockService
from app.utils.timezone import now_utc_naive


router = APIRouter(prefix="/paper", tags=["paper-trading"])

DEFAULT_CASH = {"CNY": 1_000_000.0, "HKD": 100_000.0, "USD": 100_000.0}
MARKET_TO_CURRENCY = {"CN": "CNY", "HK": "HKD", "US": "USD"}


class PlacePaperOrderRequest(BaseModel):
    code: str = Field(..., min_length=1)
    side: str = Field(..., pattern="^(buy|sell)$")
    quantity: int = Field(..., gt=0)
    analysis_id: Optional[str] = None


def _detect_market_and_code(code: str) -> Tuple[str, str]:
    normalized = str(code or "").strip().upper()
    if normalized.endswith(".HK"):
        return "HK", normalized[:-3].zfill(5)
    if re.fullmatch(r"[A-Z]+", normalized):
        return "US", normalized
    if re.fullmatch(r"\d{4,5}", normalized):
        return "HK", normalized.zfill(5)
    if re.fullmatch(r"\d{6}", normalized):
        return "CN", normalized
    return "CN", normalized.zfill(6) if normalized.isdigit() else normalized


async def _get_or_create_account(db, user_id: str) -> Dict[str, Any]:
    doc = await db.paper_accounts.find_one({"user_id": user_id}, {"_id": 0})
    if doc:
        return doc

    now = now_utc_naive()
    account = {
        "user_id": user_id,
        "cash": DEFAULT_CASH.copy(),
        "realized_pnl": {"CNY": 0.0, "HKD": 0.0, "USD": 0.0},
        "positions": [],
        "created_at": now,
        "updated_at": now,
    }
    await db.paper_accounts.insert_one(account.copy())
    account.pop("_id", None)
    return account


async def _get_market_price(db, market: str, code: str) -> Optional[float]:
    if market == "CN":
        daily = await db.stock_daily_quotes.find_one(
            {"symbol": code, "period": "daily"},
            sort=[("trade_date", -1)],
            projection={"close": 1, "_id": 0},
        )
        if daily and daily.get("close") is not None:
            return float(daily["close"])
        return None

    try:
        service = UnifiedStockService(db)
        quote = await service.get_stock_quote(market, code)
        price = (quote or {}).get("close")
        return float(price) if price is not None else None
    except Exception:
        return None


def _serialize_dt(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    return value


async def _resolve_stock_name(db, market: str, code: str) -> str:
    if market == "CN":
        doc = await db.stock_basic_info.find_one(
            {"$or": [{"code": code}, {"symbol": code}]},
            {"name": 1, "_id": 0},
        )
        if doc and doc.get("name"):
            return str(doc["name"])
        return code

    if market in {"HK", "US"}:
        try:
            service = UnifiedStockService(db)
            info = await service.get_stock_info(market, code)
            name = info.get("name") if isinstance(info, dict) else None
            return str(name) if name else code
        except Exception:
            return code

    return code


async def _build_positions(db, account: Dict[str, Any]) -> List[Dict[str, Any]]:
    positions: List[Dict[str, Any]] = []
    for pos in account.get("positions", []):
        item = dict(pos)
        item["name"] = await _resolve_stock_name(db, item["market"], item["code"])
        price = await _get_market_price(db, item["market"], item["code"])
        quantity = int(item.get("quantity", 0))
        avg_cost = float(item.get("avg_cost", 0.0))
        item["last_price"] = price
        item["market_value"] = round((price or 0.0) * quantity, 2)
        item["unrealized_pnl"] = round(((price or 0.0) - avg_cost) * quantity, 2) if price is not None else None
        item["available_qty"] = quantity
        positions.append(item)
    return positions


async def _build_account_summary(db, account: Dict[str, Any]) -> Dict[str, Any]:
    positions = await _build_positions(db, account)
    positions_value = {"CNY": 0.0, "HKD": 0.0, "USD": 0.0}
    for pos in positions:
        currency = pos.get("currency", "CNY")
        positions_value[currency] = round(
            positions_value.get(currency, 0.0) + float(pos.get("market_value", 0.0) or 0.0), 2
        )

    cash = account.get("cash", DEFAULT_CASH.copy())
    realized_pnl = account.get("realized_pnl", {"CNY": 0.0, "HKD": 0.0, "USD": 0.0})
    equity = {
        "CNY": round(float(cash.get("CNY", 0.0)) + positions_value["CNY"], 2),
        "HKD": round(float(cash.get("HKD", 0.0)) + positions_value["HKD"], 2),
        "USD": round(float(cash.get("USD", 0.0)) + positions_value["USD"], 2),
    }
    return {
        "cash": cash,
        "realized_pnl": realized_pnl,
        "positions_value": positions_value,
        "equity": equity,
        "updated_at": _serialize_dt(account.get("updated_at")),
    }


@router.get("/account")
async def get_paper_account(user: dict = Depends(get_current_user)):
    db = get_mongo_db()
    account = await _get_or_create_account(db, user["id"])
    positions = await _build_positions(db, account)
    summary = await _build_account_summary(db, account)
    return ok(data={"account": summary, "positions": positions})


@router.get("/positions")
async def get_paper_positions(user: dict = Depends(get_current_user)):
    db = get_mongo_db()
    account = await _get_or_create_account(db, user["id"])
    positions = await _build_positions(db, account)
    return ok(data={"items": positions})


@router.get("/orders")
async def get_paper_orders(
    limit: int = Query(50, ge=1, le=200),
    user: dict = Depends(get_current_user),
):
    db = get_mongo_db()
    cursor = db.paper_orders.find(
        {"user_id": user["id"]},
        {"_id": 0},
    ).sort("created_at", -1).limit(limit)
    items = await cursor.to_list(length=limit)
    for item in items:
        item["name"] = await _resolve_stock_name(db, item.get("market", "CN"), item.get("code", ""))
        item["created_at"] = _serialize_dt(item.get("created_at"))
        item["filled_at"] = _serialize_dt(item.get("filled_at"))
    return ok(data={"items": items})


@router.post("/order")
async def place_paper_order(payload: PlacePaperOrderRequest, user: dict = Depends(get_current_user)):
    db = get_mongo_db()
    account = await _get_or_create_account(db, user["id"])

    market, code = _detect_market_and_code(payload.code)
    currency = MARKET_TO_CURRENCY[market]
    price = await _get_market_price(db, market, code)
    if price is None or price <= 0:
        raise HTTPException(status_code=400, detail=f"无法获取 {code} 的最新价格，暂时不能下单")

    quantity = int(payload.quantity)
    amount = round(price * quantity, 2)
    cash = dict(account.get("cash", DEFAULT_CASH.copy()))
    realized_pnl = dict(account.get("realized_pnl", {"CNY": 0.0, "HKD": 0.0, "USD": 0.0}))
    positions = [dict(item) for item in account.get("positions", [])]

    target = next((item for item in positions if item.get("code") == code and item.get("market") == market), None)
    if payload.side == "buy":
        available_cash = float(cash.get(currency, 0.0))
        if available_cash < amount:
            raise HTTPException(status_code=400, detail=f"{currency} 账户可用资金不足")
        cash[currency] = round(available_cash - amount, 2)
        if target:
            old_qty = int(target.get("quantity", 0))
            old_cost = float(target.get("avg_cost", 0.0))
            new_qty = old_qty + quantity
            target["avg_cost"] = round(((old_cost * old_qty) + amount) / new_qty, 4)
            target["quantity"] = new_qty
        else:
            positions.append(
                {
                    "code": code,
                    "market": market,
                    "currency": currency,
                    "quantity": quantity,
                    "avg_cost": round(price, 4),
                }
            )
    else:
        if not target or int(target.get("quantity", 0)) < quantity:
            raise HTTPException(status_code=400, detail=f"{code} 持仓不足，不能卖出")
        old_qty = int(target.get("quantity", 0))
        avg_cost = float(target.get("avg_cost", 0.0))
        target["quantity"] = old_qty - quantity
        proceeds = round(amount, 2)
        cash[currency] = round(float(cash.get(currency, 0.0)) + proceeds, 2)
        realized_pnl[currency] = round(float(realized_pnl.get(currency, 0.0)) + (price - avg_cost) * quantity, 2)
        if target["quantity"] <= 0:
            positions = [item for item in positions if not (item.get("code") == code and item.get("market") == market)]

    now = now_utc_naive()
    await db.paper_accounts.update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "cash": cash,
                "realized_pnl": realized_pnl,
                "positions": positions,
                "updated_at": now,
            }
        },
        upsert=True,
    )

    order = {
        "user_id": user["id"],
        "code": code,
        "name": await _resolve_stock_name(db, market, code),
        "market": market,
        "currency": currency,
        "side": payload.side,
        "quantity": quantity,
        "price": round(price, 4),
        "amount": amount,
        "status": "filled",
        "analysis_id": payload.analysis_id,
        "created_at": now,
        "filled_at": now,
    }
    await db.paper_orders.insert_one(order.copy())
    order["created_at"] = order["created_at"].isoformat()
    order["filled_at"] = order["filled_at"].isoformat()
    return ok(data={"order": order}, message="下单成功")


@router.post("/reset")
async def reset_paper_account(
    confirm: bool = Query(False),
    user: dict = Depends(get_current_user),
):
    if not confirm:
        raise HTTPException(status_code=400, detail="请确认重置操作")

    db = get_mongo_db()
    now = now_utc_naive()
    await db.paper_accounts.update_one(
        {"user_id": user["id"]},
        {
            "$set": {
                "cash": DEFAULT_CASH.copy(),
                "realized_pnl": {"CNY": 0.0, "HKD": 0.0, "USD": 0.0},
                "positions": [],
                "updated_at": now,
            },
            "$setOnInsert": {"created_at": now},
        },
        upsert=True,
    )
    await db.paper_orders.delete_many({"user_id": user["id"]})
    return ok(data={"message": "账户已重置", "cash": DEFAULT_CASH.copy()})
