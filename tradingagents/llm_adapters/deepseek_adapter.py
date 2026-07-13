"""
DeepSeek LLM适配器，支持Token使用统计
"""

import os
import time
from typing import Any, Dict, List, Optional, Union
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage
from langchain_core.outputs import ChatResult
from langchain_openai import ChatOpenAI
from langchain_core.callbacks import CallbackManagerForLLMRun

# 导入统一日志系统
from tradingagents.utils.logging_init import setup_llm_logging

# 导入日志模块
from tradingagents.utils.logging_manager import get_logger
logger = get_logger('agents')
logger = setup_llm_logging()


class ChatDeepSeek(ChatOpenAI):
    """
    DeepSeek聊天模型适配器，支持Token使用统计
    
    继承自ChatOpenAI，添加了Token使用量统计功能
    """
    
    def __init__(
        self,
        model: str,
        api_key: Optional[str] = None,
        base_url: str = "https://api.deepseek.com",
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
        **kwargs
    ):
        """
        初始化DeepSeek适配器
        
        Args:
            model: 模型名称，默认为deepseek-chat
            api_key: API密钥，如果不提供则从环境变量DEEPSEEK_API_KEY获取
            base_url: API基础URL
            temperature: 温度参数
            max_tokens: 最大token数
            **kwargs: 其他参数
        """
        
        # 获取API密钥
        if api_key is None:
            # 导入 API Key 验证工具
            try:
                from app.utils.api_key_utils import is_valid_api_key
            except ImportError:
                def is_valid_api_key(key):
                    if not key or len(key) <= 10:
                        return False
                    if key.startswith('your_') or key.startswith('your-'):
                        return False
                    if key.endswith('_here') or key.endswith('-here'):
                        return False
                    if '...' in key:
                        return False
                    return True

            # 从环境变量读取 API Key
            env_api_key = os.getenv("DEEPSEEK_API_KEY")

            # 验证环境变量中的 API Key 是否有效（排除占位符）
            if env_api_key and is_valid_api_key(env_api_key):
                api_key = env_api_key
                logger.info("✅ [DeepSeek初始化] 使用环境变量中的有效 API Key")
            elif env_api_key:
                logger.warning("⚠️ [DeepSeek初始化] 环境变量中的 API Key 无效（可能是占位符），将被忽略")
                api_key = None
            else:
                api_key = None

            if not api_key:
                raise ValueError(
                    "DeepSeek API密钥未找到。请在 Web 界面配置 API Key "
                    "(设置 -> 大模型厂家) 或设置 DEEPSEEK_API_KEY 环境变量。"
                )
        
        # 初始化父类
        super().__init__(
            model=model,
            openai_api_key=api_key,
            openai_api_base=base_url,
            temperature=temperature,
            max_tokens=max_tokens,
            **kwargs
        )
        
        self.model_name = model

    def _requires_deepseek_reasoning_compat(self) -> bool:
        """
        判断当前模型是否需要 DeepSeek 的 reasoning_content 兼容处理。

        不能只依赖 `reasoner` 后缀；像 `deepseek-v4-flash` 这类
        DeepSeek 前缀模型在 thinking 模式下也可能要求回传 reasoning_content。
        """
        model_name = (self.model_name or "").lower()
        return model_name.startswith("deepseek")
        
    def _generate(
        self,
        messages: List[BaseMessage],
        stop: Optional[List[str]] = None,
        run_manager: Optional[CallbackManagerForLLMRun] = None,
        **kwargs: Any,
    ) -> ChatResult:
        """
        生成聊天响应，并记录token使用量
        """

        # 记录开始时间
        start_time = time.time()

        # 提取并移除自定义参数，避免传递给父类
        session_id = kwargs.pop('session_id', None)
        analysis_type = kwargs.pop('analysis_type', None)

        # 🔥 处理 DeepSeek thinking / reasoning 模型的特殊要求
        # 不能只判断 deepseek-reasoner；凡是 DeepSeek 前缀模型都按兼容模式处理，
        # 避免 deepseek-v4-flash 等模型在 thinking 模式下因缺少 reasoning_content 报 400。
        if self._requires_deepseek_reasoning_compat():
            messages = self._process_messages_for_reasoner(messages)

        try:
            result = super()._generate(messages, stop, run_manager, **kwargs)
            return result
            
        except Exception as e:
            logger.error(f"❌ [DeepSeek] 调用失败: {e}", exc_info=True)
            raise
    
    def _process_messages_for_reasoner(self, messages: List[BaseMessage]) -> List[BaseMessage]:
        """
        处理推理模型的消息格式
        
        DeepSeek推理模型要求：
        1. 所有assistant消息都必须包含reasoning_content字段（即使是空的）
        2. 特别是在使用工具调用时，这个字段是必需的
        
        Args:
            messages: 原始消息列表
            
        Returns:
            处理后的消息列表
        """
        processed_messages = []

        for msg in messages:
            if isinstance(msg, AIMessage):
                if self._should_demote_assistant_context(msg):
                    logger.debug("🔧 [DeepSeek推理模型] 将缺少 reasoning_content 的普通 assistant 历史消息降级为用户上下文")
                    context_text = msg.text() if callable(getattr(msg, "text", None)) else str(msg.content or "")
                    processed_messages.append(
                        HumanMessage(content=f"前文分析参考：\n{context_text}".strip())
                    )
                    continue

                # 🔥 修复：所有assistant消息都需要reasoning_content字段
                if hasattr(msg, 'additional_kwargs') and msg.additional_kwargs:
                    reasoning_content = msg.additional_kwargs.get('reasoning_content')
                    
                    # 如果没有reasoning_content字段，添加一个空的
                    if reasoning_content is None:
                        logger.debug(f"🔧 [DeepSeek推理模型] 为assistant消息添加reasoning_content字段")
                        new_kwargs = msg.additional_kwargs.copy()
                        new_kwargs['reasoning_content'] = ""

                        # 保留 tool_calls 等结构化字段，避免 ToolMessage 回传时丢失上下文
                        new_msg = msg.model_copy(update={"additional_kwargs": new_kwargs})
                        processed_messages.append(new_msg)
                        continue
                else:
                    # 如果没有additional_kwargs，创建一个包含reasoning_content的
                    logger.debug(f"🔧 [DeepSeek推理模型] 为assistant消息创建additional_kwargs并添加reasoning_content")
                    new_msg = msg.model_copy(
                        update={"additional_kwargs": {'reasoning_content': ""}}
                    )
                    processed_messages.append(new_msg)
                    continue
            
            processed_messages.append(msg)

        return processed_messages

    @staticmethod
    def _should_demote_assistant_context(msg: AIMessage) -> bool:
        """
        对于没有工具调用、也没有 reasoning_content 的普通 assistant 历史消息，
        不再以 assistant 角色回传给 DeepSeek，避免 thinking 模式下报 400。
        """
        additional_kwargs = getattr(msg, "additional_kwargs", {}) or {}
        if additional_kwargs.get("reasoning_content") not in (None, ""):
            return False

        tool_calls = getattr(msg, "tool_calls", None) or additional_kwargs.get("tool_calls") or []
        invalid_tool_calls = getattr(msg, "invalid_tool_calls", None) or []
        if tool_calls or invalid_tool_calls:
            return False

        content = msg.text() if callable(getattr(msg, "text", None)) else str(msg.content or "")
        return bool(content.strip())
    
    def invoke(
        self,
        input: Union[str, List[BaseMessage]],
        config: Optional[Dict] = None,
        **kwargs: Any,
    ) -> AIMessage:
        """
        调用模型生成响应
        
        Args:
            input: 输入消息
            config: 配置参数
            **kwargs: 其他参数（包括session_id和analysis_type）
            
        Returns:
            AI消息响应
        """
        
        # 处理输入
        if isinstance(input, str):
            messages = [HumanMessage(content=input)]
        else:
            messages = input
        
        # 调用生成方法
        result = self._generate(messages, **kwargs)
        
        # 返回第一个生成结果的消息
        if result.generations:
            return result.generations[0].message
        else:
            return AIMessage(content="")


def create_deepseek_llm(
    model: str,
    temperature: float = 0.1,
    max_tokens: Optional[int] = None,
    **kwargs
) -> ChatDeepSeek:
    """
    创建DeepSeek LLM实例的便捷函数
    
    Args:
        model: 模型名称
        temperature: 温度参数
        max_tokens: 最大token数
        **kwargs: 其他参数
        
    Returns:
        ChatDeepSeek实例
    """
    return ChatDeepSeek(
        model=model,
        temperature=temperature,
        max_tokens=max_tokens,
        **kwargs
    )


# 为了向后兼容，提供别名
DeepSeekLLM = ChatDeepSeek
