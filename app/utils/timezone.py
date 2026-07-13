from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional

from app.core.config import settings


def get_tz_name() -> str:
    """Return configured timezone name, preferring DB system_settings.app_timezone if cached.
    Fallback order: DB (cached) > env (settings.TIMEZONE) > Asia/Shanghai.
    This function is sync and must not await; it relies on provider cache populated elsewhere.
    """
    try:
        # Lazy import to avoid circular imports
        from app.services.utils.config_provider import provider as cfgprov  # type: ignore
        cached = getattr(cfgprov, "_cache_settings", None)
        if isinstance(cached, dict):
            tz = cached.get("app_timezone") or cached.get("APP_TIMEZONE")
            if isinstance(tz, str) and tz.strip():
                return tz.strip()
    except Exception:
        pass
    return settings.TIMEZONE or "Asia/Shanghai"


def get_tz() -> ZoneInfo:
    return ZoneInfo(get_tz_name())


def now_tz() -> datetime:
    """获取当前配置时区的时间（带时区信息）
    
    用于：时间计算、时间比较
    返回：datetime（带时区信息，如 Asia/Shanghai）
    """
    return datetime.now(get_tz())


def now_config_tz() -> datetime:
    """获取当前配置时区的时间"""
    return datetime.now(get_tz())


def now_utc_naive() -> datetime:
    """获取当前 UTC 时间（naive，无时区信息）
    
    用于：存储到数据库
    返回：datetime（naive，假定为 UTC）
    """
    return datetime.utcnow()


def ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """给 naive datetime 添加 UTC 时区信息
    
    用于：从数据库读取时间后，添加时区信息
    
    参数：
        dt: datetime 对象（可能是 naive）
    
    返回：
        datetime（带 UTC 时区信息）
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        # 假定 naive datetime 是 UTC 时间
        return dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt


def datetime_to_utc_str(dt: Optional[datetime]) -> Optional[str]:
    """将 datetime 转换为 UTC 字符串（Z 后缀）
    
    用于：API 返回、序列化
    
    参数：
        dt: datetime 对象（可能是 naive 或带时区）
    
    返回：
        ISO 8601 格式字符串（Z 后缀），如 "2026-03-12T05:30:00Z"
    """
    if dt is None:
        return None
    
    # 如果是 naive，假定为 UTC
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    
    # 转换为 UTC 时区
    dt_utc = dt.astimezone(ZoneInfo("UTC"))
    
    # 返回 ISO 8601 格式（Z 后缀）
    return dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ")


def to_config_tz(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        # Treat naive as UTC by default, then convert to configured tz
        return dt.replace(tzinfo=ZoneInfo("UTC")).astimezone(get_tz())
    return dt.astimezone(get_tz())


def ensure_timezone(dt: Optional[datetime]) -> Optional[datetime]:
    """
    确保 datetime 对象包含时区信息
    如果没有时区信息，假定为配置的时区（默认 Asia/Shanghai）
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        # 如果没有时区信息，假定为配置的时区
        return dt.replace(tzinfo=get_tz())
    return dt

