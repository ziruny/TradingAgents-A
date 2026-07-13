# 历史行情单一主链与来源追溯设计

> **已合并。** 本设计已整合到 [数据层解耦重构总设计](/Users/khye/project/AI/TradingAgents-CN/docs/refactors/2026-05-21-data-layer-separation-roadmap/README.md) 的「阶段 2：收口 ingestion 主链」中。后续请以 5.21 为准，本文档保留作为详细参考。

## 背景

当前 A 股历史行情的业务真源已经基本收敛到 `stock_daily_quotes`：

- 历史查询接口主要从 `stock_daily_quotes` 读取
- 技术分析、研究搜索、热点分析等模块主要从 `stock_daily_quotes` 读取
- `daily` 与 `daily_basic` 已经按字段职责分别写入同一条日线记录

但写入链路和来源表达仍然不够稳定，导致“同一条数据看起来像真源，但来源解释不够严谨”的问题仍然存在。

本设计先解决两个目标：

1. 历史行情写入只保留一条生产主链
2. 每一类字段都能追溯到明确的来源、接口、执行批次和更新时间

本文档是改造前的分析与设计说明，当前阶段不直接落代码行为变更。

## 当前现状

### 读侧

- `HistoricalDataService` 绑定的集合是 `stock_daily_quotes`
- 多数业务查询已经把 `stock_daily_quotes` 视为历史行情真源
- 最新价格、估值、市值等时间敏感字段也主要从 `stock_daily_quotes` 取值

### 写侧

当前历史相关写入入口仍然较多：

- `historical_quotes_sync`
  - 负责 `daily` 价格字段
- `daily_basic_sync`
  - 负责 `daily_basic` 估值/市值字段
- `historical_quotes_full_refresh`
  - 顺序执行 `daily` 全覆盖 + `daily_basic` 全覆盖
- 单股历史全覆盖刷新
  - 顺序执行 `daily` 单股刷新 + `daily_basic` 单股刷新
- 旧多数据源历史任务
  - `tushare_historical_sync`
  - `akshare_historical_sync`
  - `baostock_historical_sync`
- 旧多周期/多数据源工具链
  - 仍保留按 `data_source` 写入或对比的遗留语义

### 元数据表达

当前 `stock_daily_quotes` 记录里通常只有一个顶层 `data_source` 和一个顶层 `updated_at`。

这对“单接口整文写入”的场景足够，但对现在这种“同一条记录分阶段更新不同字段”的模型不够准确：

- `daily` 更新价格字段后会把 `data_source` 改成 `tushare_daily`
- `daily_basic` 更新估值字段后并不会完整表达“价格字段仍然来自 `daily`”
- 顶层 `updated_at` 无法说明到底是哪个字段组刚刚被修改
- 查询层还保留 `data_source` 过滤语义，容易给人“同一股票同一天可并存多个来源版本”的错觉

## 现有不稳定点

### 1. 单条记录，多来源字段，但只有单一顶层来源

`stock_daily_quotes` 已采用 `symbol + trade_date + period` 唯一约束。

这意味着：

- 一只股票一个交易日只有一条业务记录
- 顶层 `data_source` 只能代表“最近一次覆盖这个字段的写入者”
- 它不能准确代表整条记录所有字段的真实来源

### 2. 查询语义和存储模型不一致

当前部分服务仍支持：

- 按 `data_source` 查询历史数据
- 按 `data_source` 获取某股票最新历史日期
- 按 `data_source` 做覆盖率统计

但在单记录真源模型下，这些语义会产生歧义：

- 它查到的是“最后一次留下该字段标签的记录”
- 不是“某数据源独立保存的一套完整历史事实”

### 3. 生产写入口过多

如果多个任务都能写 `stock_daily_quotes`，即使它们都声称“只改自己的字段”，仍会带来几个问题：

- 同步状态难以统一解释
- 回补和全覆盖行为不容易复盘
- 失败重试边界不清楚
- 出现异常值时，很难快速判断是哪一条入口写进去的

