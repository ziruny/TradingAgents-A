# 时间敏感指标真源说明

## 结论

时间敏感指标的唯一真源是 `stock_daily_quotes` 集合中按 `trade_date` 倒序后的最新一条记录。

- 字段：`total_mv`、`circ_mv`、`pe`、`pe_ttm`、`pb`/`pb_mrq`、`turnover_rate` 等最新指标字段
- 单位：`万元`
- 语义：该交易日对应的最新日度指标值

## 禁止事项

以下字段禁止再被当作“最新时间敏感指标”使用：

- `stock_basic_info.total_mv`
- `stock_basic_info.circ_mv`
- `stock_basic_info.pe`
- `stock_basic_info.pe_ttm`
- `stock_basic_info.pb`
- `stock_basic_info.pb_mrq`
- `stock_basic_info.turnover_rate`
- 任何从 `money_cap`、`price * share` 临时反推后直接覆盖最新指标的值

`stock_basic_info` 只用于名称、行业、市场等静态信息，不能冒充 `stock_daily_quotes` 的最新日度指标。

## 代码约定

统一使用共享工具：

- `tradingagents/utils/market_cap_utils.py`
  - `extract_latest_market_caps_from_daily_quote()`
  - `wan_to_yi()`

其中：

- `extract_latest_market_caps_from_daily_quote()` 只认 `stock_daily_quotes` 最新记录
- 不在工具内部读取 `stock_basic_info`
- 上层如果拿不到 `stock_daily_quotes` 最新指标，应显示 `N/A` 或空值，而不是私自换源

## 当前已切换的链路

- `app/services/engine/dimension_builders.py`
  - 智能研判/统一画像中的最新市值、估值、换手率
- `app/services/analysis/technical_analysis_service.py`
  - 技术分析综合报告中的最新市值与基本面快照输入
- `tradingagents/dataflows/optimized_china_data.py`
  - A 股数据报告中的最新市值展示

## 单位说明

- `stock_daily_quotes.total_mv/circ_mv`：`万元`
- 前端统一画像 `FundamentalDimension.total_mv/circ_mv`：沿用 `万元`
- 只有在展示为“亿元”时，才允许通过 `wan_to_yi()` 做只读转换

## 以后改动规则

以后凡是改市值逻辑，先改 `market_cap_utils.py` 和本文件，再改业务调用点。  
不允许在业务文件里再次散落“万元/亿元”猜测式换算，也不允许把 `stock_basic_info` 的时间敏感字段混进最新指标链路。
