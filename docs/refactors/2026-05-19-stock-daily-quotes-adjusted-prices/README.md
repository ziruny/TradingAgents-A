# `stock_daily_quotes` 复权行情设计方案

> **实现状态（2026-05-22 最终版）：**
> - 写侧：已实现。使用 `api.adj_factor(trade_date)` 1 次调用获取全市场复权因子，写入 `stock_daily_quotes.adj_factor` 字段。
> - 读侧：已实现。K 线接口通过公式实时计算：前复权 `close × adj_factor[t] / adj_factor[base]`，后复权 `close × adj_factor[t]`。
> - adjusted 是 `historical_quotes_sync` 主链的第三个阶段（daily → daily_basic → adjusted），由主链统一调度（17:30 和 03:30）。全量覆盖通过 `historical_quotes_full_refresh` 触发（默认暂停，手动启用）。

## 背景

当前系统在进行股票走势分析、异常涨跌判断、技术指标计算时，默认使用的是 `stock_daily_quotes` 中的原始日线价格字段：

- `open`
- `high`
- `low`
- `close`
- `pre_close`
- `change`
- `pct_chg`

这套原始价格适合展示“真实市场成交价”，但不适合直接用于历史走势分析。

当股票发生以下公司行为时：

- 送股
- 转增
- 拆股
- 分红除息
- 配股

原始价格会在除权除息日产生机械性跳变。如果分析引擎直接拿未复权数据计算跌幅、回撤、趋势或技术指标，就会把这种“价格重置”误判为真实暴跌。

## 问题定义

当前误判的典型表现：

- 系统把送股后的价格下调识别为“严重下跌”
- 趋势识别把除权日当成趋势破位
- 技术指标在除权日前后出现断层
- 热点捕捉、智能投研、技术分析对同一只股票给出偏差结论

## 目标

为 `stock_daily_quotes` 增加前复权和后复权行情数据，使系统可以明确区分：

- `原始价格`：用于真实行情展示、交易价格展示
- `前复权价格`：用于趋势分析、技术分析、异常涨跌判断
- `后复权价格`：用于长期累计收益分析、历史净值类回溯

本次设计的目标不是立即改完整个系统，而是先建立：

1. 清晰的数据结构
2. 清晰的同步策略
3. 清晰的读写规范
4. 清晰的默认使用口径

## 设计原则

### 1. 保持 `stock_daily_quotes` 单日单记录原则

现有数据层原则明确要求：

- 一只股票一个交易日只保留一条 `stock_daily_quotes` 记录

因此本次不采用“按 `adj` 类型拆成多条记录”的方案，而采用：

- 单条记录内新增前复权、后复权字段

### 2. 不覆盖原始价格字段

原始价格字段必须继续保留：

- `open`
- `high`
- `low`
- `close`
- `pre_close`
- `change`
- `pct_chg`

原因：

- 页面展示真实成交价格需要原始口径
- 模拟交易需要真实价格口径
- 现有部分接口和图表仍依赖原始价格字段

### 3. 分析口径默认切换为前复权

系统后续分析应遵守以下默认规则：

- 看走势：前复权
- 算技术指标：前复权
- 判断异常下跌：前复权
- 展示真实价格：未复权
- 看长期累计收益：后复权

## 方案对比

### 方案 A：按复权类型拆成多条记录

例如同一股票同一日期写 3 条：

- `adj=none`
- `adj=qfq`
- `adj=hfq`

缺点：

- 破坏当前“一只股票一天一条记录”的真源设计
- 唯一索引要重做
- 全部读取逻辑都要跟着改查询条件
- 容易把市值、PE、PB 等每日指标复制三份，造成冗余和混淆

### 方案 B：在同一条记录里增加复权字段

同一条文档中同时保存：

- 原始价格
- 前复权价格
- 后复权价格

优点：

