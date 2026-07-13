from __future__ import annotations

from typing import Callable, Iterable, Optional, Set

from fastapi import Depends, HTTPException, status

from app.routers.core.auth import get_current_user
from app.services.core.rbac_service import rbac_service


def require_permissions(required: Iterable[str]) -> Callable:
    required_set: Set[str] = {str(x) for x in required}

    async def _dep(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user.get("is_admin"):
            return current_user

        perms = await rbac_service.get_permissions_for_user(user=current_user)
        if "*" in perms:
            return current_user

        missing = [p for p in required_set if p not in perms]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="forbidden",
            )

        return current_user

    return _dep


def require_any_permission(options: Iterable[str]) -> Callable:
    option_set: Set[str] = {str(x) for x in options}

    async def _dep(current_user: dict = Depends(get_current_user)) -> dict:
        if current_user.get("is_admin"):
            return current_user

        perms = await rbac_service.get_permissions_for_user(user=current_user)
        if "*" in perms:
            return current_user

        if not (perms & option_set):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="forbidden")

        return current_user

    return _dep
