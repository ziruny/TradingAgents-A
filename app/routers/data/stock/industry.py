"""
行业信息 API 路由

提供申万行业信息相关的 REST API 接口

架构约束说明：查询接口（/{stock_code}, /list）依赖 IndustrySyncService，
但内部查询方法只读 MongoDB（stock_basic_info）。同步和查询共享同一个 Service 类，
这违反了数据层解耦原则中「查询不应依赖同步服务」的要求。
TODO(阶段4): 查询接口应使用独立的 IndustryQueryService，与同步入口分离。
"""

from fastapi import APIRouter, Depends, Query, BackgroundTasks
from typing import Optional
import logging

from app.services.data.sync.industry_sync_service import get_industry_sync_service, IndustrySyncService
from app.core.response import ok, fail

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/industry", tags=["行业信息"])


@router.get("/sync/status")
async def get_sync_status(
    service: IndustrySyncService = Depends(get_industry_sync_service)
):
    """
    获取行业信息同步状态
    """
    try:
        status = await service.get_status()
        return ok(data=status)
    except Exception as e:
        logger.error(f"获取同步状态失败: {str(e)}", exc_info=True)
        return fail(message=f"获取同步状态失败: {str(e)}")


@router.post("/sync/trigger")
async def trigger_sync(
    background_tasks: BackgroundTasks,
    force: bool = Query(False, description="是否强制运行"),
    skip_existing: bool = Query(True, description="是否跳过已有行业数据的股票"),
    service: IndustrySyncService = Depends(get_industry_sync_service)
):
    """
    手动触发行业信息同步任务
    """
    try:
        # 在后台执行同步任务
        background_tasks.add_task(service.sync_all_stocks, force, skip_existing)
        
        return ok(
            data={
                "message": "行业信息同步任务已启动",
                "force": force,
                "skip_existing": skip_existing
            }
        )
    except Exception as e:
        logger.error(f"触发同步任务失败: {str(e)}", exc_info=True)
        return fail(message=f"触发同步任务失败: {str(e)}")


@router.get("/{stock_code}")
async def get_stock_industry(
    stock_code: str,
    service: IndustrySyncService = Depends(get_industry_sync_service)
):
    """
    获取指定股票的行业信息
    """
    try:
        industry = await service.get_stock_industry(stock_code)
        
        if not industry:
            return fail(message=f"未找到股票 {stock_code} 的行业信息")
        
        return ok(data=industry)
    except Exception as e:
        logger.error(f"获取行业信息失败: {str(e)}", exc_info=True)
        return fail(message=f"获取行业信息失败: {str(e)}")


@router.post("/sync/{stock_code}")
async def sync_single_stock(
    stock_code: str,
    service: IndustrySyncService = Depends(get_industry_sync_service)
):
    """
    同步单只股票的行业信息
    """
    try:
        success = await service.sync_single_stock(stock_code)
        
        if success:
            return ok(data={"message": f"股票 {stock_code} 行业信息同步成功"})
        else:
            return fail(message=f"股票 {stock_code} 行业信息同步失败")
    except Exception as e:
        logger.error(f"同步行业信息失败: {str(e)}", exc_info=True)
        return fail(message=f"同步行业信息失败: {str(e)}")


@router.get("/list")
async def get_industry_list(
    service: IndustrySyncService = Depends(get_industry_sync_service)
):
    """
    获取所有行业列表（包含一二级关联关系）
    
    返回格式：
    {
      "level1": [
        {
          "code": "710000",
          "name": "计算机",
          "level2": [
            {"code": "710400", "name": "软件开发"},
            {"code": "710500", "name": "IT服务"}
          ]
        }
      ]
    }
    """
    try:
        industries = await service.get_industry_list()
        return ok(data=industries)
    except Exception as e:
        logger.error(f"获取行业列表失败: {str(e)}", exc_info=True)
        return fail(message=f"获取行业列表失败: {str(e)}")