- 不破坏现有唯一键
- 不需要复制估值和市值字段
- 与当前 `daily + daily_basic` 合并真源模型兼容
- 可渐进式改造读路径

### 结论

本次采用 **方案 B**。

## 字段设计

### 现有原始字段

保留不变：

- `open`
- `high`
- `low`
- `close`
- `pre_close`
- `change`
- `pct_chg`

### 新增字段（实际实现）

不存储 `qfq_*` / `hfq_*` 物理字段，改为在 K 线查询时通过复权因子公式实时计算。新增一个字段：

- `adj_factor`
  - 累积复权因子，来源：Tushare `api.adj_factor()`
  - 前复权：`qfq_close[t] = close[t] × adj_factor[t] / adj_factor[base]`（base = 查询范围内最新日期）
  - 后复权：`hfq_close[t] = close[t] × adj_factor[t]`

- `adj_updated_at` — 最近一次复权因子更新时间

### 不新增的字段

本次不新增：

- `qfq_volume`
- `qfq_amount`
- `hfq_volume`
- `hfq_amount`

原因：

- 成交量、成交额本身不是价格复权的核心对象
- 当前主要问题集中在价格与涨跌判断
- 先控制改造范围，优先解决误判下跌问题

如果后续确实需要更严格的复权成交口径，再单独扩展。

## 文档结构示例

```json
{
  "symbol": "000001",
  "trade_date": "2026-05-19",
  "period": "daily",

  "open": 10.86,
  "high": 10.93,
  "low": 10.80,
  "close": 10.86,
  ...

  "adj_factor": 134.5794,
  "adj_updated_at": "2026-05-22T17:30:00Z",

  "lineage": { ... }
}
```

复权价格在 K 线查询时通过 `adj_factor` 公式实时计算，不在数据库中存储复权价。
前复权：`close × adj_factor[t] / adj_factor[base]`；后复权：`close × adj_factor[t]`。

## 同步策略

### 数据来源

使用 Tushare `adj_factor` 接口：

- `api.adj_factor(trade_date=yyyymmdd)` → 1 次调用返回全市场所有股票的复权因子（约 5500 条）
- 不受频率限制影响（单次调用）

### 计算公式

```
前复权(qfq): qfq_close[t] = close[t] × adj_factor[t] / adj_factor[base]
后复权(hfq): hfq_close[t] = close[t] × adj_factor[t]
base = 查询范围内最新有 adj_factor 的日期
```

### 写入方式

对 `api.adj_factor` 返回的每条记录，用 `$set` 局部更新 `adj_factor` + `adj_updated_at`。
`upsert=False`，只写入已有日线骨架的记录。

### 同步粒度

作为 `historical_quotes_sync` 主链的第三个阶段（`daily → daily_basic → adjusted`），无独立定时任务：

- **增量**：主链 `sync_latest` 中执行 `sync_adjusted(today)`，1 次 `api.adj_factor(trade_date=today)` 调用
- **回补**：主链 `backfill_range` 中逐日执行 `sync_adjusted(td)`，每日期 1 次 API 调用
- **全覆盖**：通过 `historical_quotes_full_refresh` 调度任务触发（默认暂停），每日期 1 次 API 调用，2000 天约 11 分钟
## 同步策略

### ## 同步优先级与覆盖规则

### 原则

- 原始日线字段由原始行情同步负责
- 前复权字段只由前复权同步负责
- 后复权字段只由后复权同步负责
- 每日指标字段仍只由 `daily_basic` 负责

### 严禁行为

- 用前复权价格覆盖原始 `close`
- 用后复权价格覆盖原始 `close`
- 用空值覆盖已有复权字段

## 索引设计

### 是否需要修改唯一索引

不需要。

继续使用当前唯一键：

- `symbol + trade_date + period`

### 是否需要新增索引

本次可以先不新增专门的复权索引。

原因：

- 复权字段只是在单文档内新增数值列
- 主要查询维度仍是 `symbol + trade_date`
- 现有索引已经足够支撑查询

