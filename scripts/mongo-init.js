// MongoDB初始化脚本 - TradingAgents
// 创建TradingAgents数据库、用户、集合和索引

print('========================================');
print('TradingAgents 数据库初始化');
print('========================================\n');

// 切换到admin数据库
db = db.getSiblingDB('admin');

// 创建应用用户
try {
  db.createUser({
    user: 'tradingagents',
    pwd: 'tradingagents123',
    roles: [
      {
        role: 'readWrite',
        db: 'tradingagents'
      }
    ]
  });
  print('✅ 创建应用用户成功');
} catch (e) {
  print('⚠️  用户可能已存在: ' + e.message);
}

// 切换到应用数据库
db = db.getSiblingDB('tradingagents');

// ===== 创建集合 =====

print('\n📦 创建集合...\n');

// === 用户相关集合 ===
print('创建用户相关集合...');
db.createCollection('users');
db.createCollection('user_sessions');
db.createCollection('user_activities');
db.createCollection('rbac_permissions');
db.createCollection('rbac_roles');
db.createCollection('rbac_user_roles');

// === 股票数据集合 ===
print('创建股票数据集合...');
db.createCollection('stock_basic_info');
db.createCollection('stock_basic_info_hk');
db.createCollection('stock_basic_info_us');
db.createCollection('stock_daily_quotes');
db.createCollection('stock_daily_quotes_hk');
db.createCollection('stock_daily_quotes_us');
db.createCollection('stock_realtime_quotes');
db.createCollection('stock_financial_data');
db.createCollection('stock_news');
db.createCollection('stock_news_hk');
db.createCollection('stock_news_us');
db.createCollection('stock_industries');

// === 分析相关集合 ===
print('创建分析相关集合...');
db.createCollection('analysis_tasks');
db.createCollection('analysis_reports');
db.createCollection('analysis_progress');
db.createCollection('unified_analysis_reports');

// === 热点和情感分析集合 ===
print('创建热点和情感分析集合...');
db.createCollection('hot_spots');
db.createCollection('hot_spot_stocks');
db.createCollection('hot_spot_technical_analysis');
db.createCollection('news_items');
db.createCollection('sentiment_analysis');
db.createCollection('sentiment_tasks');
db.createCollection('stock_mentions');

// === 订阅和配额集合 ===
print('创建订阅和配额集合...');
db.createCollection('user_subscriptions');
db.createCollection('subscription_plans');
db.createCollection('quota_reservations');
db.createCollection('quota_usage_logs');

// === 系统配置集合 ===
print('创建系统配置集合...');
db.createCollection('system_configs');
db.createCollection('llm_providers');
db.createCollection('model_catalog');
db.createCollection('datasource_groupings');
db.createCollection('market_categories');
db.createCollection('system_menus');
db.createCollection('sync_status');

// === 通知和日志集合 ===
print('创建通知和日志集合...');
db.createCollection('notifications');
db.createCollection('operation_logs');
db.createCollection('system_logs');

print('\n✅ 集合创建完成');


// ===== 创建索引 =====

print('\n🔍 创建索引...\n');

// === 用户索引 ===
print('创建用户索引...');
db.users.createIndex({ "username": 1 }, { unique: true });
db.users.createIndex({ "email": 1 }, { unique: true, sparse: true });
db.users.createIndex({ "created_at": 1 });

// === 用户会话索引 ===
db.user_sessions.createIndex({ "session_id": 1 }, { unique: true });
db.user_sessions.createIndex({ "user_id": 1 });
db.user_sessions.createIndex({ "expires_at": 1 }, { expireAfterSeconds: 0 });

// === 用户活动索引 ===
db.user_activities.createIndex({ "user_id": 1, "timestamp": -1 });
db.user_activities.createIndex({ "action_type": 1, "timestamp": -1 });

// === RBAC索引 ===
db.rbac_permissions.createIndex({ "code": 1 }, { unique: true });
db.rbac_roles.createIndex({ "code": 1 }, { unique: true });
db.rbac_user_roles.createIndex({ "user_id": 1, "role_code": 1 }, { unique: true });
db.rbac_user_roles.createIndex({ "role_code": 1 });

// === 股票基础信息索引 ===
print('创建股票数据索引...');
// A股
db.stock_basic_info.createIndex({ "code": 1 }, { unique: true });
db.stock_basic_info.createIndex({ "source": 1 });
db.stock_basic_info.createIndex({ "market": 1 });
db.stock_basic_info.createIndex({ "industry": 1 });
db.stock_basic_info.createIndex({ "total_mv": -1 });
db.stock_basic_info.createIndex({ "updated_at": 1 });

// 港股
db.stock_basic_info_hk.createIndex({ "code": 1 }, { unique: true });
db.stock_basic_info_hk.createIndex({ "source": 1 });
db.stock_basic_info_hk.createIndex({ "industry": 1 });

// 美股
db.stock_basic_info_us.createIndex({ "code": 1 }, { unique: true });
db.stock_basic_info_us.createIndex({ "source": 1 });
db.stock_basic_info_us.createIndex({ "industry": 1 });

// === 股票日线行情索引 ===
// A股日线
db.stock_daily_quotes.createIndex({ "symbol": 1, "trade_date": -1 });
db.stock_daily_quotes.createIndex({ "trade_date": -1 });
db.stock_daily_quotes.createIndex({ "source": 1 });

// 港股日线
db.stock_daily_quotes_hk.createIndex({ "symbol": 1, "trade_date": -1 });
db.stock_daily_quotes_hk.createIndex({ "trade_date": -1 });

// 美股日线
db.stock_daily_quotes_us.createIndex({ "symbol": 1, "trade_date": -1 });
db.stock_daily_quotes_us.createIndex({ "trade_date": -1 });

// === 实时行情索引 ===
db.stock_realtime_quotes.createIndex({ "symbol": 1 });
db.stock_realtime_quotes.createIndex({ "updated_at": -1 });

// === 股票财务数据索引 ===
db.stock_financial_data.createIndex({ "code": 1, "report_date": 1 });
db.stock_financial_data.createIndex({ "updated_at": 1 });

