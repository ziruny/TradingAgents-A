from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from app.services.utils.config_provider import ConfigProvider
from app.services.core.config.config_service import config_service


@dataclass(frozen=True)
class MarketValidationRule:
    market_id: str
    display_name: str
    pattern: str
    hint: str
    normalize: str


_DEFAULT_RULES: Dict[str, Dict[str, str]] = {
    # key is market_id (from market_categories.id)
    "a_shares": {
        "display_name": "A股",
        "pattern": r"^\d{6}$",
        "hint": "6位数字，如 000001、600519",
        "normalize": "zfill_6",
    },
    "hk_stocks": {
        "display_name": "港股",
        "pattern": r"^\d{4,5}$",
        "hint": "4-5位数字，如 0700、9988",
        "normalize": "zfill_5",
    },
    "us_stocks": {
        "display_name": "美股",
        "pattern": r"^[A-Z]{1,5}$",
        "hint": "1-5位字母，如 AAPL、TSLA",
        "normalize": "upper",
    },
    "crypto": {
        "display_name": "数字货币",
        "pattern": r"^[A-Z0-9]{1,20}(USDT|USD)$",
        "hint": "如 BTCUSDT、ETHUSDT",
        "normalize": "crypto_pair",
    },
}


def _normalize_code(normalize: str, code: str) -> str:
    s = str(code or "").strip()
    if normalize == "upper":
        return s.upper()
    if normalize == "zfill_6":
        s = s.strip()
        if s.isdigit():
            return s.zfill(6)
        return s
    if normalize == "zfill_5":
        s = s.strip().upper()
        if s.endswith(".HK"):
            s = s[:-3]
        if s.isdigit():
            return s.zfill(5)
        return s
    if normalize == "crypto_pair":
        # allow BTC-USDT / BTC_USDT / BTC/USDT, normalize to BTCUSDT
        s = s.strip().upper()
        s = re.sub(r"[^A-Z0-9]", "", s)
        return s
    return s


async def _get_market_categories_map() -> Dict[str, str]:
    """Return id->display_name from DB market_categories.

    Fallback to defaults if DB is empty/unavailable.
    """
    try:
        categories = await config_service.get_market_categories()
    except Exception:
        categories = []

    id_to_display: Dict[str, str] = {}

    for c in categories or []:
        try:
            cid = getattr(c, "id", None) or (c.get("id") if isinstance(c, dict) else None)
            display = getattr(c, "display_name", None) or (c.get("display_name") if isinstance(c, dict) else None)
            enabled = getattr(c, "enabled", True) if not isinstance(c, dict) else c.get("enabled", True)
            if not cid or not display or not enabled:
                continue
            id_to_display[str(cid)] = str(display)
        except Exception:
            continue

    if not id_to_display:
        for mid, v in _DEFAULT_RULES.items():
            id_to_display[mid] = v.get("display_name", mid)

    return id_to_display


async def _load_rules_from_settings(id_to_display: Dict[str, str]) -> Dict[str, MarketValidationRule]:
    """Load rules from system settings key `market_validation_rules`.

    Expected format (by market_id):
    {
      "crypto": {"pattern": "...", "hint": "...", "normalize": "crypto_pair"}
    }
    """
    provider = ConfigProvider()
    settings: Dict[str, Any] = {}
    try:
        settings = await provider.get_effective_system_settings()
    except Exception:
        settings = {}

    raw = settings.get("market_validation_rules") or {}
    rules: Dict[str, MarketValidationRule] = {}

    # Start with defaults
    for mid, v in _DEFAULT_RULES.items():
        display = id_to_display.get(mid) or v.get("display_name", mid)
        rules[mid] = MarketValidationRule(
            market_id=mid,
            display_name=display,
            pattern=v.get("pattern", r"^.*$"),
            hint=v.get("hint", ""),
            normalize=v.get("normalize", "upper"),
        )

    # Merge overrides
    if isinstance(raw, dict):
        for mid, v in raw.items():
            if not isinstance(v, dict):
                continue
            display = id_to_display.get(mid) or rules.get(mid, MarketValidationRule(mid, mid, r"^.*$", "", "upper")).display_name
            rules[mid] = MarketValidationRule(
                market_id=mid,
                display_name=display,
                pattern=str(v.get("pattern") or rules.get(mid, MarketValidationRule(mid, mid, r"^.*$", "", "upper")).pattern),
                hint=str(v.get("hint") or rules.get(mid, MarketValidationRule(mid, mid, r"^.*$", "", "upper")).hint),
                normalize=str(v.get("normalize") or rules.get(mid, MarketValidationRule(mid, mid, r"^.*$", "", "upper")).normalize),
            )

    return rules


