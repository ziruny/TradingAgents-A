# 数据层解耦重构总设计

## 背景

当前项目已经出现两种并存的数据架构：

- 新架构：独立同步任务抓取数据并落库，业务接口主要读 MongoDB
- 旧架构：业务接口或业务服务在查不到数据时直接调用 provider、fallback adapter 或同步服务进行现场抓取

这会带来几个直接问题：

- 业务层和数据层边界不清晰
- 查询结果不稳定，同一接口可能有时查库、有时临时抓外部源
- 同步失败与查询失败混在一起，难以定位
- 同一类数据既像“数据库真源”，又像“临时缓存”
- 很难建立统一的审计、告警、回放和数据质量治理

本次重构的目标不是一次性重写所有实现，而是分阶段把系统收敛到统一架构：

1. 数据层只负责抓取、标准化、落库、审计
2. 业务层只对数据库工作
3. 查询接口不再临时抓数
4. 同步入口与业务入口严格分离

## 目标原则

### 一条核心原则

`功能 => 数据库`

不是：

- `功能 => 查不到就外部抓取`
- `功能 => 触发同步 => 再查询`
- `功能 => provider/fallback adapter`

### 目标分层

```text
Provider Layer
  -> Ingestion Layer
    -> MongoDB Read Models
      -> Business Service Layer
        -> Router/API Layer
```

### 各层职责

#### Provider Layer

只负责连接外部数据源：

- Tushare
- AKShare
- BaoStock
- YFinance
- Finnhub
- 新闻聚合器

不负责业务语义，不对 Router 暴露。

#### Ingestion Layer

只负责：

- 发起抓取
- 数据标准化
- 数据校验
- upsert 落库
- 记录 `sync_status` / `sync_runs` / `sync_metrics`
- 记录字段来源、批次和执行模式

不负责页面接口返回，不承担“查一下试试”的查询职责。

#### Read Model Layer

只负责数据库真源和业务查询视图，例如：

- `stock_basic_info`
- `stock_daily_quotes`
- `stock_financial_latest`
- `stock_news`

如果需要保留多源原始记录，则额外保留 raw 集合，但业务层不直接读取 raw 集合。

#### Business Service Layer

只负责：

- 查询
- 聚合
- 排序
- 衍生视图
- 业务规则

不允许直接调用 provider，不允许触发同步任务。

#### Router/API Layer

只负责：

- 参数解析
- 鉴权
- 调用业务服务
- 返回响应

不允许在 Router 中直接：

- import provider
- import fallback adapter
- import sync service 作为业务查询路径的一部分

## 非目标

- 本轮不追求一次性迁完所有历史代码
- 本轮不要求先删完所有旧服务再上线
- 本轮不要求所有市场同时达到同样成熟度
- 本轮不先重做前端交互

## 当前现状总评

### 已达标的部分

- A 股历史行情主链 — 单一主链 `historical_quotes_sync`，lineage/审计齐全
- A 股实时行情主链 — 纯 `stock_daily_quotes` 读取
- 新闻查询链路 — 纯 `stock_news` 读取，ingestion job 独立
- 所有业务查询 — 不再现场抓取、不再 force_refresh、不再 fallback 到 provider
- 旧多源同步路径 — 已加写保护门控
- 基于 `stock_daily_quotes` / `stock_basic_info` / `stock_news` 的单真源方向

### 已知边角料（不影响功能，不需要单独立项）

- **`stocks.py` `/fundamentals` 的 `source` 参数** — 残留的 `data_source` 语义，可选参数不影响功能
- **`data_adapter.py` 剩余 3 个方法** — 等旧多源同步彻底下线时自然消失
- **代码文件位置** — `tradingagents/dataflows/` 下部分代码在旧目录中但不影响运行

## 当前数据域梳理

### 1. A 股基础信息

#### 当前抓取/落库

- [app/services/data/sync/basics_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/sync/basics_sync_service.py)
- [app/services/data/sync/multi_source_basics_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/sync/multi_source_basics_sync_service.py)

#### 当前真源集合

- `stock_basic_info`

#### 当前读侧

- [app/services/data/stock/stock_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/stock/stock_data_service.py)
- [app/services/data/stock/unified_stock_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/stock/unified_stock_service.py)

#### 当前问题

- 同时存在单源同步和多源同步两套模式
- 数据源优先级逻辑仍部分泄漏到读侧
- 多源兼容语义与“单一业务真源”方向未完全统一

