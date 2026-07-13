"""
LLM 配置解析器 — 数据库作为唯一配置来源

职责：
1. 从数据库读取 LLM 配置（system_configs.llm_configs → llm_providers）
2. 无硬编码回退 —— 找不到配置时抛出 ConfigError
3. 同步接口（使用 pymongo 直连，可在线程池中安全使用）
"""

from dataclasses import dataclass
from typing import Optional, Dict, Any
import logging

logger = logging.getLogger(__name__)


class ConfigError(ValueError):
    """LLM 配置缺失时抛出"""
    pass


@dataclass
class ResolvedLLMConfig:
    """解析后的 LLM 配置"""
    provider: str
    model_name: str
    api_key: Optional[str] = None
    api_base: Optional[str] = None
    max_tokens: int = 4000
    temperature: float = 0.5
    timeout: int = 180
    retry_times: int = 3
    interface_type: str = "openai"


# 已知厂商的默认 base_url（厂商基础设施知识，不是运行时的回退值）
# 仅在厂商配置了 default_base_url 时使用，不在此映射中的厂商必须有显式配置
_PROVIDER_DEFAULT_BASE_URLS: Dict[str, str] = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com",
    "google": "https://generativelanguage.googleapis.com/v1beta",
    "dashscope": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "qwen": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "deepseek": "https://api.deepseek.com",
    "zhipu": "https://open.bigmodel.cn/api/paas/v4",
    "qianfan": "https://qianfan.baidubce.com/v2",
    "siliconflow": "https://api.siliconflow.cn/v1",
    "minimax": "https://api.minimax.chat/v1",
    "huoshan": "https://ark.cn-beijing.volces.com/api/v3",
    "openrouter": "https://openrouter.ai/api/v1",
    "302ai": "https://api.302.ai/v1",
}


def _is_valid_api_key(key) -> bool:
    """检查 API Key 是否有效（非空、非占位符）"""
    if not key:
        return False
    key = str(key).strip()
    if not key:
        return False
    if key.startswith("your-") or key.startswith("your_"):
        return False
    if key == "sk-your-xxx":
        return False
    return True


def resolve_llm_config(model_spec: str) -> ResolvedLLMConfig:
    """
    从数据库解析 LLM 配置

    解析顺序：
    1. system_configs.llm_configs（主配置源）
    2. 不存在 → 抛出 ConfigError

    Args:
        model_spec: 模型标识，支持两种格式：
                    - "model_name"（如 "Qwen/Qwen3-8B"）
                    - "provider::model_name"（如 "siliconflow::Qwen/Qwen3-8B"）

    Returns:
        ResolvedLLMConfig

    Raises:
        ConfigError: 数据库中没有找到模型配置
    """
    from app.core.database import get_mongo_db_sync

    # 解析模型规格
    if "::" in model_spec:
        provider_prefix, actual_model_name = model_spec.split("::", 1)
    else:
        provider_prefix = None
        actual_model_name = model_spec

    db = get_mongo_db_sync()

    try:
        # 步骤 1：从 system_configs.llm_configs 查找
        doc = db.system_configs.find_one({"is_active": True}, sort=[("version", -1)])
        if doc and "llm_configs" in doc:
            for entry in doc["llm_configs"]:
                entry_model = entry.get("model_name")
                entry_provider = entry.get("provider")

                if provider_prefix:
                    if entry_provider != provider_prefix or entry_model != actual_model_name:
                        continue
                else:
                    if entry_model != actual_model_name:
                        continue

                provider = entry_provider
                api_key = entry.get("api_key")
                api_base = entry.get("api_base")

                # 如果模型级 api_base 为空，从 llm_providers 获取
                if not api_base:
                    provider_doc = db.llm_providers.find_one({"name": provider})
                    if provider_doc:
                        api_base = provider_doc.get("default_base_url")
                    if not api_base:
                        api_base = _PROVIDER_DEFAULT_BASE_URLS.get(provider)

                # 如果模型级 api_key 为空，从 llm_providers 获取
                if not _is_valid_api_key(api_key):
                    provider_doc = db.llm_providers.find_one({"name": provider})
                    if provider_doc:
                        provider_key = provider_doc.get("api_key")
                        if _is_valid_api_key(provider_key):
                            api_key = provider_key

                # 获取 interface_type
                interface_type = entry.get("interface_type", "openai")
                if interface_type == "openai":
                    provider_doc = db.llm_providers.find_one({"name": provider})
                    if provider_doc and provider_doc.get("interface_type"):
                        interface_type = provider_doc["interface_type"]

                logger.info(
                    f"✅ [LLM解析器] 从 system_configs.llm_configs 解析: "
                    f"provider={provider}, model={actual_model_name}"
                )

                return ResolvedLLMConfig(
                    provider=provider,
                    model_name=actual_model_name,
                    api_key=api_key if _is_valid_api_key(api_key) else None,
                    api_base=api_base,
                    max_tokens=entry.get("max_tokens", 4000),
                    temperature=entry.get("temperature", 0.5),
                    timeout=entry.get("timeout", 180),
                    retry_times=entry.get("retry_times", 3),
                    interface_type=interface_type,
                )

        # 步骤 2：未找到，抛出错误
        raise ConfigError(
            f"未在数据库中找到模型 '{model_spec}' 的配置。"
            f"请先在'配置管理-大模型厂家'中添加模型配置。"
        )

    except ConfigError:
        raise
    except Exception as e:
        logger.error(f"❌ [LLM解析器] 解析失败: {e}")
        raise ConfigError(
            f"解析模型 '{model_spec}' 配置时发生错误: {e}"
        ) from e
