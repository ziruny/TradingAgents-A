
# TradingAgents

基于多智能体 LLM 的金融交易分析框架

> ⚠️ **重要声明**
> 
> 本项目提供的所有分析内容、报告和建议**不构成任何形式的投资建议、推荐或承诺**。
> 
> - AI 生成内容可能存在偏差、错误或数据滞后
> - 市场行为具有不确定性，历史表现不代表未来收益
> - 任何投资决策应当基于您自身的独立判断和风险承受能力
> - 请务必咨询专业的金融顾问，并对自己的投资决策负责
> 
> 投资有风险，入市需谨慎！

## 📖 项目介绍

![](./assets/深度报告1.png)

一个基于大语言模型（LLM）的多智能体金融交易分析框架，通过协作的 AI 智能体，为用户提供全面的交易分析、市场研究和投资参考。

### 核心理念

![](./assets/智能搜索.png)
![](./assets/智能搜索结果.png)

系统提供从模糊概念到具体分析的完整投研流程:

1. **智能检索**: 输入"机器人"、"新能源"等关键词，通过 LLM 语义匹配找到相关行业和股票
2. **快速画像**: 基于基本面（Piotroski F-Score、PE/PB）和技术面（K线形态、量价关系等）快速生成初始评估
3. **深度分析**: 多智能体协作，从市场、基本面、新闻、风险等多维度深入研究
4. **热点追踪**: 实时监控市场热点，帮助发现投资方向

这套流程将投研人员需要花费数小时完成的工作——翻行业、查财报、看K线、读新闻——整合到一条自动化链路中。

### 系统定位

**这是一个分析工具，不是投资顾问**

- ✅ 提供数据整合、分析框架和参考信息
- ✅ 帮助快速了解市场动态和个股情况
- ✅ 辅助投资决策的信息收集过程
- ❌ 不提供买卖建议或投资承诺
- ❌ 不保证分析结果的准确性
- ❌ 不对投资损失承担责任

最终的投资决策始终需要用户结合自身判断独立做出。

### 主要特性

![](./assets/界面.png)
![](./assets/新闻列表.png)
![](./assets/热点行业.png)

- 🤖 **多智能体协作**: 市场分析师、基本面分析师、新闻分析师、风险分析师等多角色协作分析
- 🔍 **智能投研链路**: 从概念关键词 → 行业映射 → 个股筛选 → 快速画像 → 深度研究
- 📊 **多维度分析**: 
  - **基本面**: Piotroski F-Score 评估、财务数据分析、估值水平
  - **技术面**: K线形态、图形识别、量价分析、市场结构、斐波那契、谐波分析
  - **舆情面**: 新闻事件、行业动态、政策影响
  - **风险面**: 风险评估、对冲建议
- � **热点追踪**: 实时舆情监控、热点行业评分、趋势发现
- 🔄 **多数据源整合**: Tushare、AKShare、Baostock、FinnHub 等多数据源自动降级
- 🌐 **现代化 Web 界面**: Vue3 + TypeScript 前端，FastAPI 后端
- 🐳 **生产级部署**: Docker Compose 一键部署，完整运维方案

### 分析深度配置

![](./assets/快速分析.png)
![](./assets/发起深度分析.png)

系统支持不同深度的分析配置:

- **快速/基础/标准**: 运行 `市场分析师 + 基本面分析师`，适合快速了解
- **深度/全面**: 额外启用 `新闻分析师 + 舆情分析师`，提供更全面的视角
- **研究辩论**: 可配置多轮研究辩论，深化分析结论
- **风险评估**: 可配置风险辩论轮次，完善风险管理

详细说明见 [docs/refactors/2026-05-13-multi-agent-analysis/README.md](docs/refactors/2026-05-13-multi-agent-analysis/README.md)

### 局限性说明

**请注意本系统的以下局限性:**

