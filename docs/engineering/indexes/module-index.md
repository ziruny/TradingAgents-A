# 模块索引

## 后端

- `app/routers/`：API 路由层
- `app/services/`：业务服务层
- `app/models/`、`app/schemas/`：模型与请求响应结构
- 对应文档：[后端开发指南](../guides/backend-guidelines.md)

## 前端

- `frontend/src/views/`：页面
- `frontend/src/views/ResearchAssistant/components/`：智能投研页面组件
- `frontend/src/components/`：全局组件
- `frontend/src/composables/`：复用逻辑
- `frontend/src/api/`：接口调用
- `frontend/src/types/`：类型定义
- 对应文档：[前端开发指南](../guides/frontend-guidelines.md)

## 智能体与分析

- `tradingagents/agents/`：智能体实现
- `tradingagents/graph/`：图编排与节点连接
- `tradingagents/dataflows/`：数据流与 Provider
- `tradingagents/technical_analysis/`：技术分析能力
- 对应文档：
  - [热点推送指南](../guides/hot-spot-guide.md)
  - [技术分析设计原则](../guides/technical-analysis-principles.md)

## 数据同步

- `app/services/data/`、`app/worker/`
- `scripts/`
- 对应文档：
  - [数据层架构与同步策略](../guides/data-layer-architecture.md)
  - [数据同步 Harness](../harness/data-sync.md)

## 验证与回归

- 文档入口：[Harness 总览](../harness/README.md)
- 场景索引：[场景索引](scenario-index.md)