#### 目标状态

- 保留一个标准基础信息 ingestion job
- 业务层统一只读 `stock_basic_info`
- 数据源优先级只存在于 ingestion 侧

### 2. A 股历史行情与实时行情

#### 当前抓取/落库主链

- [app/worker/historical_quotes_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/historical_quotes_sync_service.py)
- [app/worker/daily_historical_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/daily_historical_sync_service.py)
- [app/worker/daily_basic_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/daily_basic_sync_service.py)
- [app/worker/daily_rtk_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/daily_rtk_sync_service.py)
- [app/main.py](/Users/khye/project/AI/TradingAgents-CN/app/main.py)

#### 当前真源集合

- `stock_daily_quotes`

#### 当前读侧

- [app/services/data/quotes/historical_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/quotes/historical_data_service.py)
- [app/services/data/quotes/realtime_quotes_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/quotes/realtime_quotes_service.py)
- [app/services/data/stock/stock_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/stock/stock_data_service.py)

#### 当前问题

- 主链已经基本独立，但部分业务查询仍保留 fallback
- `stocks.py` 仍有“MongoDB 无数据 -> 外部 API”语义
- 旧多源同步大文件仍存在，容易继续被误用
- 部分查询接口仍暴露 `data_source` 语义

#### 目标状态

- A 股行情相关业务统一只读 `stock_daily_quotes`
- `data_source` 从业务查询语义中退场，只保留 lineage / 审计语义
- 旧多源历史同步能力降级为 provider 工具或彻底退役

### 3. 财务数据

#### 当前抓取/落库

- [app/worker/financial_data_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/financial_data_sync_service.py)
- [app/services/data/financial/financial_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/financial/financial_data_service.py)

#### 当前集合

- `stock_financial_data`

#### 当前问题

- 查询和同步仍放在同一个业务域中
- 业务接口直接暴露同步能力
- 多源记录和业务查询视图没有明确分离

#### 目标状态

- 保留财务 raw 记录
- 新增业务视图集合，例如 `stock_financial_latest`
- 业务查询只读 `stock_financial_latest`
- 同步接口归到 admin / ingestion 路由

### 4. 新闻数据

#### 当前抓取/落库

- [app/worker/news_data_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/news_data_sync_service.py)
- [app/worker/akshare_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/akshare_sync_service.py)
- [app/services/data/news/news_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/news/news_data_service.py)

#### 当前集合

- `stock_news`

#### 当前问题

- 业务查询接口仍有“数据库无数据 -> 实时抓取 -> 回写数据库”
- Router 与业务服务直接调用同步服务甚至 provider
- 新闻是当前最明显的混层点

#### 目标状态

- 新闻抓取全部收敛到 ingestion task
- 查询接口只查 `stock_news`
- 若缺数据，只返回空结果与最后同步时间
- 单独提供后台补抓/运维同步入口

### 5. 港股 / 美股

#### 当前实现

- [app/worker/hk_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/hk_data_service.py)
- [app/worker/us_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/us_data_service.py)
- [app/worker/hk_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/hk_sync_service.py)
- [app/worker/us_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/us_sync_service.py)

#### 当前问题

- 主模式仍是按需抓取+缓存
- MongoDB 更像 cache，不像业务真源
- 查询服务本身直接依赖 provider
- 不符合“功能 => 数据库”的统一原则

#### 目标状态

需要先做架构决策：

1. 纳入统一数据平台，建立真正的 ingestion + read model
2. 暂时保留 cache-first，但明确标注为过渡架构

本项目最终理想状态应走方案 1。

## 当前混层模式清单

下面这些模式都要逐步消灭：

- `router -> provider`
- `router -> sync service` 用于业务查询补抓
- `service -> provider` 用于业务查询
- `service -> app adapter 旧兼容接口`
- 查询接口暴露 `force_refresh`
- 查询接口查不到就写库
- 查询接口和同步接口混放在一个业务语义下

## 目标目录结构

本次不要求第一阶段立刻搬目录，但目标结构应明确：

```text
app/
  data_ingestion/
    providers/
    pipelines/
    jobs/
    writers/
    status/
  data_access/
    repositories/
    read_models/
  domain/
    stock/
    quotes/
    financial/
    news/
    portfolio/
  api/
    query/
    admin_sync/
```

在未搬目录前，也要先遵守这个职责边界。

## 目标数据模型设计

### A 股