// === 股票新闻索引 ===
db.stock_news.createIndex({ "code": 1, "published_at": -1 });
db.stock_news.createIndex({ "published_at": -1 });
db.stock_news_hk.createIndex({ "code": 1, "published_at": -1 });
db.stock_news_us.createIndex({ "code": 1, "published_at": -1 });

// === 股票行业索引 ===
db.stock_industries.createIndex({ "code": 1 }, { unique: true });
db.stock_industries.createIndex({ "industry_name": 1 });

// === 分析任务索引 ===
print('创建分析任务索引...');
db.analysis_tasks.createIndex({ "task_id": 1 }, { unique: true });
db.analysis_tasks.createIndex({ "user_id": 1, "created_at": -1 });
db.analysis_tasks.createIndex({ "status": 1, "created_at": -1 });
db.analysis_tasks.createIndex({ "symbol": 1, "created_at": -1 });

// === 分析报告索引 ===
db.analysis_reports.createIndex({ "task_id": 1 });
db.analysis_reports.createIndex({ "symbol": 1, "created_at": -1 });
db.analysis_reports.createIndex({ "user_id": 1, "created_at": -1 });
db.analysis_reports.createIndex({ "market_type": 1, "created_at": -1 });
db.analysis_reports.createIndex({ "created_at": -1 });

// === 统一分析报告索引 ===
db.unified_analysis_reports.createIndex({ "task_id": 1 }, { unique: true });
db.unified_analysis_reports.createIndex({ "user_id": 1, "created_at": -1 });
db.unified_analysis_reports.createIndex({ "symbol": 1, "created_at": -1 });

// === 分析进度索引 ===
db.analysis_progress.createIndex({ "task_id": 1 }, { unique: true });
db.analysis_progress.createIndex({ "updated_at": 1 }, { expireAfterSeconds: 7200 }); // 2小时过期

// === 热点数据索引 ===
print('创建热点和情感分析索引...');
db.hot_spots.createIndex({ "title": 1, "date": -1 }, { unique: true });
db.hot_spots.createIndex({ "date": -1 });
db.hot_spots.createIndex({ "heat_score": -1 });
db.hot_spots.createIndex({ "source_platform": 1 });

// === 热点股票关联索引 ===
db.hot_spot_stocks.createIndex({ "hot_spot_id": 1 });
db.hot_spot_stocks.createIndex({ "stock_code": 1 });
db.hot_spot_stocks.createIndex({ "confidence_score": -1 });

// === 热点技术分析索引 ===
db.hot_spot_technical_analysis.createIndex({ "hot_spot_id": 1 }, { unique: true });
db.hot_spot_technical_analysis.createIndex({ "created_at": -1 });

// === 新闻条目索引 ===
db.news_items.createIndex({ "title": 1, "published_at": -1 }, { unique: true });
db.news_items.createIndex({ "published_at": -1 });
db.news_items.createIndex({ "source": 1 });

// === 情感分析索引 ===
db.sentiment_analysis.createIndex({ "news_id": 1 }, { unique: true });
db.sentiment_analysis.createIndex({ "sentiment": 1 });
db.sentiment_analysis.createIndex({ "created_at": -1 });

// === 情感分析任务索引 ===
db.sentiment_tasks.createIndex({ "task_id": 1 }, { unique: true });
db.sentiment_tasks.createIndex({ "status": 1, "created_at": -1 });

// === 股票提及记录索引 ===
db.stock_mentions.createIndex({ "news_id": 1, "stock_code": 1 });
db.stock_mentions.createIndex({ "stock_code": 1, "created_at": -1 });

// === 订阅索引 ===
print('创建订阅和配额索引...');
db.user_subscriptions.createIndex({ "user_id": 1, "status": 1, "ends_at": 1, "created_at": -1 });
db.user_subscriptions.createIndex({ "status": 1, "ends_at": 1 });

// === 订阅计划索引 ===
db.subscription_plans.createIndex({ "plan_code": 1 }, { unique: true });

// === 配额预留索引 ===
db.quota_reservations.createIndex({ "task_id": 1 }, { unique: true });
db.quota_reservations.createIndex({ "user_id": 1, "status": 1, "expires_at": 1 });
db.quota_reservations.createIndex({ "status": 1, "created_at": -1 });

// === 配额使用日志索引 ===
db.quota_usage_logs.createIndex({ "user_id": 1, "created_at": -1 });
db.quota_usage_logs.createIndex({ "task_id": 1, "action": 1 });

// === 系统配置索引 ===
print('创建系统配置索引...');
db.system_configs.createIndex({ "config_name": 1, "config_type": 1 }, { unique: true });
db.system_configs.createIndex({ "is_active": 1 });

// === LLM提供商索引 ===
db.llm_providers.createIndex({ "name": 1 }, { unique: true });
db.llm_providers.createIndex({ "is_active": 1 });

// === 模型目录索引 ===
db.model_catalog.createIndex({ "provider": 1 }, { unique: true });

// === 数据源分组索引 ===
db.datasource_groupings.createIndex({ "data_source_type": 1, "market_category_id": 1 }, { unique: true });
db.datasource_groupings.createIndex({ "market_category_id": 1, "priority": -1 });

// === 市场分类索引 ===
db.market_categories.createIndex({ "id": 1 }, { unique: true });
db.market_categories.createIndex({ "sort_order": 1 });

// === 系统菜单索引 ===
db.system_menus.createIndex({ "code": 1 }, { unique: true });
db.system_menus.createIndex({ "parent_code": 1, "sort_order": 1 });

// === 同步状态索引 ===
db.sync_status.createIndex({ "data_type": 1 }, { unique: true });
db.sync_status.createIndex({ "last_sync_at": 1 });

// === 通知索引 ===
print('创建通知和日志索引...');
db.notifications.createIndex({ "user_id": 1, "created_at": -1 });
db.notifications.createIndex({ "is_read": 1, "created_at": -1 });

// === 操作日志索引 ===
db.operation_logs.createIndex({ "user_id": 1, "timestamp": -1 });
db.operation_logs.createIndex({ "operation": 1, "timestamp": -1 });
db.operation_logs.createIndex({ "timestamp": -1 }, { expireAfterSeconds: 2592000 }); // 30天过期