- 📉 **数据滞后**: 数据源可能存在延迟，实时性无法保证
- 🤖 **模型偏差**: LLM 生成内容可能存在幻觉、偏见或理解错误
- 📊 **历史依赖**: 技术分析和历史数据不能预测未来市场走势
- 🌍 **市场复杂性**: 黑天鹅事件、政策变化等因素难以预测
- ⚖️ **非专业建议**: 系统分析不能替代专业金融顾问的建议

使用本系统时，请务必保持独立思考，将其作为辅助工具而非决策依据。

### 技术栈

- **后端**: FastAPI + Python 3.10+
- **前端**: Vue.js 3 + TypeScript
- **数据库**: MongoDB + Redis
- **AI 框架**: LangGraph + LangChain
- **数据源**: Tushare、AKShare、Baostock、FinnHub

## 项目结构

```
TradingAgents/
├── app/                    # 后端 API (FastAPI)
│   ├── routers/           # API 路由
│   ├── services/          # 业务服务
│   ├── models/            # 数据模型
│   └── middleware/        # 中间件
├── frontend/              # 前端 UI (Vue.js 3)
│   ├── src/              # 源代码
│   └── public/           # 静态资源
├── tradingagents/         # 核心 AI Agents
│   ├── agents/           # 智能体实现
│   ├── graph/            # LangGraph 工作流
│   ├── tools/            # 工具函数
│   ├── dataflows/        # 数据流和数据源
│   └── utils/            # 工具模块
├── scripts/               # 初始化和维护脚本
├── config/                # 配置文件
├── docs/                  # 文档
│   ├── learning/         # 学习文档
│   └── paper/            # 论文
└── data/                  # 数据目录
    ├── analysis_results/ # 分析结果
    ├── cache/            # 缓存数据
    └── archives/         # 归档数据
```

## 🚀 快速开始

### 本地开发环境要求

- Python 3.10+
- Node.js 18+ 
- pnpm 8+
- uv (Python 包管理器)
- MongoDB 4.4+
- Redis 6.0+

安装 uv:
```bash
# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"

# 或使用 pip
pip install uv
```

安装 pnpm:
```bash
npm install -g pnpm
```

### 本地开发

1. **克隆代码**
   ```bash
   git clone <your-repo-url>
   cd TradingAgents
   ```

2. **配置环境变量**
   ```bash
   cp .env.example .env
   # 编辑 .env 文件，配置数据库连接信息
   ```
   
   **重要**：`.env` 文件只需配置数据库连接，API密钥在初始化数据库后通过Web界面配置。

3. **安装依赖**
   ```bash
   # 后端（使用 uv 自动管理依赖）
   # uv 会自动创建虚拟环境并安装依赖
   
   # 前端（使用 pnpm）
   cd frontend
   pnpm install
   ```

4. **配置数据库**
   ```bash
   # 初始化 MongoDB（创建集合、索引和基础配置）
   # 方式1: 使用 mongosh 执行初始化脚本
   mongosh mongodb://admin:your_password@localhost:27017/tradingagents --authenticationDatabase admin < scripts/mongo-init.js
   
   # 方式2: 使用 Docker 部署（自动执行初始化脚本）
   ```
   
   数据库初始化后，所有配置项已创建但API密钥为空，需要在Web界面配置。

5. **启动服务**
   ```bash
   # 后端（使用 uv）
   uv run python -m app.main
   
   # 前端（使用 pnpm）
   cd frontend
   pnpm dev
   ```