#### 基础信息

- `stock_basic_info`
  - 业务真源
- `stock_basic_info_raw`
  - 可选，保留多源原始记录

#### 行情

- `stock_daily_quotes`
  - 业务真源，单股单日单周期一条记录
- `stock_daily_quotes` 内保留 `lineage`
  - 字段组级来源追溯
- `sync_runs`
  - 执行审计

#### 财务

- `stock_financial_data_raw`
  - 原始多源记录
- `stock_financial_latest`
  - 业务查询视图

#### 新闻

- `stock_news_raw`
  - 原始抓取记录
- `stock_news`
  - 去重、标准化后的业务查询集合

### 港股 / 美股

建议与 A 股保持一致：

- `stock_basic_info_hk/us`
- `stock_daily_quotes_hk/us`
- `stock_financial_latest_hk/us`
- `stock_news_hk/us`

说明：

- 港股、美股与 A 股统一的是“真源模式”，不是“物理集合”
- 各市场继续保留独立集合，避免把字段结构不同的数据混放到同一个集合中

如需要保留原始多源记录，则对等增加 raw 集合。

### 数字货币

当前状态：

- 数字货币查询链路暂未纳入“先落库，再查库”的统一主链
- `quote` / `kline` 仍通过 Binance 接口直接查询
- 这属于当前阶段保留的已知例外，不应误判为已经完成数据层收口

后续目标：

- 为数字货币补齐独立的同步落库主链
- 建立对应的业务真源集合
- 再将查询链路切换为纯数据库读取

## 读写边界规则

### 写侧规则

- 只有 ingestion job 可以调用 provider
- 只有 ingestion job 可以写原始数据和业务真源
- 只有 ingestion job 可以写 `sync_status` / `sync_runs`

### 读侧规则

- 查询服务只查 MongoDB
- 业务服务禁止引用 provider
- 业务服务禁止触发同步任务

#### 查询缺数规则

缺数据时允许：

- 返回空结果
- 返回 `last_synced_at`
- 返回 `data_freshness`
- 返回"正在同步/尚未同步"的状态

缺数据时不允许：

- 现场抓数
- 自动补抓
- 自动回写
- 自动切换外部 API 临时兜底

## market_quotes 遗留依赖清单

**已全部清退。** `market_quotes` 集合不再有任何读写路径：

- ~~`app/worker/akshare_sync_service.py`~~ — 已删除 `sync_realtime_quotes` 等死代码，status check 改读 `stock_daily_quotes`
- ~~`app/worker/baostock_sync_service.py`~~ — 已删除 `sync_daily_quotes` 等死代码，metadata 写入已移除，status check 改读 `stock_daily_quotes`
- ~~`app/worker/tushare_sync_service.py`~~ — status check 已改读 `stock_daily_quotes`
- ~~`tradingagents/dataflows/cache/mongodb_cache_adapter.py`~~ — 已删除 `get_market_quotes()` 死代码
- ~~`tradingagents/dataflows/cache/app_adapter.py`~~ — `get_market_quote_dataframe()` 已改读 `stock_daily_quotes`
- ~~`tradingagents/dataflows/optimized_china_data.py`~~ — 已删除 `_get_real_financial_metrics()` 死代码
- ~~`tradingagents/utils/stock_validator.py`~~ — 已删除"同步实时行情"混层调用
- ~~`app/core/database.py`~~ — 已删除 `market_quotes` 索引创建
- ~~`scripts/mongo-init.js`~~ — 已删除 `market_quotes` 集合创建

结论：

- `market_quotes` 已完全清退，代码中不再有任何引用
- 当前 A 股行情统一读写 `stock_daily_quotes`
- 生产环境可在确认无外部依赖后 drop 该集合

## 分阶段重构计划