// === 系统日志索引 ===
db.system_logs.createIndex({ "level": 1, "timestamp": -1 });
db.system_logs.createIndex({ "timestamp": -1 }, { expireAfterSeconds: 604800 }); // 7天过期

print('\n✅ 索引创建完成');

// ===== 插入初始数据 =====

print('\n📝 插入初始数据...\n');

// === 1. 插入默认管理员用户 ===
print('创建默认管理员用户...');
try {
  // 使用 SHA256 哈希密码 (admin123 的哈希值)
  var adminPasswordHash = '240be518fabd2724ddb6f04eeb1da5967448d7e831c08c8fa822809f74c720a9';
  
  db.users.insertOne({
    username: 'admin',
    email: 'admin@tradingagents.cn',
    hashed_password: adminPasswordHash,
    is_active: true,
    is_verified: true,
    is_admin: true,
    created_at: new Date(),
    updated_at: new Date(),
    last_login: null,
    preferences: {
      default_market: 'A股',
      default_depth: '3',
      default_analysts: ['市场分析师', '基本面分析师'],
      auto_refresh: true,
      refresh_interval: 30,
      ui_theme: 'light',
      sidebar_width: 240,
      language: 'zh-CN',
      notifications_enabled: true,
      email_notifications: false,
      desktop_notifications: true,
      analysis_complete_notification: true,
      system_maintenance_notification: true
    },
    daily_quota: 10000,
    concurrent_limit: 10,
    total_analyses: 0,
    successful_analyses: 0,
    failed_analyses: 0,
    favorite_stocks: []
  });
  print('✅ 默认管理员用户创建成功 (admin/admin123)');
} catch (e) {
  print('⚠️  管理员用户可能已存在: ' + e.message);
}

// === 2. 插入LLM提供商配置 ===
print('创建LLM提供商配置...');
try {
  db.llm_providers.insertMany([
    {
      name: 'openai',
      display_name: 'OpenAI',
      description: 'OpenAI是人工智能领域的领先公司，提供GPT系列模型',
      interface_type: 'openai',
      website: 'https://openai.com',
      api_doc_url: 'https://platform.openai.com/docs',
      default_base_url: 'https://api.openai.com/v1',
      is_active: true,
      supported_features: ['chat', 'completion', 'embedding', 'image', 'vision', 'function_calling', 'streaming'],
      enabled: true,
      is_aggregator: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'anthropic',
      display_name: 'Anthropic',
      description: 'Anthropic专注于AI安全研究，提供Claude系列模型',
      interface_type: 'anthropic',
      website: 'https://anthropic.com',
      api_doc_url: 'https://docs.anthropic.com',
      default_base_url: 'https://api.anthropic.com',
      is_active: true,
      supported_features: ['chat', 'completion', 'function_calling', 'streaming'],
      enabled: true,
      is_aggregator: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'google',
      display_name: 'Google AI',
      description: 'Google的人工智能平台，提供Gemini系列模型',
      interface_type: 'openai',
      website: 'https://ai.google.dev',
      api_doc_url: 'https://ai.google.dev/docs',
      default_base_url: 'https://generativelanguage.googleapis.com/v1beta',
      is_active: true,
      supported_features: ['chat', 'completion', 'embedding', 'vision', 'function_calling', 'streaming'],
      enabled: true,
      is_aggregator: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'zhipu',
      display_name: '智谱AI',
      description: '智谱AI提供GLM系列中文大模型',
      interface_type: 'openai',
      website: 'https://zhipuai.cn',
      api_doc_url: 'https://open.bigmodel.cn/doc',
      default_base_url: 'https://open.bigmodel.cn/api/paas/v4',
      is_active: true,
      supported_features: ['chat', 'completion', 'embedding', 'function_calling', 'streaming'],
      enabled: true,
      is_aggregator: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'deepseek',
      display_name: 'DeepSeek',
      description: 'DeepSeek提供高性能的AI推理服务',
      interface_type: 'openai',
      website: 'https://www.deepseek.com',
      api_doc_url: 'https://platform.deepseek.com/api-docs',
      default_base_url: 'https://api.deepseek.com',
      is_active: true,
      supported_features: ['chat', 'completion', 'function_calling', 'streaming'],
      enabled: true,
      is_aggregator: false,
      api_secret: null,
      extra_config: {},
      logo_url: null,
      aggregator_type: null,
      model_name_format: null,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'dashscope',
      display_name: '阿里云百炼',
      description: '阿里云百炼大模型服务平台，提供通义千问等模型',
      interface_type: 'openai',
      website: 'https://bailian.console.aliyun.com',
      api_doc_url: 'https://help.aliyun.com/zh/dashscope/',
      default_base_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
      is_active: true,
      supported_features: ['chat', 'completion', 'embedding', 'function_calling', 'streaming'],
      enabled: true,
      is_aggregator: false,
      api_secret: null,
      extra_config: {},
      logo_url: null,
      aggregator_type: null,
      model_name_format: null,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'siliconflow',
      display_name: '硅基流动',
      description: '硅基流动提供高性价比的AI推理服务，支持多种开源模型',
      interface_type: 'openai',
      website: 'https://siliconflow.cn',
      api_doc_url: 'https://docs.siliconflow.cn',
      default_base_url: 'https://api.siliconflow.cn/v1',
      is_active: true,
      supported_features: ['chat', 'completion', 'embedding', 'function_calling', 'streaming'],
      enabled: true,
      is_aggregator: false,
      api_secret: null,
      extra_config: {},
      logo_url: null,
      aggregator_type: null,
      model_name_format: null,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: '302ai',
      display_name: '302.AI',
      description: '302.AI是企业级AI聚合平台，提供多种主流大模型的统一接口',
      interface_type: 'openai',
      website: 'https://302.ai',
      api_doc_url: 'https://doc.302.ai',
      default_base_url: 'https://api.302.ai/v1',
      is_active: true,
      supported_features: ['chat', 'completion', 'embedding', 'image', 'vision', 'function_calling', 'streaming'],
      enabled: true,
      is_aggregator: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'metachat',
      display_name: 'metachat',
      description: '',
      interface_type: 'openai',
      website: 'https://www.metachat.fun/',
      api_doc_url: 'https://metachat.apifox.cn/',
      default_base_url: 'https://llm-api.mmchat.xyz/v1',
      is_active: true,
      supported_features: ['chat', 'completion', 'embedding', 'streaming', 'function_calling', 'vision', 'image'],
      enabled: true,
      is_aggregator: false,
      api_secret: null,
      extra_config: {},
      logo_url: null,
      aggregator_type: null,
      model_name_format: null,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'huoshan',
      display_name: '火山引擎',
      description: '',
      interface_type: 'openai',
      website: 'https://www.volcengine.com/',
      api_doc_url: 'https://www.volcengine.com/docs/82379/1928261?lang=zh',
      default_base_url: 'https://ark.cn-beijing.volces.com/api/coding/v3',
      is_active: true,
      supported_features: ['chat', 'completion', 'vision', 'function_calling', 'embedding', 'image', 'streaming'],
      enabled: true,
      is_aggregator: false,
      api_secret: null,
      extra_config: {},
      logo_url: null,
      aggregator_type: null,
      model_name_format: null,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'ofoxai',
      display_name: 'OfoxAI',
      description: '',
      interface_type: 'openai',
      website: 'https://app.ofox.ai',
      api_doc_url: 'https://docs.ofox.ai/develop',
      default_base_url: 'https://api.ofox.ai/v1',
      is_active: true,
      supported_features: ['chat', 'completion', 'embedding', 'image', 'streaming', 'function_calling', 'vision'],
      enabled: true,
      is_aggregator: false,
      api_secret: null,
      extra_config: {},
      logo_url: null,
      aggregator_type: null,
      model_name_format: null,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'minimax',
      display_name: 'Minimax',
      description: '',
      interface_type: 'openai',
      website: 'https://www.minimaxi.com/',
      api_doc_url: 'https://platform.minimaxi.com/docs/token-plan/quickstart',
      default_base_url: 'https://api.minimaxi.com/v1',
      is_active: true,
      supported_features: ['chat', 'completion', 'function_calling', 'vision', 'embedding', 'streaming', 'image'],
      enabled: true,
      is_aggregator: false,
      api_secret: null,
      extra_config: {},
      logo_url: null,
      aggregator_type: null,
      model_name_format: null,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      name: 'mimo',
      display_name: 'Mimo',
      description: '',
      interface_type: 'openai',
      website: 'https://platform.xiaomimimo.com',
      api_doc_url: '',
      default_base_url: 'https://token-plan-cn.xiaomimimo.com/v1',
      is_active: true,
      supported_features: ['chat', 'completion', 'function_calling', 'embedding', 'streaming'],
      enabled: true,
      is_aggregator: false,
      api_secret: null,
      extra_config: {},
      logo_url: null,
      aggregator_type: null,
      model_name_format: null,
      created_at: new Date(),
      updated_at: new Date()
    }
  ]);
  print('✅ LLM提供商配置创建成功 (13个提供商)');
} catch (e) {
  print('⚠️  LLM提供商配置可能已存在: ' + e.message);
}

