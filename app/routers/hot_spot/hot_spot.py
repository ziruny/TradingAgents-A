"""
热点推送路由

提供热点推送相关的 API 接口
"""

import logging
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, Field

from app.routers.core.auth import get_current_user
from app.core.database import get_mongo_db
from app.services.hot_spot import HotSpotService, HotSpotConfigService
from app.models.hot_spot import HotSpotConfig, HotSpotConfigBase

router = APIRouter()
logger = logging.getLogger("webapi")


def _is_report_usable(report: Optional[Dict[str, Any]]) -> bool:
    """判断热点报告是否包含可展示的有效内容。"""
    if not isinstance(report, dict) or not report:
        return False

    key_events = report.get("key_events") or []
    industry_impact = report.get("industry_impact") or []
    return bool(key_events or industry_impact)


# ==================== 请求/响应模型 ====================

class ConfigResponse(BaseModel):
    """配置响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class IndustryResponse(BaseModel):
    """行业响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


class StockResponse(BaseModel):
    """股票响应"""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None


# ==================== API 接口 ====================

@router.get("/theories", response_model=Dict[str, Any])
async def get_theories():
    """
    获取技术分析理论列表
    
    此接口从统一的技术分析理论常量获取理论列表，
    确保热点推送配置与高级技术分析保持同步。
    """
    try:
        # 从统一常量获取理论定义
        from app.constants.technical_theories import get_enabled_theories
        
        # 获取所有启用的理论
        theories = get_enabled_theories()
        
        return {
            'success': True,
            'message': '查询成功',
            'theories': theories
        }
        
    except Exception as e:
        logger.error(f"获取理论列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取理论列表失败: {str(e)}")


@router.get("/config", response_model=ConfigResponse)
async def get_config(
    user: dict = Depends(get_current_user)
):
    """
    获取用户配置
    
    返回用户的热点推送配置，如果用户没有配置则返回默认配置。
    """
    try:
        user_id = user.get('_id') or user.get('id')
        
        db = get_mongo_db()
        config_service = HotSpotConfigService(db=db)
        
        config = await config_service.get_user_config(user_id)
        
        # 转换为 HotSpotConfigBase（不包含 user_id）
        config_dict = config.dict(exclude={'user_id', 'config_type', 'updated_at'})
        
        return ConfigResponse(
            success=True,
            message='查询成功',
            data=config_dict
        )
        
    except Exception as e:
        logger.error(f"获取配置失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取配置失败: {str(e)}")


@router.post("/config", response_model=ConfigResponse)
async def save_config(
    config_data: HotSpotConfigBase,
    user: dict = Depends(get_current_user)
):
    """
    保存用户配置
    
    保存用户的热点推送配置，包括理论权重、舆情/技术权重、市值筛选等。
    """
    try:
        user_id = user.get('_id') or user.get('id')
        
        db = get_mongo_db()
        config_service = HotSpotConfigService(db=db)
        
        # 创建完整的配置对象（包含 user_id）
        config = HotSpotConfig(
            user_id=user_id,
            **config_data.dict()
        )
        
        # 保存配置
        success = await config_service.save_user_config(user_id, config)
        
        if success:
            # 返回配置（不包含 user_id）
            config_dict = config.dict(exclude={'user_id', 'config_type', 'updated_at'})
            return ConfigResponse(
                success=True,
                message='配置保存成功',
                data=config_dict
            )
        else:
            raise HTTPException(status_code=400, detail='配置保存失败')
        
    except ValueError as e:
        logger.error(f"配置验证失败: {e}")
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"保存配置失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"保存配置失败: {str(e)}")


@router.get("/presets", response_model=Dict[str, Any])
async def get_presets():
    """
    获取预设策略
    
    返回系统预设的三种策略：激进、稳健、保守。
    """
    try:
        presets = HotSpotConfigService.get_presets()
        
        return {
            'success': True,
            'message': '查询成功',
            'presets': presets
        }
        
    except Exception as e:
        logger.error(f"获取预设策略失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取预设策略失败: {str(e)}")


