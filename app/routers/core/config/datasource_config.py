"""
数据源配置管理路由
提供市场分类和数据源分组的API接口
"""

import logging
from typing import List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.routers.core.auth import get_current_user
from app.core.rbac import require_permissions
from app.models.config import (
    DataSourceConfigRequest, DataSourceConfig, MarketCategory, 
    MarketCategoryRequest, DataSourceGrouping, DataSourceGroupingRequest,
    DataSourceOrderRequest, ConfigTestRequest, ConfigTestResponse
)
from app.services.core.config.config_service import config_service
from app.services.system.operation_log_service import log_operation
from app.models.operation_log import ActionType

router = APIRouter(
    prefix="",
    tags=["配置管理-数据源"],
)
logger = logging.getLogger("webapi")


class SetDefaultRequest(BaseModel):
    """设置默认配置请求"""
    name: str


@router.get("/datasource/types", response_model=List[Dict[str, str]])
async def get_datasource_types(
    current_user: dict = Depends(require_permissions(["app.analysis.access"]))
):
    """
    获取所有可用的数据源类型
    
    返回数据源类型列表，包含类型值、显示名称、注册链接等信息
    """
    from app.models.config import DataSourceType
    
    # 数据源类型元数据（显示名称、注册链接、说明等）
    datasource_metadata = {
        # 中国市场数据源
        DataSourceType.TUSHARE: {
            "label": "Tushare",
            "register_url": "https://tushare.pro/register?reg=tacn",
            "register_guide": "如果您还没有 Tushare 账号，请先注册并获取 Token：",
            "category": "china"
        },
        DataSourceType.AKSHARE: {
            "label": "AKShare",
            "register_url": "https://akshare.akfamily.xyz/",
            "register_guide": "AKShare 是开源免费的金融数据接口库，无需注册即可使用。访问官网了解更多：",
            "category": "china"
        },
        DataSourceType.BAOSTOCK: {
            "label": "BaoStock",
            "register_url": "http://baostock.com/",
            "register_guide": "BaoStock 是开源免费的证券数据平台，无需注册即可使用。访问官网了解更多：",
            "category": "china"
        },
        # 美股数据源
        DataSourceType.FINNHUB: {
            "label": "Finnhub",
            "register_url": "https://finnhub.io/register",
            "register_guide": "如果您还没有 Finnhub 账号，请先注册并获取 API Key：",
            "category": "us"
        },
        DataSourceType.YAHOO_FINANCE: {
            "label": "Yahoo Finance",
            "register_url": "https://finance.yahoo.com/",
            "register_guide": "Yahoo Finance 提供免费的金融数据，部分功能无需注册。访问官网了解更多：",
            "category": "us"
        },
        DataSourceType.ALPHA_VANTAGE: {
            "label": "Alpha Vantage",
            "register_url": "https://www.alphavantage.co/support/#api-key",
            "register_guide": "如果您还没有 Alpha Vantage 账号，请先注册并获取免费 API Key：",
            "category": "us"
        },
        DataSourceType.IEX_CLOUD: {
            "label": "IEX Cloud",
            "register_url": "https://iexcloud.io/cloud-login#/register",
            "register_guide": "如果您还没有 IEX Cloud 账号，请先注册并获取 API Token：",
            "category": "us"
        },
        # 数字货币数据源
        DataSourceType.BINANCE: {
            "label": "Binance",
            "register_url": "https://www.binance.com/",
            "register_guide": "Binance 是全球领先的数字货币交易所，公开 API 无需注册即可使用。访问官网了解更多：",
            "category": "crypto"
        },
        # 专业数据源
        DataSourceType.WIND: {
            "label": "Wind 万得",
            "register_url": "https://www.wind.com.cn/",
            "register_guide": "Wind 是专业的金融数据服务商，需要购买商业授权。访问官网了解更多：",
            "category": "professional"
        },
        DataSourceType.CHOICE: {
            "label": "东方财富 Choice",
            "register_url": "https://choice.eastmoney.com/",
            "register_guide": "Choice 是专业的金融数据终端，需要购买商业授权。访问官网了解更多：",
            "category": "professional"
        },
        # 其他数据源
        DataSourceType.QUANDL: {
            "label": "Quandl",
            "register_url": "https://www.quandl.com/sign-up",
            "register_guide": "如果您还没有 Quandl 账号，请先注册并获取 API Key：",
            "category": "other"
        },
        DataSourceType.LOCAL_FILE: {
            "label": "本地文件",
            "register_url": "",
            "register_guide": "",
            "category": "other"
        },
        DataSourceType.CUSTOM: {
            "label": "自定义",
            "register_url": "",
            "register_guide": "",
            "category": "other"
        },
    }
    
    # 构建返回列表
    result = []
    for ds_type in DataSourceType:
        # 跳过 MONGODB（内部使用）
        if ds_type == DataSourceType.MONGODB:
            continue
            
        metadata = datasource_metadata.get(ds_type, {})
        result.append({
            "value": ds_type.value,
            "label": metadata.get("label", ds_type.value),
            "register_url": metadata.get("register_url", ""),
            "register_guide": metadata.get("register_guide", ""),
            "category": metadata.get("category", "other")
        })
    
    return result