// === 3. 插入市场分类配置 ===
print('创建市场分类配置...');
try {
  db.market_categories.insertMany([
    {
      id: 'a_shares',
      name: 'a_shares',
      display_name: 'A股',
      description: '中国A股市场数据源',
      enabled: true,
      sort_order: 1,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      id: 'us_stocks',
      name: 'us_stocks',
      display_name: '美股',
      description: '美国股票市场数据源',
      enabled: true,
      sort_order: 2,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      id: 'hk_stocks',
      name: 'hk_stocks',
      display_name: '港股',
      description: '香港股票市场数据源',
      enabled: true,
      sort_order: 3,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      id: 'crypto',
      name: 'crypto',
      display_name: '数字货币',
      description: '数字货币市场数据源',
      enabled: true,
      sort_order: 4,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      id: 'futures',
      name: 'futures',
      display_name: '期货',
      description: '期货市场数据源',
      enabled: false,
      sort_order: 5,
      created_at: new Date(),
      updated_at: new Date()
    }
  ]);
  print('✅ 市场分类配置创建成功 (5个市场分类)');
} catch (e) {
  print('⚠️  市场分类配置可能已存在: ' + e.message);
}

// === 4. 插入数据源分组配置 ===
print('创建数据源分组配置...');
try {
  db.datasource_groupings.insertMany([
    // A股市场
    {
      data_source_type: 'tushare',
      market_category_id: 'a_shares',
      priority: 5,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      data_source_type: 'adata',
      market_category_id: 'a_shares',
      priority: 3,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      data_source_type: 'akshare',
      market_category_id: 'a_shares',
      priority: 3,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      data_source_type: 'baostock',
      market_category_id: 'a_shares',
      priority: 1,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    // 美股市场
    {
      data_source_type: 'finnhub',
      market_category_id: 'us_stocks',
      priority: 3,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      data_source_type: 'alpha_vantage',
      market_category_id: 'us_stocks',
      priority: 2,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      data_source_type: 'tushare',
      market_category_id: 'us_stocks',
      priority: 0,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    // 港股市场
    {
      data_source_type: 'tushare',
      market_category_id: 'hk_stocks',
      priority: 0,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    // 数字货币市场
    {
      data_source_type: 'binance',
      market_category_id: 'crypto',
      priority: 3,
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    }
  ]);
  print('✅ 数据源分组配置创建成功 (9个数据源分组)');
  print('   A股: tushare(5) > adata(3) > akshare(3) > baostock(1)');
  print('   美股: finnhub(3) > alpha_vantage(2) > tushare(0)');
  print('   港股: tushare(0)');
  print('   数字货币: binance(3)');
} catch (e) {
  print('⚠️  数据源分组配置可能已存在: ' + e.message);
}

// === 5. 插入订阅计划 ===
print('创建订阅计划...');
try {
  db.subscription_plans.insertMany([
    {
      plan_code: 'shiyong',
      plan_name: '试用',
      billing_type: 'per_use',
      price_cents: null,
      currency: null,
      duration_days: 30,
      quota_total: 10,
      markets_allowed: ['a_shares'],
      models_allowed: [
        {
          provider: 'siliconflow',
          model_name: 'Qwen/Qwen3-8B'
        }
      ],
      enabled: true,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      plan_code: 'admin',
      plan_name: '管理员',
      billing_type: 'per_use',
      price_cents: 0,
      currency: 'CNY',
      duration_days: 3650,
      quota_total: 9999,
      markets_allowed: ['a_shares', 'us_stocks', 'hk_stocks', 'crypto'],
      models_allowed: [
        { provider: 'siliconflow', model_name: 'deepseek-ai/DeepSeek-V3.2' },
        { provider: 'siliconflow', model_name: 'Qwen/Qwen3-8B' },
        { provider: 'metachat', model_name: 'anthropic/minimax-m2.1' },
        { provider: 'deepseek', model_name: 'deepseek-reasoner' },
        { provider: 'deepseek', model_name: 'deepseek-chat' },
        { provider: 'dashscope', model_name: 'qwen3.5-plus' },
        { provider: 'huoshan', model_name: 'Kimi-K2.5' },
        { provider: 'huoshan', model_name: 'minimax-m2.5' }
      ],
      enabled: true,
      deleted_at: null,
      created_at: new Date(),
      updated_at: new Date()
    }
  ]);
  print('✅ 订阅计划创建成功 (2个计划)');
} catch (e) {
  print('⚠️  订阅计划可能已存在: ' + e.message);
}

// === 6. 插入RBAC权限 ===
print('创建RBAC权限...');
try {
  db.rbac_permissions.insertMany([
    { code: 'admin.rbac.manage', name: 'RBAC 管理', description: '角色/权限/用户角色管理', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.subscription.manage', name: '订阅管理', description: '订阅开通/编辑/查看', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.subscription_plan.manage', name: '套餐管理', description: '套餐模板管理', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.quota.manage', name: '额度管理', description: '额度预扣/修复/日志', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.config.manage', name: '系统配置管理', description: '系统配置与摘要', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.user.manage', name: '用户管理', description: '用户管理功能', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.database.manage', name: '数据库管理', description: '数据库管理功能', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.logs.view', name: '日志查看', description: '查看系统和操作日志', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.sync.manage', name: '同步管理', description: '多数据源同步管理', created_at: new Date(), updated_at: new Date() },
    { code: 'admin.scheduler.manage', name: '定时任务管理', description: '定时任务管理功能', created_at: new Date(), updated_at: new Date() },
    { code: 'app.dashboard.access', name: '仪表板访问', description: '访问仪表板', created_at: new Date(), updated_at: new Date() },
    { code: 'app.analysis.access', name: '交易分析访问', description: '访问交易分析（单股/批量）', created_at: new Date(), updated_at: new Date() },
    { code: 'app.screening.access', name: '股票筛选访问', description: '访问股票筛选', created_at: new Date(), updated_at: new Date() },
    { code: 'app.favorites.access', name: '自选股访问', description: '访问我的自选股', created_at: new Date(), updated_at: new Date() },
    { code: 'app.paper.access', name: '模拟交易访问', description: '访问模拟交易', created_at: new Date(), updated_at: new Date() },
    { code: 'app.settings.access', name: '设置访问', description: '访问设置页面', created_at: new Date(), updated_at: new Date() },
    { code: 'app.settings.personal.access', name: '个人设置访问', description: '访问个人设置', created_at: new Date(), updated_at: new Date() },
    { code: 'app.about.access', name: '关于访问', description: '访问关于页面', created_at: new Date(), updated_at: new Date() },
    { code: 'app.stocks.access', name: '股票数据访问', description: '访问股票基础信息/行情/市场数据查询', created_at: new Date(), updated_at: new Date() },
    { code: 'app.research.access', name: '智能投研访问', description: '访问智能投研（概念搜索/投研任务/投研报告）', created_at: new Date(), updated_at: new Date() },
    { code: 'app.hot_spot.access', name: '热点捕捉访问', description: '访问热点捕捉（行业热点/股票推荐/深度分析）', created_at: new Date(), updated_at: new Date() },
    { code: 'app.reports.access', name: '分析报告访问', description: '访问分析报告', created_at: new Date(), updated_at: new Date() },
    { code: 'app.tasks.access', name: '任务中心访问', description: '访问任务中心', created_at: new Date(), updated_at: new Date() }
  ]);
  print('✅ RBAC权限创建成功 (23个权限)');
} catch (e) {
  print('⚠️  RBAC权限可能已存在: ' + e.message);
}

// === 7. 插入RBAC角色 ===
print('创建RBAC角色...');
try {
  db.rbac_roles.insertMany([
    {
      code: 'test_user',
      name: '试用',
      description: '试用账户',
      permission_codes: [
        'app.dashboard.access',
        'app.hot_spot.access',
        'app.research.access',
        'app.favorites.access',
        'app.paper.access'
      ],
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'support',
      name: '客服支持',
      description: '订阅/额度支持处理',
      permission_codes: [
        'admin.subscription.manage',
        'admin.quota.manage'
      ],
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'ops_admin',
      name: '运营管理员',
      description: '后台全模块运营管理（不等同于 is_admin 超级管理员）',
      permission_codes: [
        'admin.rbac.manage',
        'admin.subscription.manage',
        'admin.subscription_plan.manage',
        'admin.quota.manage',
        'admin.config.manage',
        'app.dashboard.access',
        'app.analysis.access',
        'app.reports.access',
        'app.tasks.access',
        'app.screening.access',
        'app.favorites.access',
        'app.paper.access',
        'app.settings.access',
        'app.about.access',
        'app.stocks.access'
      ],
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'admin',
      name: '管理员',
      description: '系统管理员（RBAC 管理与后台运维）',
      permission_codes: [
        'app.dashboard.access',
        'app.hot_spot.access',
        'app.research.access',
        'app.favorites.access',
        'app.paper.access',
        'app.settings.access',
        'app.settings.personal.access',
        'admin.config.manage',
        'admin.user.manage',
        'admin.subscription.manage',
        'admin.rbac.manage',
        'admin.database.manage',
        'admin.logs.view',
        'admin.sync.manage',
        'admin.scheduler.manage'
      ],
      created_at: new Date(),
      updated_at: new Date()
    }
  ]);
  print('✅ RBAC角色创建成功 (4个角色)');
} catch (e) {
  print('⚠️  RBAC角色可能已存在: ' + e.message);
}

// === 8. 插入系统菜单 ===
print('创建系统菜单...');
try {
  db.system_menus.insertMany([
    {
      code: 'dashboard',
      title: '仪表板',
      index: '/dashboard',
      icon: 'Odometer',
      type: 'item',
      permissions: ['app.dashboard.access'],
      sort_order: 1,
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'hot_spot',
      title: '热点捕捉',
      index: '/hot-spot',
      icon: 'TrendCharts',
      type: 'item',
      permissions: ['app.hot_spot.access'],
      sort_order: 3,
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'research',
      title: '智能投研',
      index: '/research-assistant',
      icon: 'MagicStick',
      type: 'item',
      permissions: ['app.research.access'],
      sort_order: 4,
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'favorites',
      title: '我的自选股',
      index: '/favorites',
      icon: 'Star',
      type: 'item',
      permissions: ['app.favorites.access'],
      sort_order: 6,
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'paper',
      title: '模拟交易',
      index: '/paper',
      icon: 'CreditCard',
      type: 'item',
      permissions: ['app.paper.access'],
      sort_order: 7,
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings',
      title: '设置',
      index: '/settings',
      icon: 'Setting',
      type: 'group',
      permissions: ['app.settings.access'],
      sort_order: 10,
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_personal',
      title: '个人设置',
      index: '/settings/personal',
      icon: '',
      type: 'item',
      permissions: ['app.settings.personal.access'],
      sort_order: 101,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_config',
      title: '配置管理',
      index: '/settings/config',
      icon: '',
      type: 'item',
      permissions: ['admin.config.manage'],
      sort_order: 102,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_cache',
      title: '缓存管理',
      index: '/settings/cache',
      icon: '',
      type: 'item',
      permissions: ['admin.config.manage'],
      sort_order: 103,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_users',
      title: '用户管理',
      index: '/settings/users',
      icon: '',
      type: 'item',
      permissions: ['admin.user.manage'],
      sort_order: 104,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_subscriptions',
      title: '订阅管理',
      index: '/settings/subscriptions',
      icon: '',
      type: 'item',
      permissions: ['admin.subscription.manage'],
      sort_order: 105,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_rbac',
      title: 'RBAC管理',
      index: '/settings/rbac',
      icon: '',
      type: 'item',
      permissions: ['admin.rbac.manage'],
      sort_order: 106,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_menus',
      title: '菜单管理',
      index: '/settings/menus',
      icon: '',
      type: 'item',
      permissions: ['admin.rbac.manage'],
      sort_order: 107,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_database',
      title: '数据库管理',
      index: '/settings/database',
      icon: '',
      type: 'item',
      permissions: ['admin.database.manage'],
      sort_order: 108,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_logs',
      title: '操作日志',
      index: '/settings/logs',
      icon: '',
      type: 'item',
      permissions: ['admin.logs.view'],
      sort_order: 109,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_system_logs',
      title: '系统日志',
      index: '/settings/system-logs',
      icon: '',
      type: 'item',
      permissions: ['admin.logs.view'],
      sort_order: 110,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_sync',
      title: '多数据源同步',
      index: '/settings/sync',
      icon: '',
      type: 'item',
      permissions: ['admin.sync.manage'],
      sort_order: 111,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    },
    {
      code: 'settings_scheduler',
      title: '定时任务',
      index: '/settings/scheduler',
      icon: '',
      type: 'item',
      permissions: ['admin.scheduler.manage'],
      sort_order: 112,
      parent_code: 'settings',
      is_enabled: true,
      is_hidden: false,
      created_at: new Date(),
      updated_at: new Date()
    }
  ]);
  print('✅ 系统菜单创建成功 (18个菜单)');
} catch (e) {
  print('⚠️  系统菜单可能已存在: ' + e.message);
}

// === 9. 插入默认系统配置 ===
print('创建系统配置...');
try {
  db.system_configs.insertOne({
    config_name: '统一系统配置',
    config_type: 'unified',
    // LLM配置（与生产数据库一致，API密钥已移除）
    llm_configs: [
      {
        provider: 'openai',
        model_name: 'gpt-3.5-turbo',
        model_display_name: null,
        api_key: '',
        api_base: 'https://api.openai.com/v1',
        max_tokens: 4000,
        temperature: 0.7,
        timeout: 180,
        retry_times: 3,
        enabled: false,
        description: 'openai gpt-3.5-turbo',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'openai',
        model_name: 'gpt-4',
        model_display_name: null,
        api_key: '',
        api_base: null,
        max_tokens: 8000,
        temperature: 0.7,
        timeout: 180,
        retry_times: 3,
        enabled: false,
        description: 'openai gpt-4',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'google',
        model_name: 'gemini-2.5-pro',
        model_display_name: null,
        api_key: '',
        api_base: null,
        max_tokens: 4000,
        temperature: 0.7,
        timeout: 180,
        retry_times: 3,
        enabled: false,
        description: 'google gemini-2.5-pro',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'deepseek',
        model_name: 'deepseek-chat',
        model_display_name: null,
        api_key: '',
        api_base: '',
        max_tokens: 4000,
        temperature: 0.5,
        timeout: 180,
        retry_times: 3,
        enabled: true,
        description: 'deepseek deepseek-chat',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'siliconflow',
        model_name: 'Qwen/Qwen3-8B',
        model_display_name: null,
        api_key: '',
        api_base: '',
        max_tokens: 4000,
        temperature: 0.5,
        timeout: 180,
        retry_times: 3,
        enabled: true,
        description: 'siliconflow Qwen/Qwen3-8B',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'siliconflow',
        model_name: 'deepseek-ai/DeepSeek-R1-0528-Qwen3-8B',
        model_display_name: null,
        api_key: '',
        api_base: '',
        max_tokens: 4000,
        temperature: 0.7,
        timeout: 180,
        retry_times: 3,
        enabled: false,
        description: 'siliconflow deepseek-ai/DeepSeek-R1-0528-Qwen3-8B',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'zhipu',
        model_name: 'glm-4',
        model_display_name: null,
        api_key: '',
        api_base: 'https://open.bigmodel.cn/api/paas/v4',
        max_tokens: 4000,
        temperature: 0.7,
        timeout: 180,
        retry_times: 3,
        enabled: false,
        description: 'zhipu glm-4',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'qwen',
        model_name: 'qwen-turbo',
        model_display_name: null,
        api_key: '',
        api_base: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        max_tokens: 4000,
        temperature: 0.7,
        timeout: 180,
        retry_times: 3,
        enabled: false,
        description: 'qwen qwen-turbo',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'minimax',
        model_name: 'MiniMax-M2.7',
        model_display_name: '',
        api_key: '',
        api_base: 'https://api.minimaxi.com/v1',
        max_tokens: 8000,
        temperature: 0.6,
        timeout: 180,
        retry_times: 3,
        enabled: true,
        description: 'minimax MiniMax-M2.7',
        model_category: null,
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'deepseek',
        model_name: 'deepseek-v4-flash',
        model_display_name: 'deepseek-v4-flash',
        api_key: '',
        api_base: '',
        max_tokens: 4000,
        temperature: 0.5,
        timeout: 180,
        retry_times: 3,
        enabled: true,
        description: '',
        model_category: '',
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'mimo',
        model_name: 'mimo-v2.5',
        model_display_name: 'mimo-v2.5',
        api_key: '',
        api_base: 'https://token-plan-cn.xiaomimimo.com/v1',
        max_tokens: 4000,
        temperature: 0.5,
        timeout: 180,
        retry_times: 3,
        enabled: true,
        description: '',
        model_category: '',
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      },
      {
        provider: 'mimo',
        model_name: 'mimo-v2.5-pro',
        model_display_name: 'mimo-v2.5-pro',
        api_key: '',
        api_base: 'https://token-plan-cn.xiaomimimo.com/v1',
        max_tokens: 4000,
        temperature: 0.5,
        timeout: 180,
        retry_times: 3,
        enabled: true,
        description: '',
        model_category: '',
        custom_endpoint: null,
        priority: 0,
        supports_tool_calling: true
      }
    ],
    default_llm: 'Qwen/Qwen3-8B',
    // 数据源配置（与生产数据库一致，API密钥已移除）
    data_source_configs: [
      {
        name: 'Tushare',
        type: 'tushare',
        api_key: '',
        api_secret: '',
        endpoint: 'http://api.tushare.pro',
        timeout: 30,
        rate_limit: 200,
        enabled: true,
        priority: 5,
        config_params: {},
        description: 'Tushare专业金融数据接口',
        market_categories: ['a_shares', 'hk_stocks', 'us_stocks'],
        display_name: 'Tushare',
        provider: null,
        created_at: new Date(),
        updated_at: new Date()
      },
      {
        name: 'baostock',
        type: 'baostock',
        api_key: '',
        api_secret: '',
        endpoint: null,
        timeout: 30,
        rate_limit: 100,
        enabled: false,
        priority: 1,
        config_params: {},
        description: null,
        market_categories: ['a_shares'],
        display_name: 'BaoStock',
        provider: 'baostock',
        created_at: new Date(),
        updated_at: new Date()
      },
      {
        name: 'binance',
        type: 'binance',
        api_key: '',
        api_secret: '',
        endpoint: 'https://api.binance.com',
        timeout: 8,
        rate_limit: 1200,
        enabled: true,
        priority: 1,
        config_params: {
          backup_urls: [
            'https://api1.binance.com',
            'https://api2.binance.com',
            'https://api3.binance.com',
            'https://data-api.binance.vision'
          ]
        },
        description: 'Binance 数字货币交易所数据',
        market_categories: ['crypto'],
        display_name: 'Binance',
        provider: 'binance',
        created_at: new Date(),
        updated_at: new Date()
      },
      {
        name: 'finnhub',
        type: 'finnhub',
        api_key: '',
        api_secret: '',
        endpoint: 'https://finnhub.io/api/v1',
        timeout: 30,
        rate_limit: 100,
        enabled: true,
        priority: 0,
        config_params: {},
        description: '',
        market_categories: ['crypto'],
        display_name: 'Finnhub',
        provider: '',
        created_at: new Date(),
        updated_at: new Date()
      }
    ],
    default_data_source: 'AKShare',
    // 数据库配置
    database_configs: [
      {
        name: 'MongoDB主库',
        type: 'mongodb',
        host: 'localhost',
        port: 27017,
        username: null,
        password: null,
        database: 'tradingagents',
        connection_params: {},
        pool_size: 10,
        max_overflow: 20,
        enabled: true,
        description: 'MongoDB主数据库'
      },
      {
        name: 'Redis缓存',
        type: 'redis',
        host: 'localhost',
        port: 6379,
        username: null,
        password: null,
        database: '0',
        connection_params: {},
        pool_size: 10,
        max_overflow: 20,
        enabled: true,
        description: 'Redis缓存数据库'
      }
    ],
    // 系统设置（完整配置）
    system_settings: {
      project_dir: '/Users/khye/project/AI/TradingAgents-CN/tradingagents',
      results_dir: './results',
      data_dir: '/Users/khye/Documents/TradingAgents/data',
      data_cache_dir: '/Users/khye/project/AI/TradingAgents-CN/tradingagents/dataflows/data_cache',
      llm_provider: 'qwen',
      deep_think_llm: 'Qwen/Qwen3-8B',
      quick_think_llm: 'Qwen/Qwen3-8B',
      backend_url: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
      max_debate_rounds: 1,
      max_risk_discuss_rounds: 1,
      max_recur_limit: 100,
      online_tools: true,
      online_news: true,
      realtime_data: false,
      memory_enabled: true,
      quick_api_key: 'your-qwen-api-key',
      deep_api_key: 'your-qwen-api-key',
      quick_interface_type: 'openai',
      deep_interface_type: 'openai',
      selected_analysts: ['market', 'fundamentals'],
      debug: false,
      research_depth: '快速',
      quick_model_config: {
        provider: 'qwen',
        max_tokens: 4000,
        temperature: 0.7,
        timeout: 180,
        retry_times: 3,
        api_base: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        api_key: 'your-qwen-api-key'
      },
      deep_model_config: {
        provider: 'qwen',
        max_tokens: 4000,
        temperature: 0.7,
        timeout: 180,
        retry_times: 3,
        api_base: 'https://dashscope.aliyuncs.com/compatible-mode/v1',
        api_key: 'your-qwen-api-key'
      },
      max_concurrent_tasks: 3,
      default_analysis_timeout: 300,
      enable_cache: true,
      cache_ttl: 3600,
      log_level: 'INFO',
      enable_monitoring: true,
      worker_heartbeat_interval_seconds: 30,
      queue_poll_interval_seconds: 1,
      queue_cleanup_interval_seconds: 60,
      sse_poll_timeout_seconds: 1,
      sse_heartbeat_interval_seconds: 10,
      sse_task_max_idle_seconds: 300,
      sse_batch_poll_interval_seconds: 2,
      sse_batch_max_idle_seconds: 600,
      ta_hk_min_request_interval_seconds: 2,
      ta_hk_timeout_seconds: 60,
      ta_hk_max_retries: 3,
      ta_hk_rate_limit_wait_seconds: 60,
      ta_hk_cache_ttl_seconds: 86400,
      ta_use_app_cache: false,
      ta_china_min_api_interval_seconds: 0.5,
      ta_us_min_api_interval_seconds: 1,
      ta_google_news_sleep_min_seconds: 2,
      ta_google_news_sleep_max_seconds: 6,
      app_timezone: 'Asia/Shanghai',
      quick_analysis_model: 'Qwen/Qwen3-8B',
      deep_analysis_model: 'Qwen/Qwen3-8B',
      default_provider: 'siliconflow',
      market_validation_rules: {
        a_shares: {
          pattern: '^\\d{6}$',
          hint: '6位数字，如 000001、600519',
          normalize: 'zfill_6'
        },
        us_stocks: {
          pattern: '^[A-Z]{1,5}$',
          hint: '1-5位字母，如 AAPL、TSLA',
          normalize: 'upper'
        },
        hk_stocks: {
          pattern: '^\\d{4,5}$',
          hint: '4-5位数字，如 0700、9988',
          normalize: 'zfill_5'
        },
        crypto: {
          pattern: '^[A-Z0-9]{1,20}(USDT|USD)$',
          hint: '如 BTCUSDT、ETHUSDT',
          normalize: 'crypto_pair'
        }
      },
      default_scheduled_task_model: 'mimo-v2.5',
      analysis_params: {
        quick_analysis: {
          enable_thinking: false,
          thinking_mode: 'disabled',
          thinking_budget_tokens: 2048,
          thinking_effort: 'medium',
          reasoning_effort: 'medium'
        },
        deep_analysis: {
          enable_thinking: true,
          thinking_mode: 'adaptive',
          thinking_budget_tokens: 4096,
          thinking_effort: 'high',
          reasoning_effort: 'high'
        },
        sentiment_analysis: {
          enable_thinking: false,
          thinking_mode: 'disabled',
          thinking_budget_tokens: 2048,
          thinking_effort: 'medium',
          reasoning_effort: 'medium'
        },
        technical_analysis: {
          enable_thinking: false,
          thinking_mode: 'disabled',
          thinking_budget_tokens: 2048,
          thinking_effort: 'medium',
          reasoning_effort: 'medium'
        }
      }
    },
    created_at: new Date(),
    updated_at: new Date(),
    created_by: null,
    updated_by: null,
    version: 1,
    is_active: true
  });
  print('✅ 默认系统配置创建成功');
  print('   - LLM配置: 12个模型（与生产环境一致）');
  print('   - 数据源配置: 4个数据源（与生产环境一致）');
  print('   - 系统设置: 完整配置已初始化');
  print('   ⚠️  所有API密钥已清空，请在Web界面重新配置');
} catch (e) {
  print('⚠️  系统配置可能已存在: ' + e.message);
}

// ===== 验证 =====

print('\n🔍 验证数据库初始化...\n');

var collections = db.getCollectionNames();
print('集合数量: ' + collections.length);

var indexes = 0;
collections.forEach(function(collName) {
  indexes += db.getCollection(collName).getIndexes().length;
});
print('索引数量: ' + indexes);

var llmProviderCount = db.llm_providers.countDocuments();
var subscriptionPlanCount = db.subscription_plans.countDocuments();
var rbacRoleCount = db.rbac_roles.countDocuments();
var rbacPermissionCount = db.rbac_permissions.countDocuments();
var systemMenuCount = db.system_menus.countDocuments();
var marketCategoryCount = db.market_categories.countDocuments();
var datasourceGroupingCount = db.datasource_groupings.countDocuments();
var userCount = db.users.countDocuments();
var configCount = db.system_configs.countDocuments();

print('LLM提供商数量: ' + llmProviderCount);
print('订阅计划数量: ' + subscriptionPlanCount);
print('RBAC角色数量: ' + rbacRoleCount);
print('RBAC权限数量: ' + rbacPermissionCount);
print('系统菜单数量: ' + systemMenuCount);
print('市场分类数量: ' + marketCategoryCount);
print('数据源分组数量: ' + datasourceGroupingCount);
print('用户数量: ' + userCount);
print('系统配置数量: ' + configCount);

print('\n========================================');
print('✅ TradingAgents数据库初始化完成！');
print('========================================');
print('数据库: tradingagents');
print('用户: tradingagents / tradingagents123');
print('默认管理员: admin / admin123');
print('----------------------------------------');
print('集合数: ' + collections.length);
print('索引数: ' + indexes);
print('LLM提供商: ' + llmProviderCount);
print('订阅计划: ' + subscriptionPlanCount);
print('RBAC角色: ' + rbacRoleCount);
print('RBAC权限: ' + rbacPermissionCount);
print('系统菜单: ' + systemMenuCount);
print('市场分类: ' + marketCategoryCount);
print('数据源分组: ' + datasourceGroupingCount);
print('========================================');

