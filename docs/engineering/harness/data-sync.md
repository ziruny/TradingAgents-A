# 数据同步 Harness

## 场景分层

### Smoke

- 指定交易日同步

### Fallback

- Provider fallback

### Recovery

- 缺失日期回补

### Stability

- 重复运行幂等性检查

## 核心断言

- 数据成功落库
- 只更新接口负责的字段
- 不用空值覆盖现有数据
- `daily` 全覆盖不写 `daily_basic` 字段
- `daily_basic` 全覆盖不写 `daily` 价格字段
- `adj_factor` 只写 `adj_factor` 和 `adj_updated_at`，不写价格或估值字段
- 全覆盖仍是局部 `$set` 更新，不是整文替换