@router.get("/hot-industries", response_model=IndustryResponse)
async def get_hot_industries(
    days: int = Query(7, description="查询天数"),
    min_news: int = Query(5, description="最小新闻数量"),
    user: dict = Depends(get_current_user)
):
    """
    获取舆情热点行业
    
    返回最近N天内新闻数量最多、舆情热度最高的行业列表。
    """
    try:
        db = get_mongo_db()
        service = HotSpotService(db=db)
        
        industries = await service.get_hot_industries(
            days=days,
            min_news=min_news
        )
        
        return IndustryResponse(
            success=True,
            message='查询成功',
            data={
                'industries': industries,
                'total': len(industries)
            }
        )
        
    except Exception as e:
        logger.error(f"获取热点行业失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取热点行业失败: {str(e)}")


@router.get("/industry-stocks", response_model=StockResponse)
async def get_industry_stocks(
    industry: str = Query(..., description="行业名称"),
    min_composite_score: float = Query(60.0, description="最小综合评分"),
    limit: int = Query(20, description="返回数量"),
    use_custom_config: bool = Query(True, description="是否使用用户自定义配置"),
    min_market_cap: Optional[float] = Query(None, description="最小市值（元）"),
    max_market_cap: Optional[float] = Query(None, description="最大市值（元）"),
    user: dict = Depends(get_current_user)
):
    """
    获取行业推荐股票
    
    根据用户配置的权重，计算行业内股票的综合评分，
    返回评分最高的股票列表。
    
    市值筛选参数：
    - min_market_cap: 最小市值（元），例如 5000000000 表示 50亿
    - max_market_cap: 最大市值（元），例如 100000000000 表示 1000亿
    """
    try:
        user_id = user.get('_id') or user.get('id')
        
        db = get_mongo_db()
        service = HotSpotService(db=db)
        config_service = HotSpotConfigService(db=db)
        
        # 获取配置
        if use_custom_config:
            config = await config_service.get_user_config(user_id)
        else:
            config = config_service.get_default_config()
        
        # 创建市值筛选器（如果提供了参数）
        market_cap_filter = None
        if min_market_cap is not None or max_market_cap is not None:
            from app.models.hot_spot import MarketCapFilter
            market_cap_filter = MarketCapFilter(
                min=min_market_cap or 0,
                max=max_market_cap or 10**15
            )
        
        # 获取推荐股票
        result = await service.get_industry_stocks(
            industry=industry,
            config=config,
            min_score=min_composite_score,
            limit=limit,
            market_cap_filter=market_cap_filter
        )
        
        return StockResponse(
            success=True,
            message='查询成功',
            data=result
        )
        
    except Exception as e:
        logger.error(f"获取行业股票失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取行业股票失败: {str(e)}")


@router.get("/top-picks", response_model=StockResponse)
async def get_top_picks(
    limit: int = Query(20, description="返回数量"),
    min_composite_score: float = Query(70.0, description="最小综合评分"),
    use_custom_config: bool = Query(True, description="是否使用用户自定义配置"),
    min_market_cap: Optional[float] = Query(None, description="最小市值（元）"),
    max_market_cap: Optional[float] = Query(None, description="最大市值（元）"),
    user: dict = Depends(get_current_user)
):
    """
    获取综合推荐列表（跨行业）
    
    从所有热点行业中筛选出综合评分最高的股票，
    适合快速查看市场热点。
    
    市值筛选参数：
    - min_market_cap: 最小市值（元），例如 5000000000 表示 50亿
    - max_market_cap: 最大市值（元），例如 100000000000 表示 1000亿
    """
    try:
        user_id = user.get('_id') or user.get('id')
        
        db = get_mongo_db()
        service = HotSpotService(db=db)
        config_service = HotSpotConfigService(db=db)
        
        # 获取配置
        if use_custom_config:
            config = await config_service.get_user_config(user_id)
        else:
            config = config_service.get_default_config()
        
        # 创建市值筛选器（如果提供了参数）
        market_cap_filter = None
        if min_market_cap is not None or max_market_cap is not None:
            from app.models.hot_spot import MarketCapFilter
            market_cap_filter = MarketCapFilter(
                min=min_market_cap or 0,
                max=max_market_cap or 10**15
            )
        
        # 获取综合推荐
        stocks = await service.get_top_picks(
            limit=limit,
            config=config,
            min_score=min_composite_score,
            market_cap_filter=market_cap_filter
        )
        
        return StockResponse(
            success=True,
            message='查询成功',
            data={
                'stocks': stocks,
                'total': len(stocks)
            }
        )
        
    except Exception as e:
        logger.error(f"获取综合推荐失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取综合推荐失败: {str(e)}")


