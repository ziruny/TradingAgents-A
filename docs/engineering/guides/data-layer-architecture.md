# 数据层架构与同步策略

## 文档范围

这份文档只回答三件事：

- 真源集合是什么
- 字段口径如何保持一致
- 同步和查询的边界怎么收住

不在这里额外设计新的抽象层或长期框架。

## 当前真源

- `stock_basic_info`：股票名称、代码、行业等静态信息。
- `stock_daily_quotes`：时间敏感行情与每日指标的统一真源。
- `recommendations`：技术分析结果。
- `stock_news`：新闻与公告真源。

## 核心原则

- 一只股票一个交易日只保留一条 `stock_daily_quotes` 记录。
- `daily` 和 `daily_basic` 写入同一集合，但只更新各自负责的字段。
- 接口没有返回的字段，禁止写空值覆盖原值。
- 时间敏感指标不要回退到 `stock_basic_info`。
- API 兼容字段可以保留，但不能反向决定真源结构。

## 统一字段约定

### 证券标识字段

所有股票相关集合至少保持下面几类标识字段一致：

- `code`
  - 兼容主键
  - A 股当前仍普遍按 6 位代码查询
- `symbol`
  - 标准化代码字段
  - A 股通常与 `code` 相同
- `full_symbol`
  - 带交易所后缀的标准代码，如 `000001.SZ`
- `market`
  - 市场标识，如 `CN` / `HK` / `US`
- `exchange`
  - 交易所代码，如 `SZSE` / `SSE`

要求：

- 写入链路必须保证这些字段可互相推导
- A 股现阶段允许 `code` 兼容查询，但新增逻辑应优先依赖 `symbol`

## 真源集合模型

### `stock_basic_info`

推荐最小字段集：

```json
{
  "code": "000001",
  "symbol": "000001",
  "ts_code": "000001.SZ",
  "full_symbol": "000001.SZ",
  "name": "平安银行",
  "industry": "银行",
  "area": "深圳",
  "market": "主板",
  "exchange": "SZSE",
  "list_status": "L",
  "list_date": "1991-04-03",
  "data_source": "tushare",
  "updated_at": "2026-05-19T11:00:00"
}
```

说明：

- `stock_basic_info` 是证券画像真源，不是最新估值真源。
- 允许保留来源扩展字段，但最小字段集必须跨数据源稳定。

### `stock_daily_quotes`

推荐最小字段集：

```json
{
  "symbol": "000001",
  "code": "000001",
  "full_symbol": "000001.SZ",
  "market": "CN",
  "trade_date": "2026-05-19",
  "period": "daily",
  "open": 12.5,
  "high": 12.8,
  "low": 12.3,
  "close": 12.65,
  "pre_close": 12.45,
  "change": 0.2,
  "pct_chg": 1.61,
  "volume": 125000000,
  "amount": 1580000000,
  "turnover_rate": 2.35,
  "pe": 5.2,
  "pb": 0.8,
  "total_mv": 2500.0,
  "circ_mv": 2100.0,
  "data_source": "tushare_rtk",
  "updated_at": "2026-05-19T14:45:00"
}
```

说明：

- `stock_daily_quotes` 是行情、估值和日指标统一真源。
- 读侧如果要取“最新值”，应从该集合按 `trade_date` 倒序读取，而不是回退到 `stock_basic_info`。

### `stock_news`

推荐最小字段集：

```json
{
  "symbol": "000001",
  "market": "CN",
  "title": "平安银行披露季度报告",
  "content": "......",
  "url": "https://example.com/news/1",
  "source": "Tushare",
  "data_source": "tushare",
  "publish_time": "2026-05-19T09:30:00",
  "category": "announcement",
  "updated_at": "2026-05-19T09:35:00"
}
```

说明：

- `stock_news` 是新闻读侧唯一真源。
- 后台可以有多源同步，但查询侧不得把 provider 返回结果直接拼进响应。

## API 读模型

读模型参考：

- [app/models/stock_models.py](/Users/khye/project/AI/TradingAgents-CN/app/models/stock_models.py) 中的 `StockBasicInfoExtended`
- [app/models/stock_models.py](/Users/khye/project/AI/TradingAgents-CN/app/models/stock_models.py) 中的 `MarketQuotesExtended`

原则：

- API 模型用于返回数据，不用于定义真源结构
- 查询接口只返回数据库已有字段，不现场补抓

## 标准化规则

统一数据模型只有在标准化规则写清楚时才真正成立。

### 代码标准化

- A 股：
  - `symbol` 使用 6 位代码
  - `full_symbol` 使用交易所后缀，如 `000001.SZ`
- 港美股：
  - 应保持 `market + code` 联合唯一
  - 不允许仅凭裸 `code` 混淆不同市场证券

### 日期标准化

- `trade_date` 统一使用 `YYYY-MM-DD`
- `list_date` / `delist_date` 应逐步统一为 `YYYY-MM-DD`
- `publish_time` / `updated_at` 应使用 datetime

### 单位标准化

- `volume` 统一使用“股”
- `amount` 统一使用“元”
- `total_mv` / `circ_mv` 需明确单位并保持全链路一致
  - 当前 A 股链路中常以“亿元”为展示口径
  - 若底层写入仍保留别的单位，必须在标准化层完成转换

### 来源标准化

- `source` 用于兼容历史字段
- `data_source` 作为统一来源字段
- 后续新逻辑应优先依赖 `data_source`

## `stock_daily_quotes` 字段来源

### `daily`

- 价格类字段：`open`、`high`、`low`、`close`
- 成交类字段：`volume`、`amount`
- 行情类字段：`pct_chg`