### 4. 缺少批次级审计

`sync_status` 更像“最近一次状态快照”，不足以承担完整审计能力：

- 无法完整记录每次执行的输入参数
- 无法记录阶段拆分和阶段耗时
- 无法保留每次执行的错误明细
- 无法把某条日线记录稳定关联到某一次具体任务执行

## 设计目标

### 目标

- 历史行情生产写入只保留一条主链
- 业务读侧统一从数据库真源读取
- 每个字段组都能追溯来源
- 每次同步执行都能追溯批次
- 保持 `stock_daily_quotes` 单日单记录原则不变
- 保持局部 `$set` 更新，不做整文替换

### 非目标

- 本次不恢复多数据源并行写入生产真源
- 本次不把历史查询重新设计成“多版本 K 线仓库”
- 本次不改变已有业务读接口的主要返回结构
- 本次不在第一阶段引入复杂事件溯源系统

## 目标架构

### 一条生产主链

历史行情生产写入只保留一个任务标识：

- `historical_quotes_sync`

这条主链负责把一个交易日的历史真源完整落库，内部按阶段顺序执行：

1. `daily` 阶段
2. `daily_basic` 阶段
3. 未来可选的 `adj/qfq/hfq` 阶段

### 多种执行模式，但同一条链

不再把“最新同步 / 日期回补 / 单股刷新 / 全覆盖刷新”视为不同写入口，而是视为同一主链的不同模式：

- `incremental`
- `backfill_range`
- `full_refresh_all`
- `full_refresh_symbol`

这样做的结果是：

- 任务解释口径统一
- 追溯字段统一
- 审计数据统一
- 告警和观测口径统一

### 旧数据源任务的定位

旧的 `tushare_historical_sync`、`akshare_historical_sync`、`baostock_historical_sync` 不再作为生产真源写入口。

它们后续只允许保留两种定位中的一种：

1. 完全下线
2. 留作诊断/校验工具，但不得写 `stock_daily_quotes`

生产库只接受单一主链写入。

## 目标来源模型

### 设计原则

来源追溯不应只用一个顶层 `data_source` 表示整条记录，而应按字段组记录。

建议在 `stock_daily_quotes` 中引入稳定的 `lineage` 结构。

### 推荐结构

```json
{
  "symbol": "000001",
  "trade_date": "2026-05-20",
  "period": "daily",

  "open": 12.31,
  "high": 12.56,
  "low": 12.12,
  "close": 12.48,
  "volume": 123456789,
  "amount": 1532000000,

  "total_mv": 251234567.89,
  "circ_mv": 188765432.10,
  "pe": 9.82,
  "pb": 0.91,

  "lineage": {
    "price": {
      "source": "tushare",
      "interface": "daily",
      "writer_job": "historical_quotes_sync",
      "writer_mode": "incremental",
      "run_id": "hist-20260520-173000-8f2a",
      "updated_at": "2026-05-20T17:31:05Z"
    },
    "metrics": {
      "source": "tushare",
      "interface": "daily_basic",
      "writer_job": "historical_quotes_sync",
      "writer_mode": "incremental",
      "run_id": "hist-20260520-173000-8f2a",
      "updated_at": "2026-05-20T17:34:12Z"
    },
    "adjusted": {
      "source": "tushare",
      "interface": "adj_factor",
      "writer_job": "historical_quotes_sync",
      "writer_mode": "incremental",
      "run_id": "hist-20260520-173000-8f2a",
      "updated_at": "2026-05-20T17:36:40Z"
    }
  },

  "writer_job": "historical_quotes_sync",
  "last_run_id": "hist-20260520-173000-8f2a",
  "created_at": "2026-05-20T17:31:05Z",
  "updated_at": "2026-05-20T17:36:40Z"
}
```

### 字段解释

- `lineage.price`
  - 只代表价格字段组来源
- `lineage.metrics`
  - 只代表 `daily_basic` 字段组来源