@router.get("/latest-report", response_model=Dict[str, Any])
async def get_latest_report(
    user: dict = Depends(get_current_user)
):
    """
    获取最新分析报告（包含关键事件和行业影响）
    
    返回最新的热点推送分析报告，包含：
    - key_events: 关键事件列表
    - industry_impact: 行业影响列表
    """
    try:
        db = get_mongo_db()
        
        cursor = db.hot_spot_sentiment.find(
            {
                "analysis_type": "global",
                "status": "completed"
            },
            sort=[("analyzed_at", -1)]
        ).limit(10)
        reports = await cursor.to_list(length=10)
        latest_report = next(
            (item for item in reports if _is_report_usable(item.get("report"))),
            None
        )

        if not latest_report:
            return {
                'success': False,
                'message': '暂无分析报告',
                'data': None
            }
        
        # 提取报告数据
        report = latest_report["report"]
        
        return {
            'success': True,
            'message': '查询成功',
            'data': {
                'report': report,
                'analyzed_at': latest_report.get('analyzed_at')
            }
        }
        
    except Exception as e:
        logger.error(f"获取最新报告失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取最新报告失败: {str(e)}")


@router.get("/platforms", response_model=Dict[str, Any])
async def get_platforms():
    """
    获取支持的新闻平台列表
    
    返回系统支持的所有新闻平台，用于关键词配置页面。
    只返回可用的平台（不包括失败的渠道）。
    
    数据来源：app/constants/news_platforms.py（统一管理）
    """
    try:
        # 🔥 从统一配置获取平台列表
        from app.constants.news_platforms import get_all_platforms
        
        platforms = get_all_platforms()
        
        return {
            'success': True,
            'message': '查询成功',
            'data': platforms
        }
        
    except Exception as e:
        logger.error(f"获取平台列表失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取平台列表失败: {str(e)}")


