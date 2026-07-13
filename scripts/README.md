# 数据库初始化脚本

## 概述

本目录包含 TradingAgents-A 数据库的初始化脚本，用于全新部署时快速搭建数据库环境。

## 文件说明

### mongo-init.js

MongoDB 数据库初始化脚本，包含：

**1. 用户和权限**
- 创建应用数据库用户 `tradingagents` / `tradingagents123`
- 默认管理员账户 `admin` / `admin123`

**2. 集合创建（50+ 个集合）**
- **用户相关**: users, user_sessions, user_activities
- **RBAC权限**: rbac_permissions, rbac_roles, rbac_user_roles
- **股票数据**: stock_basic_info (A股/港股/美股), stock_daily_quotes, stock_realtime_quotes, stock_financial_data, stock_news, stock_industries
- **分析相关**: analysis_tasks, analysis_reports, analysis_progress, unified_analysis_reports
- **热点情感**: hot_spots, hot_spot_stocks, hot_spot_technical_analysis, news_items, sentiment_analysis, sentiment_tasks, stock_mentions
- **订阅配额**: user_subscriptions, subscription_plans, quota_reservations, quota_usage_logs
- **系统配置**: system_configs, llm_providers, model_catalog, datasource_groupings, market_categories, system_menus, sync_status
- **通知日志**: notifications, operation_logs, system_logs

**3. 索引创建（100+ 个索引）**
- 唯一索引：用户名、邮箱、股票代码、任务ID等
- 复合索引：优化查询性能
- TTL索引：自动清理过期数据（会话、日志）

**4. 初始数据**
- **13个 LLM 提供商**：OpenAI, Anthropic, Google, 智谱AI, DeepSeek, 阿里云百炼, 硅基流动, 302.AI, metachat, 火山引擎, OfoxAI, Minimax, Mimo
- **5个市场分类**：A股、美股、港股、数字货币、期货
- **9个数据源分组**：配置各市场的数据源优先级
  - A股: tushare(5) > adata(3) > akshare(3) > baostock(1)
  - 美股: finnhub(3) > alpha_vantage(2) > tushare(0)
  - 港股: tushare(0)
  - 数字货币: binance(3)
- **2个订阅计划**：试用、管理员
- **4个 RBAC 角色**：试用、客服支持、运营管理员、管理员
- **23个 RBAC 权限**：涵盖所有功能模块的权限控制
- **18个系统菜单**：前端导航菜单配置
- **默认系统配置**：系统版本、并发限制、研究深度等

## 使用方法

### Docker 环境

如果使用 Docker Compose 部署，初始化脚本会自动执行：

```bash
docker-compose up -d
```

脚本位置在容器内的 `/docker-entrypoint-initdb.d/mongo-init.js`，MongoDB 容器首次启动时会自动执行。

### 手动执行

如果需要手动执行初始化：

```bash
# 方式1：通过 mongosh 执行
mongosh mongodb://localhost:27017/tradingagents --file mongo-init.js

# 方式2：通过 mongo shell 执行
mongo < mongo-init.js

# 方式3：通过 mongosh 交互式执行
mongosh mongodb://localhost:27017/tradingagents
> load('mongo-init.js')
```

### 重新初始化

如果需要完全重新初始化数据库（**警告：会删除所有数据**）：

```bash
# 连接到 MongoDB
mongosh mongodb://localhost:27017/admin

# 删除数据库
use tradingagents
db.dropDatabase()

# 退出后重新执行初始化脚本
exit
mongosh mongodb://localhost:27017/tradingagents --file mongo-init.js
```

## 初始化结果

成功执行后，你将看到：

```
========================================
✅ TradingAgents-A数据库初始化完成！
========================================
数据库: tradingagents
用户: tradingagents / tradingagents123
默认管理员: admin / admin123
----------------------------------------
集合数: 50+
索引数: 100+
LLM提供商: 13
订阅计划: 2
RBAC角色: 4
RBAC权限: 23
系统菜单: 18
市场分类: 5
数据源分组: 9
========================================
```

## 默认账户

### 应用数据库用户
- **用户名**: `tradingagents`
- **密码**: `tradingagents123`
- **权限**: readWrite on tradingagents

### 默认管理员
- **用户名**: `admin`
- **密码**: `admin123`
- **说明**: 首次登录后请立即修改密码

## 安全建议

1. **修改默认密码**
   - 生产环境部署前，必须修改 `tradingagents` 数据库用户密码
   - 必须修改默认管理员 `admin` 账户密码

2. **使用环境变量**
   - 在 Docker Compose 中使用环境变量配置数据库密码
   - 不要在代码中硬编码密码

3. **限制网络访问**
   - MongoDB 端口仅对内网开放
   - 使用防火墙规则限制访问来源

4. **定期备份**
   - 设置定期备份策略
   - 测试备份恢复流程

## 故障排除

### 脚本执行失败

如果看到 "⚠️ 可能已存在" 的警告，说明数据库中已有相关数据，脚本会跳过创建。这是正常行为。

### 权限问题

如果遇到权限错误，确保：
1. MongoDB 服务已启动
2. 使用正确的管理员账户执行脚本
3. 数据库用户有足够的权限

### 连接问题

检查 MongoDB 连接字符串：
- 主机地址和端口是否正确
- 网络是否可达
- 防火墙规则是否允许连接

## 维护说明

### 添加新的 LLM 提供商

在 `mongo-init.js` 的 LLM 提供商部分添加新配置：

```javascript
{
  name: 'provider_name',
  display_name: '显示名称',
  description: '提供商描述',
  interface_type: 'openai',  // 或 'anthropic'
  website: 'https://provider.com',
  api_doc_url: 'https://docs.provider.com',
  default_base_url: 'https://api.provider.com/v1',
  is_active: true,
  supported_features: ['chat', 'completion', 'streaming'],
  enabled: true,
  is_aggregator: false,
  created_at: new Date(),
  updated_at: new Date()
}
```

### 添加新的权限

在 RBAC 权限部分添加：

```javascript
{
  code: 'module.action.permission',
  name: '权限名称',
  description: '权限描述',
  created_at: new Date(),
  updated_at: new Date()
}
```

然后在相应的角色中添加该权限代码。

## 相关文档

- [项目 README](../README.md)
- [Docker 部署指南](../docs/engineering/docker-deployment.md)
- [系统架构文档](../docs/engineering/architecture.md)
- [API 文档](../docs/engineering/api-documentation.md)

## 注意事项

1. **不包含股票数据**
   - 初始化脚本只创建 stock_* 相关集合和索引
   - 不包含实际的股票数据
   - 需要通过数据同步功能从数据源拉取股票数据

2. **生产环境配置**
   - LLM 提供商的 API Key 需要在系统配置页面中添加
   - 数据源的 Token 需要在配置管理中设置
   - 订阅计划的配额和价格根据实际需求调整

3. **索引优化**
   - 根据实际查询模式，可能需要添加额外的索引
   - 大数据量场景下需要监控索引性能

4. **版本兼容性**
   - 适用于 MongoDB 4.4+
   - 使用标准的 JavaScript API，兼容 mongosh 和 mongo shell
