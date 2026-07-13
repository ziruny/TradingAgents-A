"""
统一分析相关缓存失效工具。

当前重点处理 quick-scan 画像缓存，避免同步任务落库后研究页继续显示旧值。
"""

from __future__ import annotations

import logging
from typing import Iterable, Optional

from app.core.redis_client import get_redis_service

logger = logging.getLogger(__name__)

QUICK_SCAN_CACHE_PREFIX = "engine:quick-scan:v2:"


def _normalize_symbols(symbols: Optional[Iterable[str]]) -> list[str]:
    normalized: list[str] = []
    seen: set[str] = set()
    for symbol in symbols or []:
        value = str(symbol or "").strip()
        if not value:
            continue
        code = value.zfill(6)
        if code in seen:
            continue
        seen.add(code)
        normalized.append(code)
    return normalized


async def invalidate_quick_scan_cache(symbols: Optional[Iterable[str]] = None) -> int:
    """
    失效 quick-scan Redis 缓存。

    - 传 symbols：只删指定股票缓存
    - 不传 symbols：按前缀全量扫描删除
    """
    try:
        redis_service = get_redis_service()
        if not redis_service:
            return 0

        redis = redis_service.redis
        normalized_symbols = _normalize_symbols(symbols)

        if normalized_symbols:
            keys = [f"{QUICK_SCAN_CACHE_PREFIX}{symbol}" for symbol in normalized_symbols]
            deleted = await redis.delete(*keys)
            if deleted:
                logger.info(f"✅ 清除 quick-scan 缓存: {deleted} 个 ({', '.join(normalized_symbols[:10])})")
            return int(deleted or 0)

        cursor = 0
        deleted_count = 0
        while True:
            cursor, keys = await redis.scan(cursor, match=f"{QUICK_SCAN_CACHE_PREFIX}*", count=100)
            if keys:
                await redis.delete(*keys)
                deleted_count += len(keys)
            if cursor == 0:
                break

        if deleted_count:
            logger.info(f"✅ 清除全部 quick-scan 缓存: {deleted_count} 个")
        return deleted_count
    except Exception as exc:
        logger.warning(f"⚠️ 清除 quick-scan 缓存失败: {exc}")
        return 0
