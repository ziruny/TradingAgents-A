from __future__ import annotations

import json
from datetime import datetime
from app.utils.timezone import now_utc_naive
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from pymongo import ReturnDocument

from app.core.database import get_mongo_db
from app.models.rbac import (
    PermissionCreateRequest,
    PermissionDoc,
    RoleCreateRequest,
    RoleDoc,
    RoleUpdateRequest,
    MenuCreateRequest,
    MenuUpdateRequest,
    MenuDoc,
)


class RBACService:
    permissions_collection = "rbac_permissions"
    roles_collection = "rbac_roles"
    user_roles_collection = "rbac_user_roles"
    menus_collection = "system_menus"

    async def list_permissions(self, *, limit: int = 500) -> List[PermissionDoc]:
        db = get_mongo_db()
        col = db[self.permissions_collection]
        cursor = col.find({}).sort("code", 1).limit(int(limit))
        items: List[PermissionDoc] = []
        async for doc in cursor:
            doc["_id"] = str(doc.get("_id"))
            items.append(PermissionDoc(**doc))
        return items

    async def upsert_permission(self, req: PermissionCreateRequest) -> PermissionDoc:
        db = get_mongo_db()
        col = db[self.permissions_collection]
        now = now_utc_naive()

        doc = await col.find_one_and_update(
            {"code": str(req.code)},
            {
                "$set": {
                    "code": str(req.code),
                    "name": str(req.name),
                    "description": str(req.description) if req.description is not None else None,
                    "updated_at": now,
                },
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        doc["_id"] = str(doc.get("_id"))
        return PermissionDoc(**doc)

    async def list_roles(self, *, limit: int = 500) -> List[RoleDoc]:
        db = get_mongo_db()
        col = db[self.roles_collection]
        cursor = col.find({}).sort("code", 1).limit(int(limit))
        items: List[RoleDoc] = []
        async for doc in cursor:
            doc["_id"] = str(doc.get("_id"))
            items.append(RoleDoc(**doc))
        return items

    async def create_role(self, req: RoleCreateRequest) -> RoleDoc:
        db = get_mongo_db()
        col = db[self.roles_collection]

        existing = await col.find_one({"code": str(req.code)})
        if existing:
            raise ValueError("role code already exists")

        now = now_utc_naive()
        doc: Dict[str, Any] = {
            "code": str(req.code),
            "name": str(req.name),
            "description": str(req.description) if req.description is not None else None,
            "permission_codes": list(req.permission_codes or []),
            "created_at": now,
            "updated_at": now,
        }
        res = await col.insert_one(doc)
        doc["_id"] = str(res.inserted_id)
        return RoleDoc(**doc)

    async def upsert_role(self, req: RoleCreateRequest) -> RoleDoc:
        db = get_mongo_db()
        col = db[self.roles_collection]
        now = now_utc_naive()

        doc = await col.find_one_and_update(
            {"code": str(req.code)},
            {
                "$set": {
                    "code": str(req.code),
                    "name": str(req.name),
                    "description": str(req.description) if req.description is not None else None,
                    "permission_codes": list(req.permission_codes or []),
                    "updated_at": now,
                },
                "$setOnInsert": {"created_at": now},
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        doc["_id"] = str(doc.get("_id"))
        return RoleDoc(**doc)

    async def update_role(self, role_code: str, req: RoleUpdateRequest) -> Optional[RoleDoc]:
        db = get_mongo_db()
        col = db[self.roles_collection]

        update: Dict[str, Any] = {"updated_at": now_utc_naive()}
        if req.name is not None:
            update["name"] = str(req.name)
        if req.description is not None:
            update["description"] = str(req.description)
        if req.permission_codes is not None:
            update["permission_codes"] = list(req.permission_codes)

        doc = await col.find_one_and_update(
            {"code": str(role_code)},
            {"$set": update},
            return_document=ReturnDocument.AFTER,
        )
        if not doc:
            return None
        doc["_id"] = str(doc.get("_id"))
        return RoleDoc(**doc)

    async def set_user_roles(self, *, user_id: str, role_codes: List[str]) -> Dict[str, Any]:
        db = get_mongo_db()
        col = db[self.user_roles_collection]

        uid = str(user_id)
        now = now_utc_naive()

        await col.delete_many({"user_id": uid})

        unique_roles = sorted({str(r) for r in (role_codes or []) if str(r).strip()})
        if unique_roles:
            await col.insert_many(
                [{"user_id": uid, "role_code": rc, "created_at": now} for rc in unique_roles]
            )

        return {"user_id": uid, "role_codes": unique_roles}

    async def list_user_roles(self, *, user_id: str) -> List[str]:
        db = get_mongo_db()
        col = db[self.user_roles_collection]

        cursor = col.find({"user_id": str(user_id)}).sort("role_code", 1)
        role_codes: List[str] = []
        async for doc in cursor:
            rc = str(doc.get("role_code") or "").strip()
            if rc:
                role_codes.append(rc)
        return role_codes

    async def get_permissions_for_user(self, *, user: dict) -> Set[str]:
        if user.get("is_admin"):
            return {"*"}

        user_id = str(user.get("id") or user.get("user_id") or "")
        if not user_id:
            return set()

        role_codes = await self.list_user_roles(user_id=user_id)
        if not role_codes:
            return set()

        db = get_mongo_db()
        roles_col = db[self.roles_collection]

        perms: Set[str] = set()
        cursor = roles_col.find({"code": {"$in": list(role_codes)}})
        async for role_doc in cursor:
            for p in role_doc.get("permission_codes") or []:
                if p:
                    perms.add(str(p))
        return perms

    async def bootstrap_defaults(self) -> Dict[str, Any]:
        permissions: List[PermissionCreateRequest] = []

        registry_path = Path(__file__).resolve().parents[2] / "shared" / "module_registry.json"
        registry: Dict[str, Any] = {}
        if registry_path.exists():
            try:
                registry = json.loads(registry_path.read_text(encoding="utf-8"))
            except Exception:
                registry = {}

        # Admin module permissions
        for m in (registry.get("adminModules") or []):
            code = str(m.get("permissionManage") or "").strip()
            title = str(m.get("title") or "").strip()
            if not code or not title:
                continue
            permissions.append(
                PermissionCreateRequest(
                    code=code,
                    name=title,
                    description=str(m.get("description") or "").strip() or None,
                )
            )

        # App-level permissions (for menu/route gating)
        for p in (registry.get("appPermissions") or []):
            code = str(p.get("code") or "").strip()
            name = str(p.get("name") or "").strip()
            if not code or not name:
                continue
            permissions.append(
                PermissionCreateRequest(
                    code=code,
                    name=name,
                    description=str(p.get("description") or "").strip() or None,
                )
            )

        # Backward-compatible fallback (in case registry file is missing)
        if not permissions:
            permissions = [
                PermissionCreateRequest(code="admin.rbac.manage", name="RBAC 管理", description="角色/权限/用户角色管理"),
                PermissionCreateRequest(code="admin.subscription.manage", name="订阅管理", description="订阅开通/编辑/查看"),
                PermissionCreateRequest(code="admin.subscription_plan.manage", name="套餐管理", description="套餐模板管理"),
                PermissionCreateRequest(code="admin.quota.manage", name="额度管理", description="额度预扣/修复/日志"),
                PermissionCreateRequest(code="admin.config.manage", name="系统配置管理", description="系统配置与摘要"),
                PermissionCreateRequest(code="app.dashboard.access", name="仪表板访问", description="访问仪表板"),
                PermissionCreateRequest(code="app.analysis.access", name="交易分析访问", description="访问交易分析（单股/批量）"),
                PermissionCreateRequest(code="app.stocks.access", name="股票数据访问", description="访问股票基础信息/行情/市场数据查询"),
                PermissionCreateRequest(code="app.reports.access", name="分析报告访问", description="访问分析报告"),
                PermissionCreateRequest(code="app.tasks.access", name="任务中心访问", description="访问任务中心"),
                PermissionCreateRequest(code="app.favorites.access", name="自选股访问", description="访问我的自选股"),
                PermissionCreateRequest(code="app.paper.access", name="模拟交易访问", description="访问模拟交易"),
                PermissionCreateRequest(code="app.settings.access", name="设置访问", description="访问设置页面"),
                PermissionCreateRequest(code="app.about.access", name="关于访问", description="访问关于页面"),
            ]

        created_permissions: List[PermissionDoc] = []
        for p in permissions:
            created_permissions.append(await self.upsert_permission(p))

        admin_role = await self.upsert_role(
            RoleCreateRequest(
                code="admin",
                name="管理员",
                description="系统管理员（RBAC 管理与后台运维）",
                permission_codes=[p.code for p in permissions],
            )
        )

        return {
            "permissions": [p.model_dump(by_alias=True) for p in created_permissions],
            "roles": [admin_role.model_dump(by_alias=True)],
        }


    # 菜单管理方法
    async def create_menu(self, req: MenuCreateRequest) -> MenuDoc:
        print(f"🔧 创建菜单请求: {req}")
        db = get_mongo_db()
        col = db[self.menus_collection]
        print(f"🔧 使用集合: {self.menus_collection}")

        # 检查index是否已存在（允许更新）
        existing = await col.find_one({"index": str(req.index)})
        if existing:
            # 如果是新建操作但已存在，则抛出异常
            raise ValueError("menu index already exists")

        now = now_utc_naive()
        doc: Dict[str, Any] = {
            "title": str(req.title),
            "index": str(req.index),
            "icon": req.icon,
            "type": str(req.type),
            "path": req.path,
            "parent_id": req.parent_id,
            "permissions": list(req.permissions or []),
            "sort_order": int(req.sort_order),
            "is_hidden": bool(req.is_hidden),
            "is_enabled": bool(req.is_enabled),
            "created_at": now,
            "updated_at": now,
        }
        print(f"🔧 准备插入的文档: {doc}")
        res = await col.insert_one(doc)
        
        # 创建 MenuDoc 实例时正确处理 _id 字段
        menu_data = doc.copy()
        menu_data["id"] = str(res.inserted_id)  # 使用 id 字段而不是 _id
        # 移除可能存在的 _id 字段，避免冲突
        if "_id" in menu_data:
            del menu_data["_id"]
        
        menu_doc = MenuDoc(**menu_data)
        print(f"✅ 菜单插入成功，ID: {menu_doc.id}")
        return menu_doc

    async def update_menu(self, menu_id: str, req: MenuUpdateRequest) -> Optional[MenuDoc]:
        db = get_mongo_db()
        col = db[self.menus_collection]

        update: Dict[str, Any] = {"updated_at": now_utc_naive()}
        if req.title is not None:
            update["title"] = str(req.title)
        if req.icon is not None:
            update["icon"] = req.icon
        if req.type is not None:
            update["type"] = str(req.type)
        if req.path is not None:
            update["path"] = req.path
        if req.parent_id is not None:
            update["parent_id"] = req.parent_id
        if req.permissions is not None:
            update["permissions"] = list(req.permissions)
        if req.sort_order is not None:
            update["sort_order"] = int(req.sort_order)
        if req.is_hidden is not None:
            update["is_hidden"] = bool(req.is_hidden)
        if req.is_enabled is not None:
            update["is_enabled"] = bool(req.is_enabled)

        # 将字符串ID转换为ObjectId进行查询
        from bson import ObjectId
        
        try:
            object_id = ObjectId(menu_id)
        except Exception:
            return None
            
        doc = await col.find_one_and_update(
            {"_id": object_id},
            {"$set": update},
            return_document=ReturnDocument.AFTER,
        )
        if not doc:
            return None
        doc["_id"] = str(doc.get("_id"))
        return MenuDoc(**doc)

    async def delete_menu(self, menu_id: str) -> bool:
        db = get_mongo_db()
        col = db[self.menus_collection]
        
        # 将字符串ID转换为ObjectId进行查询
        from bson import ObjectId
        
        try:
            object_id = ObjectId(menu_id)
        except Exception:
            return False
        
        # 删除菜单及其子菜单
        result = await col.delete_many({
            "$or": [
                {"_id": object_id},
                {"parent_id": menu_id}  # parent_id 是字符串，保持原样
            ]
        })
        return result.deleted_count > 0

    async def list_menus(self, *, include_hidden: bool = False, include_disabled: bool = False) -> List[MenuDoc]:
        db = get_mongo_db()
        col = db[self.menus_collection]
        
        filter_query = {}
        
        # 如果不包含禁用的菜单，只显示启用的
        if not include_disabled:
            filter_query["is_enabled"] = True
            
        if not include_hidden:
            filter_query["is_hidden"] = False
        
        cursor = col.find(filter_query).sort("sort_order", 1).sort("created_at", 1)
        items: List[MenuDoc] = []
        async for doc in cursor:
            doc["_id"] = str(doc.get("_id"))
            items.append(MenuDoc(**doc))
        return items

    async def get_user_menus(self, user: dict) -> List[MenuDoc]:
        # 获取用户权限
        perms = await self.get_permissions_for_user(user=user)
        if "*" in perms:
            # 管理员返回所有启用菜单
            return await self.list_menus(include_hidden=False)
        
        # 获取用户有权限的菜单
        db = get_mongo_db()
        col = db[self.menus_collection]
        
        cursor = col.find({
            "is_enabled": True,
            "is_hidden": False,
            "$or": [
                {"permissions": {"$in": list(perms)}},
                {"permissions": {"$size": 0}}  # 无权限要求的菜单
            ]
        }).sort("sort_order", 1).sort("created_at", 1)
        
        items: List[MenuDoc] = []
        async for doc in cursor:
            doc["_id"] = str(doc.get("_id"))
            items.append(MenuDoc(**doc))
        return items

    async def build_menu_tree(self, menus: List[MenuDoc]) -> List[MenuDoc]:
        """构建菜单树形结构"""
        menu_dict = {menu.id: menu for menu in menus}
        root_menus = []
        
        for menu in menus:
            if menu.parent_id and menu.parent_id in menu_dict:
                parent = menu_dict[menu.parent_id]
                if not hasattr(parent, 'children'):
                    parent.children = []
                parent.children.append(menu)
            else:
                root_menus.append(menu)

        def _sort_key(menu: MenuDoc):
            return (int(menu.sort_order or 0), str(menu.title or ""))

        for menu in menu_dict.values():
            if getattr(menu, "children", None):
                menu.children.sort(key=_sort_key)

        root_menus.sort(key=_sort_key)
        return root_menus

    async def bootstrap_menus(self) -> Dict[str, Any]:
        """从sidebarMenu.ts初始化菜单数据"""
        try:
            # 读取sidebarMenu.ts文件
            sidebar_menu_path = Path(__file__).resolve().parents[3] / "frontend" / "src" / "constants" / "sidebarMenu.ts"
            if not sidebar_menu_path.exists():
                return {"message": f"sidebarMenu.ts file not found at {sidebar_menu_path}"}
            
            # 读取文件内容
            content = sidebar_menu_path.read_text(encoding="utf-8")
            print(f"📄 读取文件内容长度: {len(content)} 字符")
            print(f"📄 文件前200字符: {content[:200]}")
            
            # 暂时跳过解析，直接使用硬编码菜单数据
            print("⚠️  跳过解析，使用硬编码菜单数据")
            
            # 这里应该解析JSON，但由于是TypeScript文件，我们手动创建菜单数据
            # 为了演示，我们创建基本的菜单结构
            created_menus = []
            
            # 先清除现有菜单
            db = get_mongo_db()
            col = db[self.menus_collection]
            
            print(f"🗑️  清除现有菜单，集合: {self.menus_collection}")
            delete_result = await col.delete_many({})
            print(f"🗑️  删除了 {delete_result.deleted_count} 个现有菜单")
            
            # 扁平菜单结构
            root_menus = [
                {"title": "仪表板", "index": "/dashboard", "icon": "Odometer", "type": "item", "path": "/views/Dashboard/index.vue", "permissions": ["app.dashboard.access"], "sort_order": 1},
                {"title": "热点捕捉", "index": "/hot-spot", "icon": "TrendCharts", "type": "item", "path": "/views/HotSpot/index.vue", "permissions": ["app.hot_spot.access"], "sort_order": 2},
                {"title": "智能投研", "index": "/research-assistant", "icon": "ChatDotRound", "type": "item", "permissions": ["app.research.access"], "sort_order": 3},
                {"title": "我的自选股", "index": "/favorites", "icon": "Star", "type": "item", "path": "/views/Favorites/index.vue", "permissions": ["app.favorites.access"], "sort_order": 4},
                {"title": "模拟交易", "index": "/paper", "icon": "CreditCard", "type": "item", "path": "/views/Paper/index.vue", "permissions": ["app.paper.access"], "sort_order": 5},
                {"title": "设置", "index": "/settings", "icon": "Setting", "type": "group", "permissions": ["app.settings.access"], "sort_order": 10},
            ]

            # 子菜单（仅设置保留子菜单）
            child_menus = [
                # 设置子菜单
                {"title": "个人设置", "index": "/settings/personal", "icon": "User", "type": "item", "permissions": ["app.settings.personal.access"], "sort_order": 1, "parent_title": "设置"},
                {"title": "配置管理", "index": "/settings/config", "icon": "", "type": "item", "permissions": ["admin.config.manage"], "sort_order": 2, "parent_title": "设置"},
                {"title": "缓存管理", "index": "/settings/cache", "icon": "", "type": "item", "permissions": ["admin.config.manage"], "sort_order": 3, "parent_title": "设置"},
                {"title": "用户管理", "index": "/settings/users", "icon": "", "type": "item", "permissions": ["admin.user.manage"], "sort_order": 4, "parent_title": "设置"},
                {"title": "订阅管理", "index": "/settings/subscriptions", "icon": "", "type": "item", "permissions": ["admin.subscription.manage"], "sort_order": 5, "parent_title": "设置"},
                {"title": "RBAC管理", "index": "/settings/rbac", "icon": "", "type": "item", "permissions": ["admin.rbac.manage"], "sort_order": 6, "parent_title": "设置"},
                {"title": "菜单管理", "index": "/settings/menus", "icon": "", "type": "item", "permissions": ["admin.rbac.manage"], "sort_order": 7, "parent_title": "设置"},
                {"title": "数据库管理", "index": "/settings/database", "icon": "", "type": "item", "permissions": ["admin.database.manage"], "sort_order": 8, "parent_title": "设置"},
                {"title": "操作日志", "index": "/settings/logs", "icon": "", "type": "item", "permissions": ["admin.logs.view"], "sort_order": 9, "parent_title": "设置"},
                {"title": "系统日志", "index": "/settings/system-logs", "icon": "", "type": "item", "permissions": ["admin.logs.view"], "sort_order": 10, "parent_title": "设置"},
                {"title": "多数据源同步", "index": "/settings/sync", "icon": "", "type": "item", "permissions": ["admin.sync.manage"], "sort_order": 11, "parent_title": "设置"},
                {"title": "定时任务", "index": "/settings/scheduler", "icon": "", "type": "item", "permissions": ["admin.scheduler.manage"], "sort_order": 12, "parent_title": "设置"},
            ]
            
            # 创建菜单映射
            menu_map = {}
            
            # 插入根菜单
            for menu_data in root_menus:
                try:
                    print(f"📝 创建根菜单: {menu_data['title']}")
                    menu_req = MenuCreateRequest(**menu_data)
                    created_menu = await self.create_menu(menu_req)
                    menu_map[menu_data["title"]] = created_menu.id
                    created_menus.append(created_menu.model_dump(by_alias=True))
                    print(f"✅ 根菜单创建成功: {menu_data['title']}, ID: {created_menu.id}")
                except Exception as e:
                    print(f"Error creating root menu {menu_data['title']}: {e}")
            
            # 插入子菜单
            for menu_data in child_menus:
                try:
                    parent_title = menu_data.get("parent_title")  # 使用get而不是pop
                    print(f"🔍 查找父菜单: {parent_title}")
                    print(f"🔍 当前menu_map键: {list(menu_map.keys())}")
                    if parent_title and parent_title in menu_map:
                        menu_data_copy = menu_data.copy()  # 创建副本避免修改原数据
                        menu_data_copy["parent_id"] = menu_map[parent_title]
                        
                        print(f"📝 创建子菜单: {menu_data_copy['title']}, 父菜单: {parent_title}, 父ID: {menu_map[parent_title]}")
                        menu_req = MenuCreateRequest(**menu_data_copy)
                        created_menu = await self.create_menu(menu_req)
                        created_menus.append(created_menu.model_dump(by_alias=True))
                        print(f"✅ 子菜单创建成功: {menu_data_copy['title']}, ID: {created_menu.id}")
                    else:
                        print(f"⚠️  跳过子菜单 {menu_data['title']}: 找不到父菜单 '{parent_title}'")
                except Exception as e:
                    print(f"Error creating child menu {menu_data['title']}: {e}")
            
            return {
                "message": "Menu bootstrap completed",
                "created_count": len(created_menus),
                "menus": created_menus
            }
            
        except Exception as e:
            import traceback
            error_msg = f"Menu bootstrap failed: {str(e)}\n{traceback.format_exc()}"
            print(error_msg)
            return {"message": error_msg}


rbac_service = RBACService()
