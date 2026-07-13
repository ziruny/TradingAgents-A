# 智能投研权限收口说明

日期：2026-05-13

## 1. 背景

`智能投研` 页面已经在前端路由和菜单层使用 `app.research.access` 控制访问，但后端实际接口权限长期没有完全与页面能力对齐，导致出现两类问题：

1. 用户已经可以进入 `智能投研` 页面，但页面初始化或画像阶段仍然会因为内部接口要求 `app.analysis.access`、`app.stocks.access` 而返回 `403`。
2. `app/routers/engine/engine_routes.py` 中的核心投研接口缺少统一的当前用户和 RBAC 约束，任务归属与任务隔离存在风险。

本轮改造目标不是引入更细的页面内子权限，而是把权限边界明确收口到“页面能力”这一层。

## 2. 目标规则

### 2.1 页面级权限原则

只要用户拥有 `app.research.access`，就应当具备完整的 `智能投研` 页面使用能力，包括：

- 进入 `智能投研` 页面
- 使用概念搜索
- 查看股票画像与 K 线
- 读取页面初始化需要的只读运行配置
- 提交自己的投研任务
- 查看、停止、删除自己的投研任务
- 保存自己的投研权重偏好

不允许出现“可以进入页面，但页面内部再被次级权限拦住”的情况。

### 2.2 只读依赖接口原则

`智能投研` 页面依赖的只读接口必须与页面权限对齐。对于只读接口，允许以下任一权限访问：

- `app.research.access`
- `app.analysis.access`
- `app.stocks.access`（仅股票数据路由保留兼容）

这里的关键点是：

- 只放开页面运行所需的只读能力
- 不放开后台配置写能力
- 不把“能看模型列表/默认模型”误解为“能改配置”

### 2.3 配置写接口原则

以下能力仍然必须保留管理员权限，不因 `app.research.access` 放开：

- 新增/修改/删除 LLM 配置
- 修改系统设置
- 修改数据源配置
- 其他后台配置管理写操作

即：

- 研究页需要的 `GET` 可以为研究权限开放
- 后台配置写接口仍然保持 `admin.config.manage`

### 2.4 任务隔离原则

`智能投研` 的任务必须绑定真实登录用户，而不是共享默认用户：

- 创建任务时使用当前登录用户 `id`
- 查询任务时只能看到自己的任务，管理员可以额外看全部
- 停止/删除任务时只能操作自己的任务，管理员可以例外

## 3. 当前页面依赖清单

`frontend/src/views/ResearchAssistant/index.vue` 当前依赖如下接口：

### 3.1 页面初始化

- `GET /api/config/llm`
- `GET /api/config/settings`
- `GET /api/engine/tasks`

### 3.2 搜索与画像

- `POST /api/engine/concept-to-stocks`
- `GET /api/engine/quick-scan/{stock_code}`
- `GET /api/stocks/{stock_code}/kline`

### 3.3 投研任务

- `POST /api/engine/deep-analysis`
- `GET /api/engine/tasks`
- `POST /api/engine/tasks/{task_id}/stop`
- `DELETE /api/engine/tasks/{task_id}`

### 3.4 用户偏好

- `PUT /api/auth/me`

## 4. 已确认的问题

### 4.1 已修正的权限不一致

以下只读接口已改为允许 `app.research.access` 访问：

- `GET /api/config/llm`
- `GET /api/config/settings`
- `GET /api/stocks/*`

这样可以保证研究页初始化和画像链路不再因为 `app.analysis.access` 或 `app.stocks.access` 缺失而报 `403`。

### 4.2 仍需收口的核心问题

`app/routers/engine/engine_routes.py` 当前存在以下风险：

- 核心接口未统一接入 `get_current_user`
- 核心接口未统一使用 `app.research.access` 做页面级能力保护
- `user_id` 默认值为 `"default"`，任务可能无法绑定真实用户
- 停止/删除任务接口缺少任务归属校验

## 5. 本轮代码改造范围

本轮只处理 `智能投研` 页面权限收口，不扩展到整个分析系统：

1. 保持前端页面入口权限为 `app.research.access`
2. 保证页面依赖的只读接口与研究页权限一致
3. 给 `engine_routes` 接入当前用户与研究页权限
4. 修复任务归属与任务操作权限
5. 不修改后台配置写接口权限

## 6. 验收标准

满足以下条件即视为本轮收口完成：

1. 仅拥有 `app.research.access` 的用户可以完整使用 `智能投研`
2. 页面初始化、概念搜索、画像、K 线、任务提交与轮询不再出现额外 `403`
3. 用户只能操作自己的研究任务
4. 管理员仍保留全部任务和后台配置操作能力
5. 后台配置写接口不会因研究权限被误开放