| 阶段 | 状态 | 说明 |
|------|------|------|
| 阶段 0：冻结边界 | ✅ | 设计文档定稿，新代码不再引入混层点 |
| 阶段 1：查询链路去 fallback | ✅ | 业务查询全链路纯数据库读取，force_refresh 已移除，外部 fallback 已清除 |
| 阶段 2：收口 ingestion 主链 | ✅ | 主链 `historical_quotes_sync` 已作为唯一生产写入口运行，lineage+data_sync_runs 已实现，旧多源同步路径已加门控 |
| 阶段 3：建立 read model | ➡️ 跳过 | 经审计当前财务数据查询端已无 provider fallback，`FinancialDataService` 已封装多源选择逻辑，`stock_financial_latest` 读模型的额外复杂度（双集合写入、7 个消费者迁移、F-Score 例外处理）与实际收益不匹配。详见下方说明。 |
| 阶段 4：目录与职责重组 | ➡️ 跳过 | 当前目录结构（`worker/`= ingestion、`services/data/`= 按 domain 分）已足够清晰，纯搬文件零功能收益。等下次动目录结构时顺带处理即可。 |
| 阶段 5：港股/美股统一化 | ➡️ 跳过 | 港股/美股当前未在生产中使用。当需要支持时，按阶段 1-2 已验证的模式直接建立 ingestion + read model 即可。 |

## 阶段 0：冻结边界 ✅

### 目标

先停止架构继续恶化。

### 动作

- 禁止新增查询路径中的 provider/fallback 调用
- 禁止新增 `force_refresh` 查询语义
- 禁止新增“查不到就同步”的接口设计

### 产出

- 本设计文档
- 代码审查边界规则

### 验收

- 新代码不再引入新的混层点

## 阶段 1：查询链路去 fallback ✅

### 目标

把业务层从”查库失败时直接抓外部源”改成”只查库”。

### 已完成的工作

- 已完成第一批收口：
  - `app/routers/data/news/news_data.py`
  - `app/routers/data/stock/stocks.py` 中的 A 股 K 线查询
  - `app/routers/data/stock/stocks.py` 中的 A 股新闻查询
- 已完成第二批收口：
  - `app/routers/data/stock/stocks.py` 中的港股/美股行情查询
  - `app/routers/data/stock/stocks.py` 中的港股/美股基础面查询
  - `app/routers/data/stock/stocks.py` 中的港股/美股 K 线查询
  - `app/routers/data/stock/stocks.py` 中的港股/美股新闻查询
- 已完成第三批收口：
  - `tradingagents/dataflows/optimized_china_data.py`：移除 `force_refresh` 参数、移除外部 provider fallback 路径（`get_kline_unified`、`_try_get_old_cache`、`_generate_fallback_data`、`_generate_fallback_fundamentals`）
  - `app/services/data/adapter/data_adapter.py`：移除 3 个零调用方方法（`get_realtime_quotes_unified`、`get_kline_unified`、`get_news_unified`）
  - `app/routers/data/stock/stocks.py`：标注定量货币 Binance 直连为已知例外（待阶段 5 统一化）
  - `app/routers/data/stock/industry.py`：标注查询/同步混层架构问题（待阶段 4 目录重组）
- 目前所有查询入口已改为纯数据库读取，并补充了数据库状态字段：
  - `query_mode`
  - `has_data`
  - `latest_db_publish_time` / `latest_db_updated_at`
  - `latest_available_trade_date`

### 已知的阶段 1 例外

- **加密货币**：`stocks.py` 中 CRYPTO 分支仍直接调用 Binance API，已标明 TODO(阶段5)，属已知例外
- **行业查询**：`industry.py` 查询接口依赖 `IndustrySyncService`，已标明 TODO(阶段4)，内部查询方法已纯读 MongoDB
- **ingestion 侧 `force_refresh`**：`hk_data_service.py` 和 `us_data_service.py` 中的 `force_refresh` 是运维语义，不在阶段 1 收靶范围

### 重点改造对象

- [app/routers/data/stock/stocks.py](/Users/khye/project/AI/TradingAgents-CN/app/routers/data/stock/stocks.py)
- [app/routers/data/news/news_data.py](/Users/khye/project/AI/TradingAgents-CN/app/routers/data/news/news_data.py)
- [app/services/data/adapter/data_adapter.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/adapter/data_adapter.py)
- [app/services/data/quotes/quotes_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/quotes/quotes_service.py)

### 动作

- 删除查询路径中的 fallback adapter 调用
- 删除查询路径中的 sync service 调用
- 删除或收紧 `force_refresh`
- 接口返回补充 `last_synced_at` / `data_source_status`
- 将同步侧 `data_adapter` 的旧命名收口为更符合实际行为的名称

### 风险

- 某些页面会从“有临时数据”变为“显式无数据”

### 验收

- 业务查询代码中不再直接 import provider / sync service / app adapter 旧 fallback 语义
- 同步主链的调用名不再暗示“查询时 fallback 抓取”

## 阶段 2：收口 ingestion 主链 ✅

