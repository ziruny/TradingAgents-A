"""
错误处理和重试机制

提供统一的错误处理和重试逻辑，用于处理：
- API限流错误
- 数据验证失败
- 网络超时等临时性错误
"""
import asyncio
import logging
from typing import Callable, Any, Optional, List
from datetime import datetime

logger = logging.getLogger(__name__)


class RateLimitHandler:
    """
    API限流处理器
    
    功能：
    - 检测限流错误
    - 自动重试
    - 指数退避
    """
    
    def __init__(
        self,
        max_retries: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 60.0,
        backoff_factor: float = 2.0
    ):
        """
        Args:
            max_retries: 最大重试次数
            initial_delay: 初始延迟时间（秒）
            max_delay: 最大延迟时间（秒）
            backoff_factor: 退避因子（每次重试延迟时间乘以此因子）
        """
        self.max_retries = max_retries
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.backoff_factor = backoff_factor
    
    async def call_with_retry(
        self,
        func: Callable,
        *args,
        **kwargs
    ) -> Any:
        """
        带重试的API调用
        
        Args:
            func: 要调用的函数
            *args: 函数参数
            **kwargs: 函数关键字参数
            
        Returns:
            函数返回值
            
        Raises:
            Exception: 重试次数用尽后抛出最后一次的异常
        """
        delay = self.initial_delay
        last_exception = None
        
        for attempt in range(self.max_retries + 1):
            try:
                # 调用函数
                result = await func(*args, **kwargs)
                
                # 成功返回
                if attempt > 0:
                    logger.info(f"✅ 重试成功 (第{attempt}次重试)")
                return result
                
            except Exception as e:
                last_exception = e
                
                # 检查是否为限流错误
                if self._is_rate_limit_error(str(e)):
                    if attempt < self.max_retries:
                        logger.warning(
                            f"⚠️ 检测到限流错误，{delay:.1f}秒后重试 "
                            f"(第{attempt + 1}/{self.max_retries}次重试)"
                        )
                        await asyncio.sleep(delay)
                        
                        # 指数退避
                        delay = min(delay * self.backoff_factor, self.max_delay)
                    else:
                        logger.error(f"❌ 重试次数用尽，放弃调用")
                        raise
                else:
                    # 非限流错误，直接抛出
                    raise
        
        # 理论上不会到这里，但为了类型检查
        if last_exception:
            raise last_exception
    
    def _is_rate_limit_error(self, error_msg: str) -> bool:
        """
        检测是否为API限流错误
        
        Args:
            error_msg: 错误信息
            
        Returns:
            是否为限流错误
        """
        rate_limit_keywords = [
            "每分钟最多访问",
            "每分钟最多",
            "rate limit",
            "too many requests",
            "访问频率",
            "请求过于频繁",
            "429",  # HTTP 429 Too Many Requests
            "quota exceeded",
            "超出配额",
            "超过限制"
        ]
        
        error_msg_lower = error_msg.lower()
        return any(keyword in error_msg_lower for keyword in rate_limit_keywords)


class DataValidationHandler:
    """
    数据验证失败处理器
    
    功能：
    - 处理数据验证失败
    - 判断问题严重程度
    - 记录验证失败详情
    """
    
    def __init__(self):
        self.validation_failures: List[dict] = []
    
    def handle_validation_failure(
        self,
        symbol: str,
        data: dict,
        issues: List[str],
        action: str = "skip"
    ) -> bool:
        """
        处理数据验证失败
        
        Args:
            symbol: 股票代码
            data: 原始数据
            issues: 问题列表
            action: 处理动作 (skip/fix/ignore)
            
        Returns:
            是否应该继续处理（True=继续，False=跳过）
        """
        # 记录验证失败
        failure_record = {
            'symbol': symbol,
            'timestamp': datetime.now().isoformat(),
            'issues': issues,
            'data': data,
            'action': action
        }
        self.validation_failures.append(failure_record)
        
        # 判断严重程度
        is_critical = self._is_critical_issue(issues)
        
        if is_critical:
            logger.error(
                f"❌ {symbol} 数据验证失败（严重问题）: {', '.join(issues)}"
            )
            return False  # 跳过此数据
        else:
            logger.warning(
                f"⚠️ {symbol} 数据验证失败（轻微问题）: {', '.join(issues)}"
            )
            
            if action == "skip":
                return False
            elif action == "fix":
                # TODO: 实现数据修复逻辑
                return True
            elif action == "ignore":
                return True
            else:
                return False
    
    def _is_critical_issue(self, issues: List[str]) -> bool:
        """
        判断是否为严重问题
        
        Args:
            issues: 问题列表
            
        Returns:
            是否为严重问题
        """
        critical_keywords = [
            "缺少必需字段",
            "价格为负",
            "成交量为负",
            "成交额为负",
            "数据类型错误",
            "日期格式错误"
        ]
        
        for issue in issues:
            for keyword in critical_keywords:
                if keyword in issue:
                    return True
        
        return False
    
    def get_failure_summary(self) -> dict:
        """
        获取验证失败统计摘要
        
        Returns:
            统计摘要字典
        """
        if not self.validation_failures:
            return {
                'total': 0,
                'by_issue': {},
                'by_symbol': {}
            }
        
        # 按问题类型统计
        by_issue = {}
        for failure in self.validation_failures:
            for issue in failure['issues']:
                by_issue[issue] = by_issue.get(issue, 0) + 1
        
        # 按股票统计
        by_symbol = {}
        for failure in self.validation_failures:
            symbol = failure['symbol']
            by_symbol[symbol] = by_symbol.get(symbol, 0) + 1
        
        return {
            'total': len(self.validation_failures),
            'by_issue': by_issue,
            'by_symbol': by_symbol
        }
    
    def clear_failures(self):
        """清空验证失败记录"""
        self.validation_failures.clear()