@router.get("/datasource", response_model=List[DataSourceConfig])
async def get_data_source_configs(
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """获取所有数据源配置"""
    try:
        config = await config_service.get_system_config()
        if not config:
            return []
        return _sanitize_datasource_configs(config.data_source_configs)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取数据源配置失败: {str(e)}"
        )


@router.put("/datasource/{name}", response_model=dict)
async def update_data_source_config(
    name: str,
    request: DataSourceConfigRequest,
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """更新数据源配置"""
    try:
        config = await config_service.get_system_config()
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="系统配置不存在"
            )

        from app.utils.api_key_utils import should_skip_api_key_update, is_valid_api_key

        def _truncate_api_key(api_key: str, prefix_len: int = 6, suffix_len: int = 6) -> str:
            if not api_key or len(api_key) <= prefix_len + suffix_len:
                return api_key
            return f"{api_key[:prefix_len]}...{api_key[-suffix_len:]}"

        for i, ds_config in enumerate(config.data_source_configs):
            if ds_config.name == name:
                _req = request.model_dump()

                if 'api_key' in _req:
                    api_key = _req.get('api_key')
                    if api_key is None or api_key == '':
                        _req['api_key'] = ds_config.api_key or ""
                    elif api_key and "..." in api_key:
                        if ds_config.api_key:
                            truncated_db_key = _truncate_api_key(ds_config.api_key)
                            if api_key == truncated_db_key:
                                _req['api_key'] = ds_config.api_key
                            else:
                                raise HTTPException(
                                    status_code=status.HTTP_400_BAD_REQUEST,
                                    detail="API Key 格式错误：检测到截断标记但与数据库中的值不匹配"
                                )
                        else:
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail="API Key 格式错误：请输入完整的 API Key"
                            )
                    elif should_skip_api_key_update(api_key):
                        _req['api_key'] = ds_config.api_key or ""
                    elif not is_valid_api_key(api_key):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"API Key 无效：长度必须大于 10 个字符"
                        )

                if 'api_secret' in _req:
                    api_secret = _req.get('api_secret')
                    if api_secret is None or api_secret == '':
                        _req['api_secret'] = ds_config.api_secret or ""
                    elif api_secret and "..." in api_secret:
                        if ds_config.api_secret:
                            truncated_db_secret = _truncate_api_key(ds_config.api_secret)
                            if api_secret == truncated_db_secret:
                                _req['api_secret'] = ds_config.api_secret
                            else:
                                raise HTTPException(
                                    status_code=status.HTTP_400_BAD_REQUEST,
                                    detail="API Secret 格式错误"
                                )
                        else:
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail="API Secret 格式错误"
                            )
                    elif should_skip_api_key_update(api_secret):
                        _req['api_secret'] = ds_config.api_secret or ""
                    elif not is_valid_api_key(api_secret):
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="API Secret 无效"
                        )

                updated_config = DataSourceConfig(**_req)
                config.data_source_configs[i] = updated_config

                success = await config_service.save_system_config(config)
                if success:
                    new_categories = set(_req.get('market_categories', []))
                    current_groupings = await config_service.get_datasource_groupings()
                    current_categories = set(
                        g.market_category_id
                        for g in current_groupings
                        if g.data_source_type.lower() == name.lower()
                    )

                    to_add = new_categories - current_categories
                    for category_id in to_add:
                        try:
                            grouping = DataSourceGrouping(
                                data_source_type=name.lower(),
                                market_category_id=category_id,
                                priority=updated_config.priority,
                                enabled=updated_config.enabled
                            )
                            await config_service.add_datasource_to_category(grouping)
                        except Exception as e:
                            logger.warning(f"添加数据源分组失败: {str(e)}")

                    to_remove = current_categories - new_categories
                    for category_id in to_remove:
                        try:
                            await config_service.remove_datasource_from_category(name, category_id)
                        except Exception as e:
                            logger.warning(f"删除数据源分组失败: {str(e)}")

                    try:
                        await log_operation(
                            user_id=str(current_user.get("id", "")),
                            username=current_user.get("username", "unknown"),
                            action_type=ActionType.CONFIG_MANAGEMENT,
                            action="update_data_source_config",
                            details={"name": name, "market_categories": list(new_categories)},
                            success=True,
                        )
                    except Exception:
                        pass
                    
                    try:
                        from tradingagents.dataflows.config_manager import get_config_manager
                        config_manager = get_config_manager()
                        config_manager.refresh_cache()
                        logger.info("✅ [配置更新] 已刷新配置管理器缓存")
                    except Exception as e:
                        logger.warning(f"⚠️ [配置更新] 刷新配置缓存失败: {e}")
                    
                    return {"message": "数据源配置更新成功"}
                else:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="数据源配置更新失败"
                    )

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="数据源配置不存在"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新数据源配置失败: {str(e)}"
        )


