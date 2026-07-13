from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.models.subscription import AllowedModelRef


class AdminUpdateSubscriptionRequest(BaseModel):
    ends_at: Optional[datetime] = None
    markets_allowed: Optional[List[str]] = None
    models_allowed: Optional[List[AllowedModelRef]] = None
    quota_total: Optional[int] = None
    quota_remaining: Optional[int] = None
    status: Optional[str] = None
