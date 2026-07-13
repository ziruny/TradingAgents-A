# TradingAgents/graph/propagation.py

from typing import Dict, Any, Optional

# 导入统一日志系统
from tradingagents.utils.logging_init import get_logger
logger = get_logger("default")
from tradingagents.agents.utils.agent_states import (
    AgentState,
    InvestDebateState,
    RiskDebateState,
)


class Propagator:
    """Handles state initialization and propagation through the graph."""

    def __init__(self, max_recur_limit=100):
        """Initialize with configuration parameters."""
        self.max_recur_limit = max_recur_limit

    def create_initial_state(
        self,
        ticker: str,
        trade_date: str,
        company_name: str = "",
        memory: Optional[Dict[str, Any]] = None,
        technical_conclusion: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create the initial state for the agent graph.

        Args:
            ticker: 股票代码
            trade_date: 分析日期
            company_name: 股票名称
            memory: 历史记忆数据（可选）
            technical_conclusion: 技术分析结构化结论（可选）
        """
        from langchain_core.messages import HumanMessage

        # 🔥 修复：创建明确的分析请求消息，而不是只传递股票代码
        # 这样可以确保所有LLM（包括DeepSeek）都能理解任务
        display_name = str(company_name or "").strip()
        sym = str(ticker or "").strip()
        if display_name and sym and display_name != sym:
            target = f"{display_name}（{sym}）"
        else:
            target = sym or display_name
        analysis_request = f"请对股票 {target} 进行全面分析，交易日期为 {trade_date}。"

        return {
            "messages": [HumanMessage(content=analysis_request)],
            # 约定：company_of_interest 始终存 ticker（后续 analyst 节点会把它当 ticker 用）
            "company_of_interest": sym,
            # 约定：company_name 存展示名（股票简称），供 prompt 使用
            "company_name": display_name,
            "trade_date": str(trade_date),
            "memory": memory,  # 🔥 添加历史记忆数据
            "technical_conclusion": technical_conclusion,
            "investment_debate_state": InvestDebateState(
                {"history": "", "current_response": "", "count": 0}
            ),
            "risk_debate_state": RiskDebateState(
                {
                    "history": "",
                    "current_risky_response": "",
                    "current_safe_response": "",
                    "current_neutral_response": "",
                    "count": 0,
                }
            ),
            "market_report": "",
            "fundamentals_report": "",
            "sentiment_report": "",
            "news_report": "",
        }

    def get_graph_args(self, use_progress_callback: bool = False) -> Dict[str, Any]:
        """Get arguments for the graph invocation.

        Args:
            use_progress_callback: If True, use 'updates' mode for node-level progress tracking.
                                  If False, use 'values' mode for complete state updates.
        """
        # 使用 'updates' 模式可以获取节点级别的更新，用于进度跟踪
        # 使用 'values' 模式可以获取完整的状态更新
        stream_mode = "updates" if use_progress_callback else "values"

        return {
            "stream_mode": stream_mode,
            "config": {"recursion_limit": self.max_recur_limit},
        }
