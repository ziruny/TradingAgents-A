"""
分析API路由
负责任务管理
"""

from fastapi import APIRouter, Depends

from app.routers.core.auth import get_current_user
from .analysis import task_management

router = APIRouter(dependencies=[Depends(get_current_user)])

router.include_router(task_management.router, tags=["任务管理"])
