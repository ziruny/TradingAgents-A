# 智能投研字段统一映射方案

## 背景

`智能投研` 页面在“任务列表展示”“历史报告查看”“重新登录后恢复历史任务”这几条链路上，当前并没有严格依赖一套固定字段。

同一份任务数据在不同阶段可能出现以下命名：

- `symbol`
- `stock_code`
- `stock_symbol`
- `result.stock_code`
- `result.stock_symbol`
- `stock_name`
- `result.stock_name`

这导致前端和接口层不得不做多重兜底读取。短期内虽然能兼容历史数据，但长期会带来以下问题：

- 重新登录后，历史任务标题可能丢失股票名称或代码
- 报告详情页可能读到“瘦任务对象”，导致摘要、报告内容或决策字段不完整
- 前端需要持续维护越来越长的 fallback 链
- 后端每新增一条保存链路，都可能再次引入不一致字段

## 目标

本轮不追求全站分析系统一次性统一，只处理 `智能投研` 页面使用的接口与展示层。

目标是把 `智能投研` 收敛成一套稳定的“标准字段映射层”：

- 后端内部可以继续兼容历史字段
- 但 `智能投研` 对前端暴露的字段必须统一
- 前端只消费标准字段，不继续扩展兜底链

## 范围

本轮仅覆盖 `智能投研` 相关链路：

- 任务创建后的任务列表展示
- 历史任务抽屉展示
- 查看历史报告详情
- 重新登录后的历史任务恢复

本轮不处理：

- 旧版分析页面的字段命名统一
- 全站 `analysis_tasks` 文档结构迁移
- `analysis_memory_service` 等所有依赖 `stock_symbol` 的内部服务重构

## 当前问题分析

### 1. 任务元数据没有形成单一事实来源

任务创建时，`simple_analysis_service` 已经能拿到固定值：

- `stock_code`
- `stock_name`
- `analysis_type`

但这些字段在后续持久化过程中没有被当作唯一标准持续沿用。

### 2. 结果持久化继续写入别名字段

结果保存时仍然会继续写：

- `stock_symbol`
- `stock_code`

同时分析内容又被放进 `result` 子对象，导致前端不得不同时读取：

- 顶层任务文档
- `result`

### 3. 智能投研列表接口在读历史任务时做了多层回填

`list_user_tasks` 当前会从以下位置拼股票代码：

- `doc.symbol`
- `doc.stock_code`
- `doc.stock_symbol`
- `params.symbol`
- `params.stock_code`
- `result.stock_code`
- `result.stock_symbol`

股票名称则会从：

- `doc.stock_name`
- `result.stock_name`

中回填。

这说明 `智能投研` 现在已经在“接口层兼容历史不一致”，但还没有形成明确的标准输出约束。

### 4. 报告详情接口仍然在做结构猜测

`GET /api/analysis/tasks/{task_id}/result` 当前会同时尝试从：

- 内存任务结果
- Mongo 顶层任务文档
- Mongo `result` 子对象
- 文件系统 `reports` 目录

去拼出一个完整结果。

这条链本身可以继续保留，但最终返回给 `智能投研` 前端的结果必须固定。

## 智能投研标准字段

本轮为 `智能投研` 定义一套标准返回结构。

### 任务列表标准字段

任务列表项至少应稳定返回：

- `task_id`
- `stock_code`
- `stock_name`
- `analysis_type`
- `status`
- `progress`
- `message`
- `current_step`
- `created_at`
- `started_at`
- `completed_at`
- `result_data`

其中：

- `stock_code` 是前端唯一使用的股票代码字段
- `stock_name` 是前端唯一使用的股票名称字段
- `analysis_type` 只允许：
  - `multi_agent`
  - `technical`
  - `sentiment`

### 报告详情标准字段

报告详情接口至少应稳定返回：

- `analysis_id`
- `task_id`
- `stock_code`
- `stock_name`
- `analysis_type`
- `analysis_date`
- `summary`
- `recommendation`
- `confidence_score`
- `risk_level`
- `key_points`
- `reports`
- `decision`
- `detailed_analysis`
- `state`
- `created_at`
- `completed_at`
- `updated_at`
- `memory`

### 字段职责划分

建议明确这条边界：

#### 顶层任务文档负责

- 任务元数据
- 展示身份信息
- 时间信息
- 状态信息

即：

- `task_id`
- `stock_code`
- `stock_name`
- `analysis_type`
- `status`
- `created_at`
- `started_at`
- `completed_at`

#### `result` 子对象负责

- 分析内容
- 报告内容
- 决策内容

即：

- `summary`
- `reports`
- `decision`
- `detailed_analysis`
- `recommendation`

## 局部统一策略

本轮采用“智能投研局部统一”策略，而不是全站重构。

### 原则

1. 后端内部允许继续兼容历史字段
2. 智能投研接口层负责统一映射
3. 智能投研前端只消费标准字段
4. 不再在前端继续扩展新的 fallback 来源

### 为什么这样做

这样做的收益最大、风险最小：

