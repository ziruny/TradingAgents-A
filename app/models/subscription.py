from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict


class AllowedModelRef(BaseModel):
    provider: str
    model_name: str


class SubscriptionCreateRequest(BaseModel):
    user_id: str
    plan_id: Optional[str] = None
    plan_snapshot: Optional[dict] = None
    plan_code: str = "trial"
    plan_name: str = "试用"
    is_trial: bool = True
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    markets_allowed: List[str] = Field(default_factory=list)
    models_allowed: List[AllowedModelRef] = Field(default_factory=list)
    quota_total: int = 0


class SubscriptionDoc(BaseModel):
    id: Optional[str] = Field(default=None, alias="_id")
    user_id: str
    plan_id: Optional[str] = None
    plan_snapshot: Optional[dict] = None
    plan_code: str
    plan_name: str
    is_trial: bool = True
    starts_at: datetime
    ends_at: Optional[datetime] = None
    markets_allowed: List[str] = Field(default_factory=list)
    models_allowed: List[AllowedModelRef] = Field(default_factory=list)
    quota_total: int = 0
    quota_remaining: int = 0
    status: str = "active"  # active/expired/canceled
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    model_config = ConfigDict(populate_by_name=True)


class SubscriptionMeResponse(BaseModel):
    has_subscription: bool
    subscription: Optional[SubscriptionDoc] = None


class AdminGrantSubscriptionRequest(BaseModel):
    user_id: str
    plan_id: Optional[str] = None
    plan_code: Optional[str] = None
    plan_name: Optional[str] = None
    is_trial: Optional[bool] = None
    duration_days: Optional[int] = None
    starts_at: Optional[datetime] = None
    ends_at: Optional[datetime] = None
    markets_allowed: List[str] = Field(default_factory=list)
    models_allowed: List[AllowedModelRef] = Field(default_factory=list)
    quota_total: int = 0


class AdminGrantSubscriptionResponse(BaseModel):
    success: bool
    subscription: SubscriptionDoc
