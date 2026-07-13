# 工程文档中心

本目录承接原 `.kiro/steering/` 的有效内容，作为当前仓库唯一维护的工程规范与验证文档入口。

## 目录

### 导航索引

- [indexes/README.md](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/indexes/README.md): 索引总览
- [能力地图](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/indexes/capability-map.md): 按需求类型找文档
- [模块索引](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/indexes/module-index.md): 按代码目录找文档
- [工作流索引](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/indexes/workflow-index.md): 按任务类型找开发顺序
- [场景索引](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/indexes/scenario-index.md): 按验证场景找回归文档

### 开发规范

- [guides/README.md](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/README.md): 规范总览
- [项目开发规范](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/project-guidelines.md)
- [开发工作流](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/development-workflow.md)
- [后端开发指南](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/backend-guidelines.md)
- [前端开发指南](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/frontend-guidelines.md)
- [数据层架构与同步策略](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/data-layer-architecture.md)
- [热点推送指南](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/hot-spot-guide.md)
- [技术分析设计原则](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/technical-analysis-principles.md)
- [动态菜单系统](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/guides/dynamic-menu-system.md)

### 验证与回归

- [harness/README.md](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/harness/README.md): 验证体系总览
- [热点分析 Harness](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/harness/hot-spot.md)
- [多智能体分析 Harness](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/harness/analysis.md)
- [数据同步 Harness](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/harness/data-sync.md)
- [前端 Contract Harness](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/harness/frontend-contract.md)
- [多智能体一致性专题](/Users/khye/project/AI/TradingAgents-CN/docs/engineering/harness/analysis-consistency.md)

## 维护原则

- `docs/engineering/` 是原 `steering` 内容的唯一维护位置。
- 与当前实现强相关的专题规则，优先写到这里；改造过程和背景留在 `docs/refactors/`。
- 已废弃方案不再迁入，只在必要时在对应文档里简短说明“已废弃”。
