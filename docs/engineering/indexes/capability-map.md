# 能力地图

## 核心能力

| 能力 | 说明 | 入口文档 |
|------|------|----------|
| 项目开发规范 | 通用开发约束、文档维护、清理边界 | [项目开发规范](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/project-guidelines.md) |
| 开发工作流 | 改动前检查、影响面搜索、验证闭环 | [开发工作流](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/development-workflow.md) |
| 后端开发 | 服务层、路由层、LLM 配置、时区、集合规范 | [后端开发指南](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/backend-guidelines.md) |
| 前端开发 | 页面状态、主题适配、接口约束、图表约束 | [前端开发指南](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/frontend-guidelines.md) |
| 数据层与同步 | `stock_daily_quotes` 真源、同步拆分、字段更新规则 | [数据层架构与同步策略](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/data-layer-architecture.md) |
| 热点推送 | 新闻抓取、舆情分析、行业映射、技术分析拼装 | [热点推送指南](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/hot-spot-guide.md) |
| 技术分析 | 指标计算、支撑阻力、趋势与信号解释 | [技术分析设计原则](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/technical-analysis-principles.md) |
| 菜单系统 | 后端动态菜单、排序与前端渲染链路 | [动态菜单系统](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/dynamic-menu-system.md) |
| 验证与回归 | Smoke、Contract、Regression、Evaluation 场景 | [Harness 总览](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/harness/README.md) |

## 快速路由

- 改接口或字段：先看开发工作流，再看后端 / 前端 / 数据层文档。
- 改智能投研分析：先看多智能体当前实现和前后端 contract。
- 改热点推送：先看热点推送指南，再看热点 Harness。
- 改行情同步：先看数据层架构，再看数据同步 Harness。
- 改技术指标：先看技术分析设计原则，再看数据口径相关 refactor 文档。