6. **配置API密钥**
   
   访问 http://localhost:3000 并登录（默认账号：`admin` / `admin123`）
   
   在 **设置 → 配置管理** 中配置以下密钥：
   
   **LLM模型密钥**（根据需要配置）：
   - DeepSeek: 访问 https://platform.deepseek.com 获取API Key
   - SiliconFlow: 访问 https://siliconflow.cn 获取API Key  
   - MiniMax: 访问 https://platform.minimaxi.com 获取API Key
   - Mimo: 访问 https://platform.xiaomimimo.com 获取API Key
   - 其他厂商：OpenAI、Google、Zhipu等（可选）
   
   **数据源密钥**（可选）：
   - Tushare: 访问 https://tushare.pro 获取Token（A股数据增强）
   - Finnhub: 访问 https://finnhub.io 获取API Key（美股数据）
   - Binance: 访问 https://binance.com 获取API Key（数字货币数据）
   
   **说明**：
   - 至少配置一个LLM模型密钥才能使用分析功能
   - 数据源密钥为可选项，系统会使用免费数据源（如AKShare）
   - 配置后会立即生效，无需重启服务

6. **访问应用**
   - 前端: http://localhost:3000
   - 后端 API: http://localhost:8000
   - API 文档: http://localhost:8000/docs (仅开发环境)
   
   默认测试账号: `admin` / `admin123`

### Docker 部署

详见下方「生产部署（Docker Compose）」章节。

## 文档

- [脚本说明](scripts/README.md) - 数据库初始化脚本说明
- [配置指南](docs/configuration_guide.md) - 环境变量配置说明

## 维护脚本

项目提供了数据库初始化脚本，位于 `scripts/` 目录：

- `mongo-init.js` - MongoDB 数据库初始化脚本（包含集合创建、索引、默认数据）
- `README.md` - 脚本使用说明

详见 [scripts/README.md](scripts/README.md)

### MongoDB 初始化

初始化脚本会自动创建：
- 13 个 LLM 提供商配置（OpenAI、Anthropic、Google、DeepSeek等）
- 5 个市场分类配置（A股、美股、港股、加密货币、期货）
- 9 个数据源分组配置
- 2 个订阅计划（试用、管理员）
- 4 个 RBAC 角色和 23 个权限
- 18 个系统菜单
- 默认管理员账号（admin/admin123）
- 50+ 个集合和 100+ 个索引

使用方法：
```bash
# 方式1: 使用 mongosh
mongosh mongodb://admin:password@host:27017/tradingagents --authenticationDatabase admin < scripts/mongo-init.js

# 方式2: 使用 Docker（推荐）
# docker-compose.yml 会自动执行 /docker-entrypoint-initdb.d/ 中的脚本
```

## 变更日志

详见 [CHANGELOG.md](docs/project/CHANGELOG.md)

## 📄 许可证

本项目采用混合许可证。核心库（`tradingagents/`、`scripts/`、`tests/`）为 Apache 2.0 许可证；应用层（`app/`、`frontend/`）为私有许可证。详见 [LICENSE](LICENSE) 和 [LICENSING.md](LICENSING.md) 文件。

---

## 致谢

本项目基于以下开源项目进行改造和增强:

