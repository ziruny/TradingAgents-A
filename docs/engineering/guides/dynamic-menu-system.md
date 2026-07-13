# 动态菜单系统

## 当前实现

- 菜单数据存储在 MongoDB `system_menus`。
- 后端通过 `sync_menus.py` 和 `rbac_service.py` 维护菜单定义。
- 前端通过 `/api/rbac/my-menus` 动态加载菜单树。

## 排序规则

- 菜单展示顺序应由后端 `sort_order` 驱动。
- 如果前端显示顺序异常，优先检查数据库中的 `sort_order`、接口返回顺序和前端 menu store 是否再次重排。

## 修改菜单时必须同步

1. `scripts/sync_menus.py`
2. `app/services/core/rbac_service.py`
3. 如有旧菜单索引，还要处理兼容迁移

## 注意事项

- `sidebarMenu` 之类前端路由注册文件不是最终菜单真源。
- `parent_id` 在数据库是 ObjectId，接口返回前要转成字符串。
