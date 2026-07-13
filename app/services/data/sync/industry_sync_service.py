#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
申万行业信息同步服务

功能：
1. 获取股票的申万一二级行业信息
2. 更新到 stock_basic_info 表中
3. 支持增量更新和全量同步
"""

import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
from pymongo import UpdateOne

from app.core.database import get_mongo_db

logger = logging.getLogger(__name__)

# 集合名称
COLLECTION_NAME = "stock_basic_info"
STATUS_COLLECTION = "sync_status"
JOB_KEY = "stock_industry_sw_sync"


class IndustrySyncService:
    """申万行业信息同步服务"""

    def __init__(self):
        self._lock = asyncio.Lock()
        self._running = False
        self._last_status: Optional[Dict[str, Any]] = None

    async def get_status(self) -> Dict[str, Any]:
        """获取同步状态"""
        if self._last_status:
            return self._last_status

        db = get_mongo_db()
        doc = await db[STATUS_COLLECTION].find_one({"job": JOB_KEY})
        if doc:
            doc.pop("_id", None)
            return doc
        return {"job": JOB_KEY, "status": "never_run"}

    async def _persist_status(self, db: AsyncIOMotorDatabase, stats: Dict[str, Any]) -> None:
        """持久化同步状态"""
        stats["job"] = JOB_KEY
        
        filter_query = {
            "data_type": stats.get("data_type", "stock_industry"),
            "job": JOB_KEY
        }

        await db[STATUS_COLLECTION].update_one(
            filter_query,
            {"$set": stats},
            upsert=True
        )

        self._last_status = {k: v for k, v in stats.items() if k != "_id"}

    async def sync_single_stock(self, stock_code: str) -> bool:
        """
        同步单只股票的行业信息
        
        Args:
            stock_code: 股票代码
            
        Returns:
            bool: 是否成功
        """
        try:
            # 使用 asyncio.to_thread 在线程池中执行同步代码
            industry_data = await asyncio.to_thread(self._fetch_industry_data, stock_code)
            
            if not industry_data:
                logger.warning(f"股票 {stock_code} 未获取到行业信息")
                return False
            
            # 更新到 stock_basic_info 表
            db = get_mongo_db()
            await self._update_stock_industry(db, stock_code, industry_data)
            
            logger.info(f"股票 {stock_code} 行业信息同步成功")
            return True
            
        except Exception as e:
            logger.error(f"同步股票 {stock_code} 行业信息失败: {str(e)}", exc_info=True)
            return False

    def _fetch_industry_data(self, stock_code: str) -> Optional[Dict[str, str]]:
        """
        获取行业信息（同步方法）

        Args:
            stock_code: 股票代码

        Returns:
            dict: 行业信息 {level1: 一级行业, level1_code: 一级代码, level2: 二级行业, level2_code: 二级代码}
        """
        logger.warning(f"行业信息获取暂不可用（adata 数据源已移除）")
        return None

    async def _update_stock_industry(
        self, 
        db: AsyncIOMotorDatabase, 
        stock_code: str, 
        industry_data: Dict[str, str]
    ) -> None:
        """
        更新股票的行业信息到 stock_basic_info 表
        
        Args:
            db: 数据库连接
            stock_code: 股票代码
            industry_data: 行业信息
        """
        # 只保留一级行业作为 industry 字段
        update_doc = {
            "industry": industry_data.get("level1"),
            "industry_code": industry_data.get("level1_code"),
            "industry_updated_at": datetime.now()
        }
        
        # 更新所有匹配的记录（因为可能有多个数据源）
        result = await db[COLLECTION_NAME].update_many(
            {"code": stock_code},
            {"$set": update_doc}
        )
        
        logger.debug(f"更新了 {result.modified_count} 条记录")

    async def sync_all_stocks(self, force: bool = False, skip_existing: bool = True) -> Dict[str, Any]:
        """
        同步所有股票的行业信息
        
        Args:
            force: 是否强制运行
            skip_existing: 是否跳过已有行业数据的股票（默认True）
            
        Returns:
            dict: 同步统计信息
        """
        async with self._lock:
            if self._running and not force:
                logger.info("行业信息同步任务已在运行中")
                return await self.get_status()
            self._running = True

        db = get_mongo_db()
        stats = {
            "job": JOB_KEY,
            "data_type": "stock_industry",
            "status": "running",
            "started_at": datetime.now().isoformat(),
            "total": 0,
            "success": 0,
            "failed": 0,
            "skipped": 0,
            "message": None
        }
        
        await self._persist_status(db, stats)

        try:
            # 获取所有 A股股票代码（去重）
            stock_codes = await self._get_all_stock_codes(db, skip_existing=skip_existing)
            stats["total"] = len(stock_codes)
            
            if skip_existing:
                logger.info(f"开始同步 {len(stock_codes)} 只缺少行业信息的股票")
            else:
                logger.info(f"开始同步 {len(stock_codes)} 只股票的行业信息（包含已有数据）")
            
            # 批量同步（每批50只，避免请求过快）
            batch_size = 50
            for i in range(0, len(stock_codes), batch_size):
                batch = stock_codes[i:i + batch_size]
                
                for stock_code in batch:
                    success = await self.sync_single_stock(stock_code)
                    if success:
                        stats["success"] += 1
                    else:
                        stats["failed"] += 1
                
                # 每批之间暂停1秒，避免请求过快
                if i + batch_size < len(stock_codes):
                    await asyncio.sleep(1)
                
                # 更新进度
                progress = (i + len(batch)) / len(stock_codes) * 100
                logger.info(f"同步进度: {progress:.1f}% ({i + len(batch)}/{len(stock_codes)})")
            
            stats["status"] = "success"
            stats["finished_at"] = datetime.now().isoformat()
            
            logger.info(
                f"行业信息同步完成: 总数={stats['total']}, "
                f"成功={stats['success']}, 失败={stats['failed']}, 跳过={stats['skipped']}"
            )
            
        except Exception as e:
            stats["status"] = "failed"
            stats["message"] = str(e)
            stats["finished_at"] = datetime.now().isoformat()
            logger.exception(f"行业信息同步失败: {e}")
            
        finally:
            await self._persist_status(db, stats)
            async with self._lock:
                self._running = False
        
        return stats

    async def _get_all_stock_codes(self, db: AsyncIOMotorDatabase, skip_existing: bool = True) -> List[str]:
        """
        获取所有 A股股票代码（去重）
        
        Args:
            db: 数据库连接
            skip_existing: 是否跳过已有行业数据的股票
            
        Returns:
            list: 股票代码列表
        """
        # 构建查询条件
        match_condition = {"category": "stock_cn"}
        
        if skip_existing:
            # 只获取没有行业信息的股票
            match_condition["$or"] = [
                {"industry_sw_level1": {"$exists": False}},
                {"industry_sw_level1": None},
                {"industry_sw_level1": ""},
            ]
        
        # 使用聚合去重
        pipeline = [
            {
                "$match": match_condition
            },
            {
                "$group": {
                    "_id": "$code"
                }
            },
            {
                "$project": {
                    "_id": 0,
                    "code": "$_id"
                }
            }
        ]
        
        result = await db[COLLECTION_NAME].aggregate(pipeline).to_list(length=None)
        return [item["code"] for item in result]

    async def get_stock_industry(self, stock_code: str) -> Optional[Dict[str, str]]:
        """
        获取股票的行业信息
        
        Args:
            stock_code: 股票代码
            
        Returns:
            dict: 行业信息 {level1: 一级行业, level2: 二级行业}
        """
        try:
            db = get_mongo_db()
            
            # 从 stock_basic_info 查询
            stock = await db[COLLECTION_NAME].find_one(
                {"code": stock_code},
                {
                    "industry": 1,
                    "industry_code": 1,
                    "_id": 0
                }
            )
            
            if not stock:
                return None
            
            result = {}
            if stock.get("industry"):
                result["level1"] = stock["industry"]
                result["level1_code"] = stock.get("industry_code")
            
            return result if result else None
            
        except Exception as e:
            logger.error(f"获取股票 {stock_code} 行业信息失败: {str(e)}")
            return None

    async def get_industry_list(self) -> Dict[str, Any]:
        """
        获取所有行业列表（一级行业）
        通过聚合 stock_basic_info 表中的行业字段构建
        
        Returns:
            dict: 行业列表，格式为 {level1: [...], level1_map: {...}}
        """
        try:
            db = get_mongo_db()
            
            # 聚合获取所有唯一的一级行业
            pipeline = [
                {
                    "$match": {
                        "industry": {"$exists": True, "$ne": None}
                    }
                },
                {
                    "$group": {
                        "_id": {
                            "level1": "$industry",
                            "level1_code": "$industry_code"
                        }
                    }
                },
                {
                    "$project": {
                        "_id": 0,
                        "level1": "$_id.level1",
                        "level1_code": "$_id.level1_code"
                    }
                },
                {
                    "$sort": {"level1_code": 1}
                }
            ]
            
            industries = await db[COLLECTION_NAME].aggregate(pipeline).to_list(length=None)
            
            # 构建一级行业列表
            level1_list = []
            
            for item in industries:
                level1 = item.get("level1")
                level1_code = item.get("level1_code")
                level2 = item.get("level2")
                level1 = item.get("level1")
                level1_code = item.get("level1_code")
                
                if not level1:
                    continue
                
                # 添加一级行业
                level1_list.append({
                    "code": level1_code,
                    "name": level1
                })
            
            # 按代码排序
            level1_list = sorted(level1_list, key=lambda x: x["code"] or "")
            
            return {
                "level1": level1_list,
                "total_level1": len(level1_list)
            }
            
        except Exception as e:
            logger.error(f"获取行业列表失败: {str(e)}", exc_info=True)
            return {"level1": [], "total_level1": 0}


# 全局服务实例
_industry_sync_service = None


def get_industry_sync_service() -> IndustrySyncService:
    """获取行业同步服务实例"""
    global _industry_sync_service
    if _industry_sync_service is None:
        _industry_sync_service = IndustrySyncService()
    return _industry_sync_service