@router.get("/news-analysis/{analysis_id}", response_model=Dict[str, Any])
async def get_news_analysis(
    analysis_id: str,
    user: dict = Depends(get_current_user)
):
    """
    获取新闻分析详情
    
    返回指定分析ID的逐条新闻分析结果，包括：
    - 新闻标题、URL、平台
    - 多维度评分（语义、时间、热度、综合）
    - 两轮分析过程（市场分析师 + 情绪分析师）
    - 最终结论（行业、事件类型、风险等级、情绪）
    
    Args:
        analysis_id: 分析ID
        
    Returns:
        {
            "success": true,
            "message": "查询成功",
            "data": {
                "analysis_id": "xxx",
                "analyzed_at": "2026-03-03T10:00:00Z",
                "news_analysis": [...],
                "config_snapshot": {...},
                "statistics": {...}
            }
        }
    """
    try:
        db = get_mongo_db()
        
        # 查询分析报告
        report = await db.hot_spot_sentiment.find_one(
            {"analysis_id": analysis_id},
            {
                "analysis_id": 1,
                "analyzed_at": 1,
                "news_analysis": 1,
                "config_snapshot": 1,
                "report.statistics": 1,
                "_id": 0
            }
        )
        
        if not report:
            raise HTTPException(status_code=404, detail=f"分析报告不存在: {analysis_id}")
        
        # 检查是否有 news_analysis 字段
        news_analysis = report.get("news_analysis", [])
        
        if not news_analysis:
            return {
                'success': False,
                'message': '此分析报告未启用逐条新闻分析',
                'data': {
                    'analysis_id': analysis_id,
                    'analyzed_at': report.get('analyzed_at'),
                    'news_analysis': [],
                    'config_snapshot': report.get('config_snapshot', {}),
                    'statistics': report.get('report', {}).get('statistics', {})
                }
            }
        
        # 计算统计信息
        statistics = report.get('report', {}).get('statistics', {})
        statistics['analyzed_news_count'] = len(news_analysis)
        
        # 计算平均得分
        if news_analysis:
            avg_composite_score = sum(n.get('composite_score', 0) for n in news_analysis) / len(news_analysis)
            statistics['avg_composite_score'] = round(avg_composite_score, 2)
        
        return {
            'success': True,
            'message': '查询成功',
            'data': {
                'analysis_id': report.get('analysis_id'),
                'analyzed_at': report.get('analyzed_at'),
                'news_analysis': news_analysis,
                'config_snapshot': report.get('config_snapshot', {}),
                'statistics': statistics
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取新闻分析详情失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取新闻分析详情失败: {str(e)}")


@router.get("/news-analysis/{analysis_id}/by-industry", response_model=Dict[str, Any])
async def get_news_by_industry(
    analysis_id: str,
    industry: str = Query(..., description="行业名称"),
    user: dict = Depends(get_current_user)
):
    """
    按行业筛选新闻分析
    
    从指定分析报告中筛选出与指定行业相关的新闻。
    
    Args:
        analysis_id: 分析ID
        industry: 行业名称
        
    Returns:
        {
            "success": true,
            "message": "查询成功",
            "data": {
                "industry": "软件服务",
                "news_count": 15,
                "news_list": [...]
            }
        }
    """
    try:
        db = get_mongo_db()
        
        # 查询分析报告
        report = await db.hot_spot_sentiment.find_one(
            {"analysis_id": analysis_id},
            {
                "news_analysis": 1,
                "_id": 0
            }
        )
        
        if not report:
            raise HTTPException(status_code=404, detail=f"分析报告不存在: {analysis_id}")
        
        news_analysis = report.get("news_analysis", [])
        
        if not news_analysis:
            return {
                'success': False,
                'message': '此分析报告未启用逐条新闻分析',
                'data': {
                    'industry': industry,
                    'news_count': 0,
                    'news_list': []
                }
            }
        
        # 筛选与指定行业相关的新闻
        filtered_news = []
        for news in news_analysis:
            final_conclusion = news.get('final_conclusion', {})
            news_industry = final_conclusion.get('industry', '')
            
            # 匹配行业名称（支持部分匹配）
            if industry.lower() in news_industry.lower() or news_industry.lower() in industry.lower():
                filtered_news.append(news)
        
        return {
            'success': True,
            'message': '查询成功',
            'data': {
                'industry': industry,
                'news_count': len(filtered_news),
                'news_list': filtered_news
            }
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"按行业筛选新闻失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"按行业筛选新闻失败: {str(e)}")


@router.get("/latest-analysis-id", response_model=Dict[str, Any])
async def get_latest_analysis_id(
    user: dict = Depends(get_current_user)
):
    """
    获取最新的分析ID
    
    返回最新完成的舆情分析报告的 analysis_id，
    用于前端跳转到新闻分析详情页面。
    
    Returns:
        {
            "success": true,
            "message": "查询成功",
            "data": {
                "analysis_id": "xxx",
                "analyzed_at": "2026-03-03T10:00:00Z"
            }
        }
    """
    try:
        db = get_mongo_db()
        
        # 查询最新的分析报告
        report = await db.hot_spot_sentiment.find_one(
            {"status": "completed"},
            {"analysis_id": 1, "analyzed_at": 1, "_id": 0},
            sort=[("analyzed_at", -1)]
        )
        
        if not report:
            return {
                'success': False,
                'message': '暂无分析报告',
                'data': None
            }
        
        return {
            'success': True,
            'message': '查询成功',
            'data': {
                'analysis_id': report.get('analysis_id'),
                'analyzed_at': report.get('analyzed_at')
            }
        }
        
    except Exception as e:
        logger.error(f"获取最新分析ID失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"获取最新分析ID失败: {str(e)}")
