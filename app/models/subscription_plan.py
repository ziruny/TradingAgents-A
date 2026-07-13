from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Literal

from pydantic import BaseModel, Field, ConfigDict

from app.models.subscription import AllowedModelRef


class SubscriptionPlanCreateRequest(BaseModel):
    plan_code: str
    plan_name: str

    # per_use / monthly_quota / monthly_unlimited
    billing_type: Literal["per_use", "monthly_quota", "monthly_unlimited"] = "per_use"

    # pricing placeholders (for future payment integration)
    price_cents: Optional[int] = None
    currency: Optional[str] = None

    # subscription duration in days (monthly is typically 30)
    duration_days: Optional[int] = None

    # entitlement template
    quota_total: Optional[int] = None
    markets_allowed: List[str] = Field(default_factory=list)
    models_allowed: List[AllowedModelRef] = Field(default_factory=list)

    enabled: bool = True


class SubscriptionPlanUpdateRequest(BaseModel):
    plan_name: Optional[str] = None
    billing_type: Optional[Literal["per_use", "monthly_quota", "monthly_unlimited"]] = None

    price_cents: Optional[int] = None
    currency: Optional[str] = None

    duration_days: Optional[int] = None

    quota_total: Optional[int] = None
    markets_allowed: Optional[List[str]] = None
    models_allowed: Optional[List[AllowedModelRef]] = None

    enabled: Optional[bool] = None


class SubscriptionPlanDoc(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")

    plan_code: str
    plan_name: str

    billing_type: Literal["per_use", "monthly_quota", "monthly_unlimited"] = "per_use"

    price_cents: Optional[int] = None
    currency: Optional[str] = None

    duration_days: Optional[int] = None

    quota_total: Optional[int] = None
    markets_allowed: List[str] = Field(default_factory=list)
    models_allowed: List[AllowedModelRef] = Field(default_factory=list)

    enabled: bool = True

    deleted_at: Optional[datetime] = None

    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(populate_by_name=True)