### `daily_basic`

- 估值和市值类字段：`total_mv`、`circ_mv`、`pe`、`pe_ttm`、`pb`
- 交易指标：`turnover_rate`

### `adjusted`

- 复权因子：`adj_factor`
- 更新时间戳：`adj_updated_at`

## 同步任务拆分

### 实时日线同步

- 使用 `rt_k`
- 仅保留一条定时主链负责落库
- 工作日每 15 分钟执行一次，但仅在 9:30-11:30、13:00-15:00 生效
- 只更新当日未复权价格相关字段

### 历史日线同步

- 使用 `daily`
- 只更新 `daily` 自己负责的价格与成交字段

### 每日指标同步

- 使用 `daily_basic`
- 只更新 `daily_basic` 自己负责的估值与市值字段

### 复权因子同步

- 使用 `adj_factor`
- 增量模式：`api.adj_factor(trade_date=today)`，1 次 API 调用获取全市场当日复权因子
- 全覆盖模式：`api.adj_factor(ts_code=XXXXXX)` 逐只股票获取全量历史因子，约 28 分钟
- 只更新 `adj_factor` 和 `adj_updated_at` 字段

## 手动全覆盖刷新

- “历史日线同步【全覆盖】” 和智能投研中的单股全覆盖刷新，都要分别走 `daily` 与 `daily_basic`。
- `adjusted` 全覆盖走独立任务 `adjusted_full_refresh`，逐只股票获取全量因子，不走主链编排器。
- 两个接口各自独立遍历、独立写入、独立限流。
- 全覆盖仍然必须使用局部 `$set` 更新，不能整文替换。

## 查询规则

- A 股查询统一使用 `symbol`，不要用 `full_symbol` 作为主查询字段。
- A 股最新行情和盘中快照统一读取 `stock_daily_quotes` 最新 `daily` 记录，不再依赖 `market_quotes` 或 `realtime_quotes`。
- 实时行情展示统一读取数据库快照，不要在页面、接口或单股刷新流程中临时调用 `rt_k`。
- 智能投研展示最新指标时，应取“最新可用交易日”的 `stock_daily_quotes` 记录；若当天未收盘或未同步完成，可取前一交易日，但来源仍然必须是 `stock_daily_quotes`。
- `stock_basic_info` 的时间敏感字段只能作为冗余展示，不作为最终行情判定依据。

## 风险点

- 混用不同接口字段会把空值覆盖到真数据。
- 直接从 `stock_basic_info` 取 PE / PB / 市值会造成口径失真。
- 不同时间类型混用会导致排序、筛选、详情回放异常。
- 如果只有 API 模型，没有真源模型定义，后续同步任务会继续把“响应结构”误当“落库结构”。

## 当前同步侧适配层分析

### `data_adapter.py` 现状

对应文件：

- [app/services/data/adapter/data_adapter.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/adapter/data_adapter.py)

结论：

- 这个文件现在只保留 `*_unified` 命名。
- 它不再对 `app` 层暴露 `with_fallback` 兼容接口，也不再通过 `DataSourceManager` 旧别名对外使用。
- 它的主要行为，是把请求转发给 `tradingagents.dataflows.*_unified` 接口，再返回 `"unified"` 作为来源标识。

这意味着：

- 当前问题更偏向“过渡层和命名未清理”，而不是“查询路径仍在多源乱跳”。
- 真正需要继续收口的，是同步侧接口语义和命名，不要继续叠新抽象。

### `multi_source_basics_sync_service.py` 现状

对应文件：

- [app/services/data/sync/multi_source_basics_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/sync/multi_source_basics_sync_service.py)

结论：

- 它已经通过 `UnifiedDataAdapter` 调用统一命名接口。
- 实际股票列表和 daily_basic 数据，已经来自 unified dataflows。
- 这一层当前更适合继续保持轻量，只承担同步编排，不再扩散兼容语义。

## 最小数据模型落地要求

为了避免后续又把 API 返回结构、旧缓存结构、同步入库结构混在一起，数据层只要求维护最小稳定模型：

- `stock_basic_info`
  - 证券画像真源
  - 必须稳定包含：`code`、`symbol`、`full_symbol`、`name`、`industry`、`market`、`exchange`、`list_status`、`list_date`、`data_source`、`updated_at`
- `stock_daily_quotes`
  - 行情与每日指标真源
  - 必须稳定包含：`symbol`、`code`、`full_symbol`、`market`、`trade_date`、`period`、`open`、`high`、`low`、`close`、`pre_close`、`change`、`pct_chg`、`volume`、`amount`、`turnover_rate`、`pe`、`pb`、`total_mv`、`circ_mv`、`data_source`、`updated_at`
- `stock_news`
  - 新闻与公告真源
  - 必须稳定包含：`symbol`、`market`、`title`、`content`、`url`、`source`、`data_source`、`publish_time`、`category`、`updated_at`

补充原则：

- 这是“最小稳定字段集”，不是鼓励继续叠更多兼容字段。
- 同步链路可以保留来源扩展字段，但查询和业务逻辑必须优先依赖这套稳定字段。
- 若某个业务字段无法稳定写入这三个真源集合，就不应在业务层被当成可靠真值。

最小处理原则：

- 只改误导性的命名
- 不为这层再增加一套长期抽象
- 不改变底层抓取和落库行为

## 相关设计

- 历史主链收口与来源追溯设计：
  [历史行情单一主链与来源追溯设计](/Users/khye/project/AI/TradingAgents-CN/docs/refactors/2026-05-20-historical-single-writer-traceability/README.md)