@router.delete("/datasource/{name}", response_model=dict)
async def delete_data_source_config(
    name: str,
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """删除数据源配置"""
    try:
        config = await config_service.get_system_config()
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="系统配置不存在"
            )

        for i, ds_config in enumerate(config.data_source_configs):
            if ds_config.name == name:
                config.data_source_configs.pop(i)

                success = await config_service.save_system_config(config)
                if success:
                    try:
                        await log_operation(
                            user_id=str(current_user.get("id", "")),
                            username=current_user.get("username", "unknown"),
                            action_type=ActionType.CONFIG_MANAGEMENT,
                            action="delete_data_source_config",
                            details={"name": name},
                            success=True,
                        )
                    except Exception:
                        pass
                    return {"message": "数据源配置删除成功"}
                else:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail="数据源配置删除失败"
                    )

        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="数据源配置不存在"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除数据源配置失败: {str(e)}"
        )


def _sanitize_datasource_configs(items):
    """脱敏数据源配置"""
    try:
        from app.utils.api_key_utils import (
            is_valid_api_key,
            truncate_api_key,
            get_env_api_key_for_datasource
        )

        result = []
        for item in items:
            data = item.model_dump()
            db_key = data.get("api_key")
            if is_valid_api_key(db_key):
                data["api_key"] = truncate_api_key(db_key)
            else:
                ds_type = data.get("type")
                if isinstance(ds_type, str):
                    env_key = get_env_api_key_for_datasource(ds_type)
                    if env_key:
                        data["api_key"] = truncate_api_key(env_key)
                    else:
                        data["api_key"] = None
                else:
                    data["api_key"] = None

            db_secret = data.get("api_secret")
            if is_valid_api_key(db_secret):
                data["api_secret"] = truncate_api_key(db_secret)
            else:
                data["api_secret"] = None

            result.append(DataSourceConfig(**data))
        return result
    except Exception as e:
        logger.warning(f"⚠️ 脱敏数据源配置失败: {e}")
        return items