- 不需要一次性清理所有历史分析页面
- 不会误伤旧接口调用方
- 能先解决智能投研当前最明显的问题
- 后续如果要全站统一，可以把这套映射下沉成公共规范

## 计划改动点

### 1. 后端：任务列表标准化

文件：

- [app/services/analysis/simple_analysis_service.py](/Users/khye/project/AI/TradingAgents-CN/app/services/analysis/simple_analysis_service.py)

计划：

- 增加一个 `智能投研任务标准化` 的内部映射函数
- `list_user_tasks` 输出统一字段
- 对历史任务仍然允许从旧字段回填
- 但最终输出时只保留标准字段给前端

### 2. 后端：报告详情标准化

文件：

- [app/routers/analysis/task_management.py](/Users/khye/project/AI/TradingAgents-CN/app/routers/analysis/task_management.py)

计划：

- 保留现有“内存/Mongo/文件系统”多来源装配能力
- 在返回前统一收敛成标准响应结构
- 对 `stock_code`、`stock_name`、`analysis_type` 做明确优先级约束

### 3. 前端：只消费标准字段

文件：

- [frontend/src/views/ResearchAssistant/index.vue](/Users/khye/project/AI/TradingAgents-CN/frontend/src/views/ResearchAssistant/index.vue)
- [frontend/src/views/ResearchAssistant/ReportViewer.vue](/Users/khye/project/AI/TradingAgents-CN/frontend/src/views/ResearchAssistant/ReportViewer.vue)

计划：

- `loadTasks()` 不再继续扩展多层 fallback，只保留对标准字段的轻量防守
- `viewResult()` 只使用后端标准返回结构
- `ReportViewer` 只认：
  - `stock_code`
  - `stock_name`
  - `analysis_type`
  - `reports`
  - `decision`
  - `detailed_analysis`

## 对历史数据的处理策略

本轮不强制跑 Mongo 全量迁移。

做法是：

- 历史任务继续由后端接口层兼容旧字段
- 但兼容只发生在后端
- 前端不再承担历史字段猜测职责

后续如果确认需要长期维护历史报告体验，再补一轮 `analysis_tasks` 回填脚本：

- 从 `symbol / stock_symbol / result.stock_code` 回填顶层 `stock_code`
- 从 `result.stock_name` 回填顶层 `stock_name`
- 从现有特征推导 `analysis_type`

## 通知链路约束

本轮补充一条重要约束：分析完成通知、结果摘要、任务完成态消息都属于“字段标准化链路”的一部分，不能再直接读取废弃字段。

约束如下：

- `SingleAnalysisRequest` 入口字段以 `symbol` 为准
- `stock_code` 仅作兼容旧请求使用，不允许在完成态写入链路中直接读取 `request.stock_code`
- 后端在创建通知、写入分析结果、拼装完成态摘要时，统一通过 `request.get_symbol()` 获取代码
- 通知标题优先使用 `stock_name + stock_code`，至少保证 `stock_code` 不为 `None`

本次线上问题的直接表现是：

- 前端以 `symbol=688256` 发起分析
- 后端通知标题仍使用 `request.stock_code`
- 由于该字段为空，消息中心出现 `None 分析完成`

这类问题说明：

- “前端只认标准字段” 还不够
- “后端完成态写入链路” 也必须遵守同一套标准字段规则

## 风险评估

### 低风险

- 智能投研前端展示层
- 任务抽屉标题显示
- 报告页头部股票名称与代码显示

### 中风险

- 历史任务详情接口的字段标准化
- 内存任务与 Mongo 任务合并时的字段优先级

### 暂不触碰的高耦合区域

- `analysis_memory_service` 内部基于 `stock_symbol` 的检索逻辑
- 旧版 `analysis_service` 的历史兼容字段
- 全站导出、分享、非智能投研页面的报告读取逻辑

## 实施顺序

建议按以下顺序落地：

1. 后端为智能投研任务列表输出标准字段
2. 后端为智能投研结果详情输出标准字段
3. 前端去掉对非标准字段的依赖
4. 重新验证：
   - 新任务创建后立即查看
   - 刷新页面后查看
   - 退出登录再登录后查看
   - 历史任务查看
   - 分析完成后消息中心标题正确显示股票名称和代码

## 验收标准

满足以下条件视为本轮完成：

1. `智能投研` 任务抽屉始终显示股票名称和代码
2. 重新登录后历史任务不会丢股票名称和代码
3. 查看历史报告时，标题、摘要、建议、报告正文稳定可见
4. 前端不再新增对 `symbol / stock_symbol / result.stock_code` 的读取依赖
5. 智能投研页面后续新增功能默认只依赖标准字段
6. 消息中心中的“分析完成”通知不再出现 `None 分析完成`

## 结论

本轮最合适的策略不是“全站一次性统一命名”，而是：

- 先把 `智能投研` 做成一条稳定的标准化消费链
- 让后端承担历史兼容
- 让前端只消费统一字段

这样可以在不扩大风险面的前提下，先把当前最影响使用体验的部分稳定下来。
