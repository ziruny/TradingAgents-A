from tradingagents.graph.trading_graph import TradingAgentsGraph
from tradingagents.default_config import DEFAULT_CONFIG

# 导入日志模块
from tradingagents.utils.logging_manager import get_logger
logger = get_logger('default')


# Example: Create a custom config
# 示例：创建自定义配置（请根据实际需求修改）
config = DEFAULT_CONFIG.copy()
# config["llm_provider"] = "your_provider"  # 使用您的模型提供商
# config["backend_url"] = "https://your-api-endpoint.com"  # 使用您的API端点
# config["deep_think_llm"] = "your-model-name"  # 使用您的模型名称
# config["quick_think_llm"] = "your-model-name"  # 使用您的模型名称
# config["max_debate_rounds"] = 1  # 辩论轮数
# config["online_tools"] = True  # 是否启用在线工具

# Initialize with custom config
# 使用自定义配置初始化
ta = TradingAgentsGraph(debug=True, config=config)

# Forward propagate
# 前向传播分析
# _, decision = ta.propagate("NVDA", "2024-05-10")
# print(decision)

# Memorize mistakes and reflect
# 记忆错误并反思
# ta.reflect_and_remember(1000)  # parameter is the position returns
