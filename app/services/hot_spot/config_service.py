"""
热点推送配置服务

提供配置管理功能，包括：
- 用户配置的获取和保存
- 预设策略管理
- 配置验证
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime
from app.utils.timezone import now_utc_naive
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.models.hot_spot import HotSpotConfig, MarketCapFilter

logger = logging.getLogger(__name__)


class HotSpotConfigService:
    """热点推送配置服务"""
    
    def __init__(self, db: AsyncIOMotorDatabase):
        """
        初始化配置服务
        
        Args:
            db: MongoDB数据库连接
        """
        self.db = db
    
    async def get_user_config(self, user_id: str) -> HotSpotConfig:
        """
        获取用户配置
        
        Args:
            user_id: 用户ID
            
        Returns:
            用户配置（如果不存在则返回默认配置）
        """
        try:
            # 从数据库查询
            config_doc = await self.db.hot_spot_config.find_one({
                "user_id": user_id,
                "config_type": "user"
            })
            
            if config_doc:
                # 🔥 如果 theory_weights 为空，使用默认值
                if not config_doc.get('theory_weights'):
                    logger.warning(f"用户 {user_id} 的 theory_weights 为空，使用默认值")
                    default_config = self.get_default_config()
                    config_doc['theory_weights'] = default_config.theory_weights
                
                # 转换为 Pydantic 模型
                return HotSpotConfig(**config_doc)
            else:
                # 返回默认配置
                logger.info(f"用户 {user_id} 没有配置，返回默认配置")
                return self.get_default_config()
                
        except Exception as e:
            logger.error(f"获取用户配置失败: {e}")
            return self.get_default_config()
    
    async def save_user_config(self, user_id: str, config: HotSpotConfig) -> bool:
        """
        保存用户配置
        
        Args:
            user_id: 用户ID
            config: 配置对象
            
        Returns:
            是否保存成功
        """
        try:
            # 验证配置
            if not self.validate_config(config):
                logger.error("配置验证失败")
                return False
            
            # 转换为字典
            config_dict = config.dict()
            config_dict["user_id"] = user_id
            config_dict["config_type"] = "user"
            config_dict["updated_at"] = now_utc_naive()
            
            # 使用 upsert 保存
            result = await self.db.hot_spot_config.update_one(
                {"user_id": user_id, "config_type": "user"},
                {"$set": config_dict},
                upsert=True
            )
            
            if result.upserted_id:
                logger.info(f"用户 {user_id} 配置已新增")
            else:
                logger.info(f"用户 {user_id} 配置已更新")
            
            return True
            
        except Exception as e:
            logger.error(f"保存用户配置失败: {e}")
            return False
    
    @staticmethod
    def get_default_config() -> HotSpotConfig:
        """
        获取默认配置（不包含 user_id，用于临时使用）
        
        Returns:
            默认配置（只包含技术理论权重）
        """
        # 注意：这里创建的配置对象没有 user_id，仅用于返回默认值
        # 实际保存时会在路由层添加 user_id
        
        # 🔥 预定义的默认权重分配
        default_theory_weights = {
            "candlestick": 20,      # 蜡烛图形态 20%
            "pattern": 10,          # 经典形态 10%
            "volume_price": 10,     # 量价分析 10%
            "market_structure": 20, # 市场结构 20%
            "fibonacci": 20,        # 斐波那契 20%
            "harmonic": 20          # 和谐形态 20%
        }
        
        return HotSpotConfig(
            user_id="",  # 临时占位符
            theory_weights=default_theory_weights  # 只保留技术理论权重
        )
    
    @staticmethod
    def get_presets() -> List[Dict]:
        """
        获取预设策略（已废弃，保留接口兼容性）
        
        Returns:
            空列表
        """
        # 🔥 热点推送不需要预设策略
        # 舆情分析已经把舆情关系转化到行业股票里
        # 技术分析只是辅助筛选，直接按技术得分排序即可
        return []
    
    @staticmethod
    def validate_config(config: HotSpotConfig) -> bool:
        """
        验证配置有效性
        
        Args:
            config: 配置对象
            
        Returns:
            是否有效
        """
        try:
            # 验证技术理论权重总和为 100%（只有当有权重时才验证）
            if config.theory_weights and len(config.theory_weights) > 0:
                theory_weights_sum = sum(config.theory_weights.values())
                if theory_weights_sum != 100:
                    logger.error(f"技术理论权重总和必须为100，当前为{theory_weights_sum}")
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"配置验证失败: {e}")
            return False