> 本阶段的 A 股历史行情部分已由 [2026-05-20 单一主链与来源追溯设计](/Users/khye/project/AI/TradingAgents-CN/docs/refactors/2026-05-20-historical-single-writer-traceability/README.md) 详细设计，以下为合并后的完整内容。

### 目标

把所有抓取行为统一收敛到数据层任务，实现：

1. 每个数据域只保留一条生产主链
2. 每个字段组都能追溯到明确的来源、接口、执行批次和更新时间
3. 每次同步执行都能追溯批次

### 当前状态

阶段 2 实际工作已全部完成：

1. **A 股历史行情主链已收口** — `historical_quotes_sync` 为唯一生产主链，内部串行执行 `daily + daily_basic + adjusted` 阶段。支持 `incremental`、`backfill_range`、`full_refresh_all`、`full_refresh_symbol` 四种模式。
2. **来源追溯（lineage）已实现** — `historical_quotes_sync_service` 在每种模式执行后都会盖章写入 `lineage.price.*`、`lineage.metrics.*`、`lineage.adjusted.*`、`writer_job`、`last_run_id`。
3. **执行审计（data_sync_runs）已实现** — `_record_run_audit()` 记录每次执行的完整审计信息，`get_run_audit()` 支持查询。
4. **旧多源同步路径已加写保护门控** — `tushare_sync_service`、`akshare_sync_service`、`baostock_sync_service` 的 `sync_historical_data()` 已添加 early return 和警告日志，不再实际写入 `stock_daily_quotes`。
5. **`get_latest_date()` 签名不一致 bug 已修复** — 3 个遗留调用方已移除多余的 `data_source` 参数。
6. **查询侧 `data_source` 语义已干净** — `HistoricalDataService` 的查询方法已不接受 `data_source` 过滤参数，当前代码无实际使用。
7. **复权数据已实现** — 使用 `api.adj_factor()` 获取复权因子，K 线接口通过公式实时计算复权价格。作为主链第三个阶段统一调度（17:30 / 03:30）。详见 `docs/refactors/2026-05-19-stock-daily-quotes-adjusted-prices/README.md`。

> 注：文档原计划的 Phase 1-2 工作（主链收口、lineage、data_sync_runs）在审计时发现已全部在代码中实现，无需额外开发。实际完成的工作主要是旧路径加门控、修复 bug、清理残余引用。

### 已知待后续阶段处理

- 新闻：已有标准 ingestion job（`news_sync`），查询端已纯 DB 读取（阶段 1 完成时已确认干净）
- 财务：`stock_financial_latest` 读模型尚未建立（属阶段 3 范围）
- `data_adapter` 命名收口：零调用方方法已清理，剩余方法待阶段 4 目录重组时一并处理

### A 股历史行情：单一主链设计

#### 一条生产主链

历史行情生产写入只保留一个任务标识：`historical_quotes_sync`。内部按阶段顺序执行：

1. `daily` 阶段 — 价格字段组
2. `daily_basic` 阶段 — 指标字段组
3. `adjusted` 阶段 — 复权因子（通过 `api.adj_factor()` 批量获取，K 线查询时实时计算复权价格）

#### 多种执行模式，但同一条链

不再把"最新同步 / 日期回补 / 单股刷新 / 全覆盖刷新"视为不同写入口，而是同一主链的不同模式：

- `incremental`
- `backfill_range`
- `full_refresh_all`
- `full_refresh_symbol`

#### 旧数据源任务的定位

旧的 `tushare_historical_sync`、`akshare_historical_sync`、`baostock_historical_sync` 不再作为生产真源写入口，只允许：

1. 完全下线
2. 留作诊断/校验工具，但不得写 `stock_daily_quotes`

### 来源追溯模型（lineage）

#### 设计原则

来源追溯不应只用一个顶层 `data_source` 表示整条记录，而应按字段组记录。

#### 推荐结构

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

#### 为什么用字段组而不是逐字段记录

因为当前系统已天然按字段组拆职责：`daily` 负责价格、`daily_basic` 负责估值/市值、`adj_factor` 负责复权因子。按字段组记录已足够支撑审计，复杂度明显低于逐字段 provenance。

### 执行审计模型（data_sync_runs）

#### 新增批次审计集合

建议新增 `data_sync_runs`，用于记录每次主链执行的完整审计信息。