- `lineage.adjusted`
  - 只代表复权字段组来源
- `writer_job`
  - 最后一次触达这条记录的主链任务名
- `last_run_id`
  - 最后一次写这条记录的执行批次
- 顶层 `updated_at`
  - 保留为整条记录最近一次修改时间
- 真实追溯时优先看 `lineage.*.updated_at`

### 为什么用字段组而不是每个字段单独记来源

因为当前系统已经天然按字段组拆职责：

- `daily` 负责价格字段
- `daily_basic` 负责估值/市值字段
- `pro_bar` 将来负责复权字段

按字段组记录来源已经足够支撑审计，复杂度也明显低于逐字段 provenance。

## 执行审计模型

### `sync_status` 的定位

`sync_status` 继续保留，但只承担“最近状态快照”的职责。

建议后续只保留下面这些主键语义：

- `historical_quotes_sync`
- `historical_quotes_sync:<trade_date>`
- `historical_quotes_full_refresh`

不再让它承担完整执行历史仓库角色。

### 新增批次审计集合

建议新增：

- `data_sync_runs`

用于记录每次主链执行的完整审计信息。

### 推荐结构

```json
{
  "run_id": "hist-20260520-173000-8f2a",
  "job": "historical_quotes_sync",
  "mode": "incremental",
  "scope": {
    "trade_dates": ["2026-05-20"],
    "symbols": null
  },
  "status": "completed",
  "started_at": "2026-05-20T17:30:00Z",
  "finished_at": "2026-05-20T17:36:40Z",
  "stages": [
    {
      "name": "daily",
      "interface": "daily",
      "source": "tushare",
      "status": "completed",
      "updated_fields": ["open", "high", "low", "close", "volume", "amount", "pct_chg", "change", "pre_close"],
      "success_count": 5231,
      "failed_count": 0,
      "started_at": "2026-05-20T17:30:00Z",
      "finished_at": "2026-05-20T17:31:05Z"
    },
    {
      "name": "daily_basic",
      "interface": "daily_basic",
      "source": "tushare",
      "status": "completed",
      "updated_fields": ["total_mv", "circ_mv", "pe", "pe_ttm", "pb", "turnover_rate"],
      "success_count": 5198,
      "failed_count": 33,
      "started_at": "2026-05-20T17:31:06Z",
      "finished_at": "2026-05-20T17:34:12Z"
    }
  ],
  "errors": []
}
```

### 作用

- 定位某天异常数据是哪个批次写入
- 回放某次回补到底跑了哪些日期
- 分析某阶段是否经常失败
- 解释一条记录的 `run_id` 到底对应了什么上下文

## 读侧规则

### 业务接口

业务接口继续统一读取 `stock_daily_quotes`，不再临时请求外部历史接口。

### 管理/调试接口

管理侧可以额外暴露：

- `lineage`
- `last_run_id`
- `writer_job`
- 某个 `run_id` 对应的 `data_sync_runs` 详情

### 历史查询接口收口原则

`HistoricalDataService` 中以下语义应逐步退役或改造：

- `data_source` 过滤
- 按 `data_source` 求最新日期
- 按 `data_source` 做业务查询统计

原因不是“技术上查不到”，而是这些语义在单记录真源模型下不再准确。

更合理的替代方式是：

- 按 `lineage.price.source`、`lineage.metrics.source` 做调试查询
- 或按 `run_id`、`writer_job` 做审计查询

## 写入稳定性规则

### 1. 只能局部更新自己负责的字段

- `daily` 只写价格字段组和 `lineage.price`
- `daily_basic` 只写指标字段组和 `lineage.metrics`
- 未来 `adjusted` 只写复权字段组和 `lineage.adjusted`

### 2. 禁止空值覆盖

如果接口没有返回值，或者返回无效值：

- 不写空值
- 不删除旧值
- 不改变对应字段组的 `updated_at`

