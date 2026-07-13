# 多智能体分析当前实现

日期：2026-05-18

本文档只描述当前代码已经落地的多智能体分析实现，不再保留已失效的执行计划、备份说明和旧轮次设计。

## 当前目标

当前多智能体链路的目标是：

- 保留多角色协作与辩论结构
- 默认优先稳定性、成本和时延
- 让研究深度真正影响实际运行链路
- 让并行汇聚和进度推送不再制造额外故障

## 当前主链路

主链路顺序如下：

```text
并行分析师
-> Analyst Done
-> AnalystBarrier
-> Msg Clear All
-> Bull Researcher
-> Bear Researcher
-> Research Manager
-> Trader
-> Risky Analyst
-> Safe Analyst
-> Neutral Analyst
-> Risk Judge
```

关键约束：

- 分析师阶段允许并行
- 研究辩论和风险辩论阶段按顺序执行
- `AnalystBarrier` 前必须先收齐所有 `Analyst Done`

## 当前默认配置

当前默认运行参数：

- `max_debate_rounds = 1`
- `max_risk_discuss_rounds = 1`

这意味着默认情况下只做一轮研究辩论和一轮风险辩论。

## 当前研究深度规则

后端现在会强制按研究深度归一化分析师集合：

- `快速`、`基础`、`标准`
  - 实际运行：`market + fundamentals`
- `深度`、`全面`
  - 实际运行：`market + fundamentals`
  - 允许附加：`news + social`

补充约束：

- 基础链路始终至少保留 `market + fundamentals`
- 不再信任前端传入的全量分析师集合直接执行
- `research_depth` 不再是纯展示字段

## 本轮已落地修复

### 1. 默认轮次收敛

已把默认辩论轮次从更重的配置收敛到：

- 研究辩论 1 轮
- 风险辩论 1 轮

目的：

- 降低默认耗时
- 降低重复 prompt 改写
- 让标准分析更接近日常可用模式

### 2. 研究深度真正控制链路轻重

此前前端即使选择轻量深度，也可能把全部 analyst 一起传给后端。现在后端会再次归一化，确保轻量模式不会误跑 `news/social`。

### 3. 修复 `investment_debate_state` 并发写冲突

旧实现中，多个 analyst 结束后都可能直接推动后续节点，导致 `Bull Researcher` 在同一个 step 内被触发多次，最终让多个节点同时写 `investment_debate_state`。

当前修复方式：

- 每个 analyst 结束后先进入自己的 `Analyst Done`
- 所有 `Analyst Done` 收齐后再进入统一 `AnalystBarrier`

这样研究辩论只会被触发一次。

### 4. 修复 WebSocket 进度推送调度

旧实现在线程池临时事件循环里直接发 WebSocket 推送，可能出现：

- `send_progress_update was never awaited`

当前修复方式：

- 主循环内直接创建异步任务
- 工作线程中把推送投递回 WebSocket 主循环

## 当前不再采用的旧口径

以下旧口径已经移除，不应再在其他文档中引用：

- 按 `1-5级` 数字档位定义多智能体辩论轮次
- 用研究深度直接映射多轮辩论表
- 把前端传入的 `selected_analysts` 当作最终执行集合
- 把单一 `AnalystBarrier` 当作天然并发收口点

## 相关代码

- `app/services/analysis/analysis_runtime_config.py`
- `app/services/analysis/analysis_run_preparation.py`
- `app/services/analysis/analysis_config_helpers.py`
- `app/services/analysis/simple_analysis_service.py`
- `app/services/analysis/analysis_graph_runner.py`
- `app/services/core/websocket_manager.py`
- `app/services/system/cache/memory_state_manager.py`
- `tradingagents/graph/setup.py`

## 验证建议

每次涉及多智能体链路调整，至少验证：

1. 轻量研究深度只跑 `market + fundamentals`
2. `深度/全面` 可以附加 `news/social`
3. 研究辩论和风险辩论默认各 1 轮
4. 不再出现 `investment_debate_state` 并发写冲突
5. 不再出现 `send_progress_update was never awaited`