#### 推荐结构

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
    },
    {
      "name": "adjusted",
      "interface": "adj_factor",
      "source": "tushare",
      "status": "completed",
      "updated_fields": ["adj_factor", "adj_updated_at"],
      "success_count": 5210,
      "failed_count": 21,
      "started_at": "2026-05-20T17:34:13Z",
      "finished_at": "2026-05-20T17:36:40Z"
    }
  ],
  "errors": []
}
```

#### 作用

- 定位某天异常数据是哪个批次写入
- 回放某次回补到底跑了哪些日期
- 分析某阶段是否经常失败
- 解释一条记录的 `run_id` 到底对应了什么上下文

#### `sync_status` 的定位

`sync_status` 继续保留，但只承担"最近状态快照"的职责，不再承担完整执行历史仓库角色。

### 写入稳定性规则

1. **只能局部更新自己负责的字段**：`daily` 只写价格字段组和 `lineage.price`，`daily_basic` 只写指标字段组和 `lineage.metrics`
2. **禁止空值覆盖**：接口没有返回值或返回无效值时，不写空值、不删除旧值、不改变对应字段组的 `updated_at`
3. **缺失基础日线时，`daily_basic` 不主动补造壳记录**：历史日线真源应先由 `daily` 建立骨架
4. **状态记录必须与业务主链一致**：`sync_status`、`data_sync_runs`、`stock_daily_quotes.lineage.*.run_id` 三者之间必须可互相跳转验证

### 读侧规则

#### 业务接口

继续统一读取 `stock_daily_quotes`，不再临时请求外部历史接口。

#### 查询语义收口

`HistoricalDataService` 中以下语义应逐步退役：

- `data_source` 过滤
- 按 `data_source` 求最新日期
- 按 `data_source` 做业务查询统计

替代方式：

- 按 `lineage.price.source`、`lineage.metrics.source` 做调试查询
- 或按 `run_id`、`writer_job` 做审计查询

#### 管理/调试接口

可额外暴露 `lineage`、`last_run_id`、`writer_job`、某个 `run_id` 对应的 `data_sync_runs` 详情。

### 分阶段执行

#### Phase 0：设计冻结 ✅

- 明确 `stock_daily_quotes` 是唯一业务真源
- 明确历史生产写入只保留 `historical_quotes_sync`
- 明确 `lineage` 和 `data_sync_runs` 设计

#### Phase 1：主链收口 🔄

- 把 `historical_quotes_sync` 扩为内部串行执行 `daily + daily_basic`
- 保留现有手动入口，但都转成调用同一主链不同模式
- 停用旧独立历史调度任务

#### Phase 2：来源可追溯

- 为 `daily` 写入增加 `lineage.price`
- 为 `daily_basic` 写入增加 `lineage.metrics`
- 新增 `data_sync_runs`
- 改写 `sync_status` 口径

#### Phase 3：读侧语义收口

- 清理 `HistoricalDataService` 的 `data_source` 业务过滤能力
- 管理端改为展示 `lineage` / `run_id`

#### Phase 4：工具链隔离

- 旧多数据源历史同步服务迁移到对账工具域
- 若无实际用途，直接下线

### 涉及模块

#### 需要改造

- `app/main.py` — 历史任务注册需要收口
- `app/worker/daily_historical_sync_service.py` — 需要成为主链的价格阶段
- `app/worker/daily_basic_sync_service.py` — 需要成为主链的指标阶段
- `app/services/data/quotes/historical_data_service.py` — 查询语义需要从"按数据源过滤"转向"按真源+lineage 查询"
- `app/routers/data/quotes/historical_data.py` — 接口文案和参数需要同步收口
- `app/routers/data/sync/stock_sync.py` — 手动历史同步接口需要改为主链模式触发

#### 可保留但需降级定位

- `tushare_sync_service` 历史写入逻辑
- `akshare_sync_service` 历史写入逻辑
- `baostock_sync_service` 历史写入逻辑
- `multi_period_sync_service`

这些模块若继续存在，应明确标为工具链/校验链/对账链，而不是生产真源写链。

### 其他数据域收口

#### 新闻

- 建立标准定时/手动补抓 job
- 同步入口统一收口

#### 财务

- 同步入口统一收口
- 旧多源同步服务只保留 provider 适配和 ingestion 能力

#### data_adapter

- 继续保持薄包装，避免演化为新框架层

### 验收

- 生产环境只有一个历史主链任务会写 `stock_daily_quotes`
- 任一历史记录都能看到价格字段组与指标字段组的来源信息
- 给定任一异常记录，都能通过 `run_id` 找到对应同步批次
- 给定任一同步批次，都能解释其影响范围、阶段结果、错误情况
- 历史业务接口不再依赖外部源即时取数
- 历史查询接口不再用模糊的顶层 `data_source` 语义冒充多版本历史仓库
- 所有抓取都有明确 job 名、run_id、status 记录

## 阶段 3：建立 read model ➡️ 跳过

### 目标（原始）

让业务层读取稳定的业务视图，而不是读取混杂的原始集合。

### 审计结论

**不做。** 2026-05-21 审计后判断当前阶段 3 的核心诉求（财务 `stock_financial_latest` 读模型）属于过度设计。

#### 审计依据

当前财务数据的实际状况：
- 查询端已经没有 provider fallback（阶段 1 已清理）
- `FinancialDataService` 已经封装了多源选择逻辑，业务层不需要感知数据源差异
- `data_source` 参数在业务查询中已经是可选的（默认”取最新”）
- 没有因缺少 serving 集合而出现的 bug 或功能缺失

需要解决的实际问题是理论性的（”未来新增 provider 时业务层可能需要感知”），而实现的复杂度不低：
- 需要在 `financial_data_sync_service` 中新增双集合写入或物化逻辑
- 需要迁移 7 个消费者（`stocks.py`、`dimension_builders.py` F-Score、`mongodb_cache_adapter.py`、`optimized_china_data.py`、`unified_stock_service.py`、`stock_sync.py`、`baostock_sync_service.py`）
- F-Score 需要两期历史数据对比，无法使用”仅最新一条”的读模型
- 维持两个集合（raw + serving）的同步成本与被解决的问题不匹配

#### 当真正需要时的触发条件

- `FinancialDataService` 的多源选择逻辑出现 bug 或不够用
- 新增 provider 导致业务查询需要感知数据源差异
- 单集合查询性能成为瓶颈

#### 更务实的替代方案

不在存储层加集合，而是在 `FinancialDataService` 内部把”最优记录选择”逻辑显式化（目前走的是隐式 `sort=[(report_period, -1)]` 排序），同时把 `/fundamentals` 中残留的 `data_source` 可选参数择机去掉。

## 阶段 4：目录与职责重组 ➡️ 跳过

### 目标（原始）

把代码结构与架构边界对齐。

### 审计结论

**不做。** 2026-05-21 审计后判断纯目录搬移属于纯操作层面的整理，没有功能收益。

#### 审计依据

当前目录结构已经足够清晰：
- `app/worker/` — ingestion 任务，命名清晰
- `app/services/data/` — 按 domain（stock、quotes、financial、news）组织
- `app/routers/data/` — 按 domain 组织，与 services 对应
- `app/services/data/adapter/` — 过渡层，已清理大部分死代码

剩下的问题不需要单独立项解决：
- `app/services/data/adapter/` 中剩余 3 个有调用方的方法 — 等旧多源同步彻底下线时自然消失
- `import tradingagents.dataflows` 散落在 ingestion 侧的引用（`worker/`）是合法的，留在业务侧的少数引用已在阶段 1/2 中清理

#### 当真正需要时的触发条件

- 业务逻辑层增长到需要独立仓储层（repository pattern）
- 团队规模扩大，目录结构成为协作瓶颈
- ingestion 任务超过 30+ 个，平铺模式难以导航

#### 可行的精简操作

如果将来决定做，不做文档中的全量搬移，而是只做两个最小操作：
1. `app/services/data/adapter/data_adapter.py` 在最后调用方消失后直接删除
2. `app/worker/` 中规模超过单文件的任务拆成子目录

## 阶段 5：港股 / 美股统一化 ➡️ 跳过

### 目标（原始）

把港股 / 美股从”按需缓存模式”迁移到统一数据平台。

### 审计结论

**不做。** 港股 / 美股当前未在生产中使用。当需要支持时，按阶段 1-2 已验证的模式直接建立 ingestion + read model 即可，无需提前设计。

#### 当真正需要时的触发条件

- 港股/美股数据被纳入产品的正式数据范围
- 需要稳定的定时同步而非按需抓取
- 需要与 A 股一致的审计和线路追溯能力

#### 实施时可直接复用的模式

阶段 1-2 已为全市场统一化验证了可行模式：
1. 建立单独的 ingestion job（参照 `historical_quotes_sync` 模式）
2. 建立独立的业务真源集合（如 `stock_daily_quotes_hk` / `stock_daily_quotes_us`）
3. 查询切为纯数据库读取
4. 来源追溯按字段组记录 lineag

## 当前剩余工作

重构的核心目标（功能 => 数据库）已经达到。当前剩余的都是边角料，不需要单独立项：

1. **`stocks.py` `/fundamentals` 的 `source` 参数** — 仍暴露了 `data_source` 语义到业务查询接口，但参数可选且不影响功能
2. **`data_adapter.py` 剩余 3 个方法** — `get_stock_list_unified`、`get_daily_basic_unified`、`find_latest_trade_date_unified` 仍有调用方，等旧多源同步彻底下线时自然消失
3. **文件位置层面的历史遗留** — `tradingagents/dataflows/` 下的部分代码属于 ingestion 或读模型层，但物理位置在旧 provider 目录中。不影响功能，属于代码审美问题

## `data_adapter` 专项迁移说明

### 当前判断

- [app/services/data/adapter/data_adapter.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/adapter/data_adapter.py) 已收口为 `*_unified` 命名。
- 但它当前多数方法的真实行为，已经是调用 unified dataflows，而不是自己逐个源做显式降级重试。
- 因此这里的首要问题是“命名误导”，不是“功能缺一个新抽象层”。

### 调用方迁移顺序

1. 先改 [app/services/data/sync/multi_source_basics_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/sync/multi_source_basics_sync_service.py)
2. 再检查是否还有别的同步链路引用旧方法名
3. 最后再决定是否保留兼容别名

### 本轮改造边界

- 只改适配层里最误导人的命名与调用方引用
- 不改 unified dataflows 的底层实现
- 不改变同步输出结构
- 不把这一轮扩展到港美股数据 worker
- 不为 `data_adapter` 再新增一层抽象概念

## 影响范围

### 高影响

- [app/routers/data/stock/stocks.py](/Users/khye/project/AI/TradingAgents-CN/app/routers/data/stock/stocks.py)
- [app/routers/data/news/news_data.py](/Users/khye/project/AI/TradingAgents-CN/app/routers/data/news/news_data.py)
- [app/services/data/adapter/data_adapter.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/adapter/data_adapter.py)

### 中影响

- [app/routers/data/financial/financial_data.py](/Users/khye/project/AI/TradingAgents-CN/app/routers/data/financial/financial_data.py)
- [app/services/data/financial/financial_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/financial/financial_data_service.py)
- [app/services/data/news/news_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/news/news_data_service.py)
- [app/services/data/stock/stock_data_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/data/stock/stock_data_service.py)

### 低影响但需要持续清理

- [app/worker/tushare_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/tushare_sync_service.py)
- [app/worker/akshare_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/akshare_sync_service.py)
- [app/worker/baostock_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/baostock_sync_service.py)
- [app/worker/hk_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/hk_sync_service.py)
- [app/worker/us_sync_service.py](/Users/khye/project/AI/TradingAgents-CN/app/worker/us_sync_service.py)

## 每阶段完成定义

#### 阶段 1 完成定义

- 所有业务查询链路不再现场抓取

#### 阶段 2 完成定义

- 所有外部抓取都有统一任务入口和执行状态

#### 阶段 3 完成定义

> ❌ 已跳过。详见阶段 3 审计结论。如果将来需要，触发条件为：多源财务数据实际造成业务查询困扰。

#### 阶段 4 完成定义

> ❌ 已跳过。详见阶段 4 审计结论。如果将来需要，仅做两个最小操作：删除空了的 `data_adapter.py`、`worker/` 中单文件过大的拆子目录。

#### 阶段 5 完成定义

> ❌ 已跳过。港股/美股未在生产使用。当需要支持时，参照阶段 1-2 的模式直接建立 ingestion + read model。

## 下一步执行建议

### 结论

重构核心目标（功能 => 数据库）已全部达成。阶段 3-5 经审计后判定为过度设计或暂无必要，已跳过。

无需进一步的主动重构工作。后续边角料在碰到时顺手清理即可。

### 已知边角料（不影响功能，不需要单独立项）

- **`stocks.py` `/fundamentals` 的 `source` 参数** — 残留的 `data_source` 语义，可选参数不影响功能
- **`data_adapter.py` 剩余 3 个方法** — 等旧多源同步彻底下线时自然消失