## 查询与使用规范

### 默认价格口径

#### 页面展示

默认使用未复权：

- `open/high/low/close`

适用场景：

- 当前行情展示
- 股票详情价格展示
- 模拟交易成交参考

#### 技术分析

默认使用前复权：

- `qfq_open/qfq_high/qfq_low/qfq_close`

适用场景：

- MA / EMA / MACD / RSI / 布林带
- 趋势识别
- 回撤判断
- 异常涨跌判断
- 支撑阻力分析

#### 长期收益回溯

默认使用后复权：

- `hfq_open/hfq_high/hfq_low/hfq_close`

适用场景：

- 长周期累计收益
- 长期净值演化

### 接口约定

现有 K 线接口已支持：

- `adj=none`
- `adj=qfq`
- `adj=hfq`

本次改造后：

- `adj=none`：返回原始价格字段 `open/high/low/close`
- `adj=qfq`：返回 `close × adj_factor[t] / adj_factor[base]` 计算的 K 线
- `adj=hfq`：返回 `close × adj_factor[t]` 计算的 K 线

## 对现有模块的影响

### 必须改造

#### 1. A 股历史行情同步

涉及：

- `app/worker/tushare_sync_service.py`
- `app/services/data/quotes/historical_data_service.py`
- `app/services/data/stock/stock_data_standardizer.py`

需要：

- 新增复权字段标准化
- 新增复权字段局部写入

#### 2. K线读取接口

涉及：

- `app/routers/data/stock/stocks.py`
- `app/services/data/stock/unified_stock_service.py`

需要：

- 让 `adj` 参数真正影响返回的价格口径

#### 3. 技术分析模块

涉及：

- `app/services/analysis/technical_analysis_service.py`
- 以及所有直接读取 `stock_daily_quotes.close` 做趋势分析的模块

需要：

- 默认切换到 `qfq_close`

### 建议改造

#### 4. 智能投研 / 热点捕捉中的走势图与画像

涉及：

- 智能投研 K 线图
- 热点股票技术分析
- 股票详情相关趋势展示

建议：

- 图表展示可继续默认用原始价
- 分析逻辑改为前复权
- 或在前端明确支持切换 `未复权 / 前复权 / 后复权`

## 迁移策略

### 方案

采用“增量兼容迁移”：

1. 先扩字段，不删旧字段
2. 先补写新同步逻辑
3. 再逐步改读路径
4. 最后才改默认分析口径

### 阶段划分

#### 阶段 1：数据层扩展

- 新增 `qfq_*`、`hfq_*`、`adj_factor`
- 历史同步和增量同步开始写入

#### 阶段 2：接口层打通

- `/api/stocks/{code}/kline` 真正支持 `adj`

#### 阶段 3：分析层切换

- 技术分析默认改用前复权
- 异常下跌判断默认改用前复权

#### 阶段 4：回填历史数据

- 扫描已有 A 股历史行情
- 补齐前复权/后复权字段

## 风险与注意事项

### 1. 同步成本增加

每次 A 股历史同步将从 1 套日线扩展为 3 套口径，Tushare 调用量会增加。

需要评估：

- 接口权限
- 调用频率
- 同步窗口时长

### 2. 复权价格会随结束日期变化

前复权价格本身是动态口径，历史回补时可能与旧结果略有差异。

这属于正常现象。

### 3. 不能混用价格口径

如果图表用未复权、指标用前复权、解释文本又引用未复权跌幅，就会产生前后矛盾。

因此后续实现时必须在模块内部统一口径。

## 结论

本次推荐方案是：

- 在 `stock_daily_quotes` 单条记录内同时保存原始价格、前复权价格、后复权价格
- 不破坏现有单日单记录真源设计
- 分析默认切到前复权
- 展示默认保留原始价格

这是一条兼容当前架构、改造风险可控、又能真正修复“送股误判暴跌”问题的方案。