### 3. 缺失基础日线时，`daily_basic` 不主动补造壳记录

当前 `daily_basic` 使用 `upsert=False` 只更新已有日线记录，这个方向是对的，应继续保留。

原因：

- 历史日线真源应先由 `daily` 建立骨架
- `daily_basic` 不应单独创造“只有估值没有价格”的伪完整日线

### 4. 状态记录必须与业务主链一致

主链状态应统一写到：

- `sync_status`
- `data_sync_runs`
- `stock_daily_quotes.lineage.*.run_id`

三者之间必须可互相跳转验证。

## 对现有模块的影响

### 需要后续改造的重点模块

- [app/main.py](/Users/khye/project/AI/TradingAgents-CN/app/main.py)
  - 历史任务注册需要收口
- [app/worker/daily_historical_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/daily_historical_sync_service.py)
  - 需要成为主链的价格阶段
- [app/worker/daily_basic_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/daily_basic_sync_service.py)
  - 需要成为主链的指标阶段
- [app/services/data/quotes/historical_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/quotes/historical_data_service.py)
  - 查询语义需要从“按数据源过滤”转向“按真源+lineage 查询”
- [app/routers/data/quotes/historical_data.py](/Users/khye/project/AI/TradingAgents-CN/app/routers/data/quotes/historical_data.py)
  - 接口文案和参数需要同步收口
- [app/routers/data/sync/stock_sync.py](/Users/khye/project/AI/TradingAgents-CN/app/routers/data/sync/stock_sync.py)
  - 手动历史同步接口需要改为主链模式触发

### 可以保留但需降级定位的模块

- `tushare_sync_service` 历史写入逻辑
- `akshare_sync_service` 历史写入逻辑
- `baostock_sync_service` 历史写入逻辑
- `multi_period_sync_service`

这些模块若继续存在，应明确标成：

- 工具链
- 校验链
- 对账链

而不是生产真源写链。

## 分阶段改造方案

### Phase 0：设计冻结

- 明确 `stock_daily_quotes` 是唯一业务真源
- 明确历史生产写入只保留 `historical_quotes_sync`
- 明确 `lineage` 和 `data_sync_runs` 设计

### Phase 1：主链收口

- 把 `historical_quotes_sync` 扩为内部串行执行 `daily + daily_basic`
- 保留现有手动入口，但都转成调用同一主链不同模式
- 停用旧独立历史调度任务

### Phase 2：来源可追溯

- 为 `daily` 写入增加 `lineage.price`
- 为 `daily_basic` 写入增加 `lineage.metrics`
- 新增 `data_sync_runs`
- 改写 `sync_status` 口径

### Phase 3：读侧语义收口

- 清理 `HistoricalDataService` 的 `data_source` 业务过滤能力
- 管理端改为展示 `lineage` / `run_id`
- 保留必要的调试接口，但不再误导为多来源并行真源

### Phase 4：工具链隔离

- 旧多数据源历史同步服务迁移到对账工具域
- 若无实际用途，直接下线

## 验收标准

完成改造后，应满足以下条件：

1. 生产环境只有一个历史主链任务会写 `stock_daily_quotes`
2. 任一历史记录都能看到价格字段组与指标字段组的来源信息
3. 给定任一异常记录，都能通过 `run_id` 找到对应同步批次
4. 给定任一同步批次，都能解释其影响范围、阶段结果、错误情况
5. 历史业务接口不再依赖外部源即时取数
6. 历史查询接口不再用模糊的顶层 `data_source` 语义冒充多版本历史仓库

## 决策结论

历史行情完全可以改成和盘中行情类似的“单一主链落库 + 统一读数据库”模式，而且这是让数据稳定、可解释、可审计的正确方向。

真正需要补上的，不是再加一个同步任务，而是：

- 收口写入口
- 明确字段组来源
- 引入批次审计
- 清理不再准确的旧查询语义

在这些约束建立之前，继续追加历史同步入口，只会让数据解释成本越来越高。