@router.get("/market-categories", response_model=List[MarketCategory])
async def get_market_categories(
    current_user: dict = Depends(require_permissions(["app.analysis.access"]))
):
    """获取所有市场分类"""
    try:
        categories = await config_service.get_market_categories()
        return categories
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取市场分类失败: {str(e)}"
        )



@router.post("/market-categories", response_model=dict)
async def add_market_category(
    request: MarketCategoryRequest,
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """添加市场分类"""
    try:
        category = MarketCategory(**request.model_dump())
        success = await config_service.add_market_category(category)

        if success:
            # 审计日志（忽略异常）
            try:
                await log_operation(
                    user_id=str(current_user.get("id", "")),
                    username=current_user.get("username", "unknown"),
                    action_type=ActionType.CONFIG_MANAGEMENT,
                    action="add_market_category",
                    details={"id": str(getattr(category, 'id', ''))},
                    success=True,
                )
            except Exception:
                pass
            return {"message": "市场分类添加成功", "id": category.id}
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="市场分类ID已存在"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"添加市场分类失败: {str(e)}"
        )



@router.put("/market-categories/{category_id}", response_model=dict)
async def update_market_category(
    category_id: str,
    request: Dict[str, Any],
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """更新市场分类"""
    try:
        success = await config_service.update_market_category(category_id, request)

        if success:
            # 审计日志（忽略异常）
            try:
                await log_operation(
                    user_id=str(current_user.get("id", "")),
                    username=current_user.get("username", "unknown"),
                    action_type=ActionType.CONFIG_MANAGEMENT,
                    action="update_market_category",
                    details={"category_id": category_id, "changed_keys": list(request.keys())},
                    success=True,
                )
            except Exception:
                pass
            return {"message": "市场分类更新成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="市场分类不存在"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新市场分类失败: {str(e)}"
        )



@router.delete("/market-categories/{category_id}", response_model=dict)
async def delete_market_category(
    category_id: str,
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """删除市场分类"""
    try:
        success = await config_service.delete_market_category(category_id)

        if success:
            # 审计日志（忽略异常）
            try:
                await log_operation(
                    user_id=str(current_user.get("id", "")),
                    username=current_user.get("username", "unknown"),
                    action_type=ActionType.CONFIG_MANAGEMENT,
                    action="delete_market_category",
                    details={"category_id": category_id},
                    success=True,
                )
            except Exception:
                pass
            return {"message": "市场分类删除成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="无法删除分类，可能还有数据源使用此分类"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"删除市场分类失败: {str(e)}"
        )


# ==================== 数据源分组管理 ====================


@router.put("/market-categories/{category_id}/datasource-order", response_model=dict)
async def update_category_datasource_order(
    category_id: str,
    request: DataSourceOrderRequest,
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """更新分类中数据源的排序"""
    try:
        success = await config_service.update_category_datasource_order(category_id, request.data_sources)

        if success:
            # 审计日志（忽略异常）
            try:
                await log_operation(
                    user_id=str(current_user.get("id", "")),
                    username=current_user.get("username", "unknown"),
                    action_type=ActionType.CONFIG_MANAGEMENT,
                    action="update_category_datasource_order",
                    details={"category_id": category_id, "data_sources": request.data_sources},
                    success=True,
                )
            except Exception:
                pass
            return {"message": "数据源排序更新成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="数据源排序更新失败"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新数据源排序失败: {str(e)}"
        )



@router.get("/datasource-groupings", response_model=List[DataSourceGrouping])
async def get_datasource_groupings(
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """获取所有数据源分组关系"""
    try:
        groupings = await config_service.get_datasource_groupings()
        return groupings
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取数据源分组关系失败: {str(e)}"
        )



@router.post("/datasource-groupings", response_model=dict)
async def add_datasource_to_category(
    request: DataSourceGroupingRequest,
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """将数据源添加到分类"""
    try:
        # 🔥 统一转换为小写
        request.data_source_type = request.data_source_type.lower()
        
        grouping = DataSourceGrouping(**request.model_dump())
        success = await config_service.add_datasource_to_category(grouping)

        if success:
            # 审计日志（忽略异常）
            # 🔥 使用正确的字段名：data_source_type
            try:
                await log_operation(
                    user_id=str(current_user.get("id", "")),
                    username=current_user.get("username", "unknown"),
                    action_type=ActionType.CONFIG_MANAGEMENT,
                    action="add_datasource_to_category",
                    details={"data_source_type": request.data_source_type, "category_id": request.market_category_id},
                    success=True,
                )
            except Exception:
                pass
            return {"message": "数据源添加到分类成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="数据源已在该分类中"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"添加数据源到分类失败: {str(e)}"
        )



@router.delete("/datasource-groupings/{data_source_type}/{category_id}", response_model=dict)
async def remove_datasource_from_category(
    data_source_type: str,
    category_id: str,
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """从分类中移除数据源"""
    try:
        # 🔥 使用正确的字段名：data_source_type
        # 🔥 统一转换为小写
        data_source_type = data_source_type.lower()
        
        success = await config_service.remove_datasource_from_category(data_source_type, category_id)

        if success:
            # 审计日志（忽略异常）
            try:
                await log_operation(
                    user_id=str(current_user.get("id", "")),
                    username=current_user.get("username", "unknown"),
                    action_type=ActionType.CONFIG_MANAGEMENT,
                    action="remove_datasource_from_category",
                    details={"data_source_type": data_source_type, "category_id": category_id},
                    success=True,
                )
            except Exception:
                pass
            return {"message": "数据源从分类中移除成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="数据源分组关系不存在"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"从分类中移除数据源失败: {str(e)}"
        )



@router.put("/datasource-groupings/{data_source_type}/{category_id}", response_model=dict)
async def update_datasource_grouping(
    data_source_type: str,
    category_id: str,
    request: Dict[str, Any],
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """更新数据源分组关系"""
    try:
        # 🔥 使用正确的字段名：data_source_type
        # 🔥 统一转换为小写
        data_source_type = data_source_type.lower()
        success = await config_service.update_datasource_grouping(data_source_type, category_id, request)

        if success:
            # 审计日志（忽略异常）
            try:
                await log_operation(
                    user_id=str(current_user.get("id", "")),
                    username=current_user.get("username", "unknown"),
                    action_type=ActionType.CONFIG_MANAGEMENT,
                    action="update_datasource_grouping",
                    details={"data_source_type": data_source_type, "category_id": category_id, "changed_keys": list(request.keys())},
                    success=True,
                )
            except Exception:
                pass
            return {"message": "数据源分组关系更新成功"}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="数据源分组关系不存在"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"更新数据源分组关系失败: {str(e)}"
        )



@router.post("/datasource/set-default")
async def set_default_data_source(
    request: SetDefaultRequest,
    current_user: dict = Depends(require_permissions(["admin.config.manage"]))
):
    """设置默认数据源"""
    try:
        success = await config_service.set_default_data_source(request.name)
        if success:
            # 审计日志（忽略异常）
            try:
                await log_operation(
                    user_id=str(current_user.get("id", "")),
                    username=current_user.get("username", "unknown"),
                    action_type=ActionType.CONFIG_MANAGEMENT,
                    action="set_default_datasource",
                    details={"name": request.name},
                    success=True,
                )
            except Exception:
                pass
            return {"message": "默认数据源设置成功", "default_data_source": request.name}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="指定的数据源不存在"
            )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"设置默认数据源失败: {str(e)}"
        )


