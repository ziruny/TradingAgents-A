# 后端开发指南

## 核心原则

- 后端逻辑先查现有服务入口，不要跳过统一封装直接拼实现。
- 不新增重复字段，不制造第二真源。
- 涉及模型调用时，统一走已有的配置与创建入口。

## 服务与路由

- `app/services/` 负责业务逻辑，路由层只做参数接收和返回包装。
- 配置相关优先通过统一配置服务入口访问，不要直接散落查库。

## 集合与关键字段

| 集合 | 关键查询字段 | 说明 |
|------|-------------|------|
| `stock_basic_info` | `code` | 静态基础信息 |
| `stock_daily_quotes` | `symbol` | 日线行情与每日指标统一落库 |
| `recommendations` | `stock_code` | 技术分析结果 |
| `datasource_groupings` | `data_source_type`, `priority` | 数据源优先级 |
| `system_configs` | `is_active`, `version` | 系统配置 |

## 数据源使用规范

- 业务代码优先使用数据源管理器，不要直接调用具体 Provider。
- 只有 Provider 内部、管理器内部或明确的初始化脚本，才允许直接触达底层数据源。

## LLM 配置规范

- 所有模块必须使用统一的 LLM 创建流程。
- `deepseek` 前缀模型需要考虑其 thinking / reasoning 的兼容行为。
- 不同接口类型要和 Provider 配置保持一致，尤其是 OpenAI / Anthropic 兼容层。

## 时区规范

- 数据库存储统一使用 naive UTC。
- 定时任务调度按系统配置时区执行。
- API 返回前再做时区转换。
- 不要混用字符串时间、aware datetime、naive datetime 做排序或比较。

## 改后端前至少确认

- 字段名、集合名、索引名是否与现存代码一致
- 是否会影响定时任务或线程池逻辑
- 是否需要同步更新 API 返回结构和前端 contract