- **[TauricResearch/TradingAgents](https://github.com/TauricResearch/TradingAgents)** - 原始多智能体 LLM 金融交易框架

- **[hsliuping/TradingAgents-CN](https://github.com/hsliuping/TradingAgents-CN)** - 中文市场增强版本

- **[sansan0/TrendRadar](https://github.com/sansan0/TrendRadar)** - 多平台新闻聚合工具

感谢原作者们的开源贡献！

# 生产部署（Docker Compose）

本文档描述在 Linux 服务器上使用 Docker Compose 部署本项目的推荐步骤（前端 + 后端 + MongoDB + Redis）。

## 1. 前置要求

- Docker
- Docker Compose（`docker compose`）
- 服务器开放端口（按需）：
  - `80/443`：域名入口 Nginx（建议）
  - `8000`：后端 API（若由入口 Nginx 代理，可不对外暴露）
  - `8081`：前端（本仓库 compose 默认映射到宿主机 8081）
  - `27017/6379`：MongoDB/Redis（生产环境一般不建议对公网暴露）

## 2. 代码准备

在服务器上克隆代码并进入项目目录：

```bash
git clone <your-repo-url>
cd TradingAgents
```

## 3. 环境变量（.env 与 .env.docker）

本项目建议将环境变量分为两份：

- **`.env`**：通用配置（API Key、JWT/CSRF、业务开关等）。本地开发可使用 `localhost`。
- **`.env.docker`**：Docker 环境覆盖项（关键是数据库/缓存的 host 需要使用 compose service name：`mongodb`/`redis`）。

当前 `docker-compose.yml` 的 `backend` 已配置为同时加载：

```yaml
env_file:
  - .env
  - .env.docker
```

并且 **后加载的 `.env.docker` 会覆盖 `.env` 同名变量**。

### 3.1 必需检查项（Docker 环境）

请确认 `.env.docker` 至少包含（示例）：

```env
MONGODB_HOST=mongodb
MONGODB_PORT=27017
MONGODB_USERNAME=admin
MONGODB_PASSWORD=your_mongodb_password_here
MONGODB_DATABASE=tradingagents
MONGODB_AUTH_SOURCE=admin

REDIS_HOST=redis
REDIS_PORT=6379
REDIS_PASSWORD=tradingagents123
REDIS_DB=0
```

> 注意：如果密码包含特殊字符（如 `@`），项目后端已对用户名/密码做 URL 编码处理以避免 MongoDB URI 解析错误。

## 4. 构建与启动

### 4.1 构建镜像

```bash
docker compose build
```

### 4.2 启动基础服务（MongoDB/Redis）

```bash
docker compose up -d mongodb redis
```

### 4.3（可选）恢复 MongoDB 备份

```bash
# docker 备份
docker exec <Mongo容器名> mongodump --uri='mongodb://<账号>:<密码>@127.0.0.1:27017/tradingagents?authSource=admin' --db tradingagents --archive | gzip > /mongo_bak/tradingagents.gz

# docker 还原
gunzip -c /mongo_bak/tradingagents.gz | docker exec -i <Mongo容器名> mongorestore --uri='mongodb://<账号>:<密码>@127.0.0.1:27017/tradingagents?authSource=admin' --archive
```

如果你从本地导出过备份（支持目录 dump 或 `--archive --gzip` 生成的 `.gz`），可以使用一键脚本：

```bash
./scripts/deploy_with_restore.sh --dump-dir /path/to/dump
# 或者：
./scripts/deploy_with_restore.sh --dump-file /path/to/backup.gz
```

脚本会先启动 MongoDB/Redis，等待数据库可用后执行恢复，然后启动后端/前端。

> 可选管理界面：脚本支持 `--with-tools`（如果 compose 中存在 `redis-commander`、`mongo-express` 服务则启动）。

### 4.4 启动后端与前端

```bash
# 重构
docker compose build --no-cache backend frontend
docker compose up -d --force-recreate backend frontend

# 启动
docker compose up -d backend frontend
```

访问：

- 前端：`http://<server-ip>:8081`
- 后端健康检查：`http://<server-ip>:8000/api/health`

## 5. 域名入口 Nginx（解决 /api 405）

如果你使用域名访问（`https://your-domain`），**必须将 `/api/` 转发到后端**。

一个常见错误是把所有流量都反代到前端（例如 `proxy_pass http://127.0.0.1:8081;`），导致 `POST /api/auth/login` 由前端静态站点处理，从而返回 **405**。

推荐在域名入口 Nginx 增加：

```nginx
location ^~ /api/ {
  proxy_pass http://127.0.0.1:8000;
  proxy_set_header Host $host;
  proxy_set_header X-Real-IP $remote_addr;
  proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
  proxy_set_header X-Forwarded-Proto $scheme;

  proxy_http_version 1.1;
  proxy_set_header Upgrade $http_upgrade;
  proxy_set_header Connection $connection_upgrade;
}

location ^~ / {
  proxy_pass http://127.0.0.1:8081;
}
```