async def validate_and_normalize_market(
    market: str,
    code: str,
) -> Dict[str, Any]:
    """Validate user-selected market and normalize code.

    Args:
        market: market_id (preferred) or display_name (compat)
        code: user input symbol

    Returns:
        { ok, market_id, market_display_name, normalized_code, hint }

    Raises:
        ValueError: if validation fails
    """
    raw_market = str(market or "").strip()
    raw_code = str(code or "").strip()
    if not raw_market:
        raise ValueError("市场类型不能为空")
    if not raw_code:
        raise ValueError("代码不能为空")

    id_to_display = await _get_market_categories_map()
    market_id = raw_market
    if market_id not in id_to_display:
        raise ValueError(f"未知的市场类型: {raw_market}")

    rules = await _load_rules_from_settings(id_to_display)
    rule = rules.get(market_id)
    if not rule:
        # no rule: allow but still normalize
        market_display = id_to_display.get(market_id, market_id)
        return {
            "ok": True,
            "market_id": market_id,
            "market_display_name": market_display,
            "normalized_code": raw_code.strip(),
            "hint": "",
        }

    normalized = _normalize_code(rule.normalize, raw_code)

    try:
        pattern = re.compile(rule.pattern)
    except Exception as e:
        raise ValueError(f"市场规则配置错误({market_id}): pattern无效: {e}")

    if not pattern.match(normalized):
        raise ValueError(
            f"当前选择【{rule.display_name}】但代码格式不匹配。"
            f"请检查代码或切换市场类型。"
            f"参考: {rule.hint}"
        )

    return {
        "ok": True,
        "market_id": market_id,
        "market_display_name": rule.display_name,
        "normalized_code": normalized,
        "hint": rule.hint,
    }


def validate_and_normalize_market_sync(
    market: str,
    code: str,
) -> Dict[str, Any]:
    """Synchronous fallback validator.

    This is intended for code paths that are not async (and therefore cannot `await`).
    It uses only built-in default rules and does not query DB/system_settings.
    """
    raw_market = str(market or "").strip()
    raw_code = str(code or "").strip()
    if not raw_market:
        raise ValueError("市场类型不能为空")
    if not raw_code:
        raise ValueError("代码不能为空")

    id_to_display = {mid: v.get("display_name", mid) for mid, v in _DEFAULT_RULES.items()}
    market_id = raw_market
    if market_id not in id_to_display:
        raise ValueError(f"未知的市场类型: {raw_market}")

    v = _DEFAULT_RULES.get(market_id, {})
    display_name = id_to_display.get(market_id, market_id)
    pattern = v.get("pattern", r"^.*$")
    hint = v.get("hint", "")
    normalize = v.get("normalize", "upper")

    normalized = _normalize_code(normalize, raw_code)
    try:
        compiled = re.compile(pattern)
    except Exception as e:
        raise ValueError(f"市场规则配置错误({market_id}): pattern无效: {e}")
    if not compiled.match(normalized):
        raise ValueError(
            f"当前选择【{display_name}】但代码格式不匹配。"
            f"请检查代码或切换市场类型。"
            f"参考: {hint}"
        )

    return {
        "ok": True,
        "market_id": market_id,
        "market_display_name": display_name,
        "normalized_code": normalized,
        "hint": hint,
    }
