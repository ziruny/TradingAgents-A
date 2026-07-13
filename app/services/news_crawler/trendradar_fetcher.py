#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于 TrendRadar 的新闻数据获取器

参考 TrendRadar 项目的爬虫实现，从 NewsNow API 获取新闻数据
"""

import json
import random
import time
import logging
from typing import Dict, List, Tuple, Optional, Union
from datetime import datetime

import httpx

logger = logging.getLogger(__name__)


class TrendRadarFetcher:
    """基于 TrendRadar 的数据获取器"""

    # 默认 API 地址
    DEFAULT_API_URL = "https://newsnow.busiyi.world/api/s"

    # 默认请求头
    DEFAULT_HEADERS = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        "Connection": "keep-alive",
        "Cache-Control": "no-cache",
    }

    # 支持的平台列表（参考 TrendRadar 配置）
    SUPPORTED_PLATFORMS = {
        "weibo": ("weibo", "微博热搜"),
        "zhihu": ("zhihu", "知乎热榜"),
        "toutiao": ("toutiao", "今日头条"),
        "baidu": ("baidu", "百度热搜"),
        "36kr": ("36kr", "36氪"),
        "sspai": ("sspai", "少数派"),
        "juejin": ("juejin", "掘金"),
        "douyin": ("douyin", "抖音热点"),
        "bilibili": ("bilibili", "哔哩哔哩"),
        "tieba": ("tieba", "百度贴吧"),
        "netease": ("netease-news", "网易新闻"),
        "sina": ("sina-news", "新浪新闻"),
    }

    def __init__(
        self,
        proxy_url: Optional[str] = None,
        api_url: Optional[str] = None,
        timeout: int = 10,
    ):
        """
        初始化数据获取器

        Args:
            proxy_url: 代理服务器 URL（可选）
            api_url: API 基础 URL（可选，默认使用 DEFAULT_API_URL）
            timeout: 请求超时时间（秒）
        """
        self.proxy_url = proxy_url
        self.api_url = api_url or self.DEFAULT_API_URL
        self.timeout = timeout

    async def fetch_platform_data(
        self,
        platform_id: str,
        platform_name: Optional[str] = None,
        max_retries: int = 2,
        min_retry_wait: int = 3,
        max_retry_wait: int = 5,
    ) -> Tuple[Optional[Dict], str, str]:
        """
        获取指定平台数据，支持重试

        Args:
            platform_id: 平台ID
            platform_name: 平台名称（可选）
            max_retries: 最大重试次数
            min_retry_wait: 最小重试等待时间（秒）
            max_retry_wait: 最大重试等待时间（秒）

        Returns:
            (响应数据, 平台ID, 平台名称) 元组，失败时响应数据为 None
        """
        if platform_name is None:
            platform_name = platform_id

        url = f"{self.api_url}?id={platform_id}&latest"

        retries = 0
        while retries <= max_retries:
            try:
                # 配置 httpx.AsyncClient
                # 注意：httpx 的代理配置方式与 requests 不同
                client_kwargs = {
                    "timeout": self.timeout,
                    "headers": self.DEFAULT_HEADERS,
                }
                
                # 如果有代理，使用 proxy 参数（不是 proxies）
                if self.proxy_url:
                    client_kwargs["proxy"] = self.proxy_url
                
                async with httpx.AsyncClient(**client_kwargs) as client:
                    response = await client.get(url)
                    response.raise_for_status()

                    data_json = response.json()

                    status = data_json.get("status", "未知")
                    if status not in ["success", "cache"]:
                        raise ValueError(f"响应状态异常: {status}")

                    status_info = "最新数据" if status == "success" else "缓存数据"
                    logger.info(f"获取 {platform_id} 成功（{status_info}）")
                    return data_json, platform_id, platform_name

            except Exception as e:
                retries += 1
                if retries <= max_retries:
                    base_wait = random.uniform(min_retry_wait, max_retry_wait)
                    additional_wait = (retries - 1) * random.uniform(1, 2)
                    wait_time = base_wait + additional_wait
                    logger.warning(f"请求 {platform_id} 失败: {e}. {wait_time:.2f}秒后重试...")
                    await asyncio.sleep(wait_time)
                else:
                    logger.error(f"请求 {platform_id} 失败: {e}")
                    return None, platform_id, platform_name

        return None, platform_id, platform_name

    async def crawl_platforms(
        self,
        platforms: List[str],
        request_interval: int = 100,
    ) -> Tuple[Dict, List]:
        """
        爬取多个平台数据

        Args:
            platforms: 平台ID列表
            request_interval: 请求间隔（毫秒）

        Returns:
            (结果字典, 失败平台列表) 元组
        """
        results = {}
        failed_platforms = []

        for i, platform_id in enumerate(platforms):
            # 获取平台配置
            platform_config = self.SUPPORTED_PLATFORMS.get(platform_id)
            if platform_config:
                api_id, platform_name = platform_config
            else:
                api_id = platform_id
                platform_name = platform_id

            # 获取数据
            data, _, _ = await self.fetch_platform_data(api_id, platform_name)

            if data:
                try:
                    # 解析新闻列表
                    news_items = self._parse_news_items(data, platform_id, platform_name)
                    results[platform_id] = news_items
                    logger.info(f"成功解析 {platform_id} 的 {len(news_items)} 条新闻")

                except Exception as e:
                    logger.error(f"处理 {platform_id} 数据出错: {e}", exc_info=True)
                    failed_platforms.append(platform_id)
            else:
                failed_platforms.append(platform_id)

            # 请求间隔（除了最后一个）
            if i < len(platforms) - 1:
                actual_interval = request_interval + random.randint(-10, 20)
                actual_interval = max(50, actual_interval)
                await asyncio.sleep(actual_interval / 1000)

        logger.info(f"爬取完成 - 成功: {list(results.keys())}, 失败: {failed_platforms}")
        return results, failed_platforms

    def _parse_news_items(
        self,
        data: Dict,
        platform_id: str,
        platform_name: str,
    ) -> List[Dict]:
        """
        解析新闻数据

        Args:
            data: API 响应数据
            platform_id: 平台ID
            platform_name: 平台名称

        Returns:
            新闻列表
        """
        news_items = []
        items = data.get("items", [])

        for index, item in enumerate(items, 1):
            try:
                title = item.get("title")
                # 跳过无效标题
                if title is None or isinstance(title, float) or not str(title).strip():
                    continue

                title = str(title).strip()
                url = item.get("url", "")
                mobile_url = item.get("mobileUrl", "")

                # 构建新闻项
                news_item = {
                    "news_id": f"{platform_id}_{index}_{int(time.time())}",
                    "platform": platform_id,
                    "platform_name": platform_name,
                    "title": title,
                    "content": title,  # 默认使用标题作为内容
                    "url": url,
                    "mobile_url": mobile_url,
                    "rank": index,
                    "publish_time": datetime.now(),
                    "fetch_time": datetime.now(),
                    "read_count": 0,
                    "comment_count": 0,
                    "like_count": 0,
                    "is_new": True,
                }

                news_items.append(news_item)

            except Exception as e:
                logger.warning(f"解析新闻项失败: {e}")
                continue

        return news_items

    @classmethod
    def get_supported_platforms(cls) -> Dict[str, Tuple[str, str]]:
        """获取支持的平台列表"""
        return cls.SUPPORTED_PLATFORMS.copy()


# 导入 asyncio
import asyncio
