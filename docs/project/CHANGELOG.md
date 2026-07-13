# 变更日志

本文档记录 TradingAgents 项目的所有重要变更。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [未发布] - 2026-01-27

### 清理和优化

本次更新主要进行了大规模的项目清理和目录结构优化，提升项目可维护性。

#### 文档清理
- 删除 556 个临时、重复、过时的文档（减少 97.7%）
- 保留 13 个核心文档（前端引用的学习文档和论文）
- 备份历史文档到 `data/archives/docs_backup_20260127/`
- 更新 `docs/README.md` 提供文档导航

#### 脚本整理
- 删除 `scripts_bak/` 目录（391个临时脚本，3.7MB）
- 整合 `app/scripts/` 到 `scripts/`
- 添加 3 个项目维护工具：
  - `check_version_consistency.py` - 版本一致性检查
  - `cleanup_unnecessary_dirs.py` - 清理不必要的目录
  - `update_data_source_references.py` - 更新数据源引用
- 更新 `scripts/README.md` 添加详细说明

#### 依赖配置统一
- 删除已弃用的 `requirements.txt`
- 保留 `pyproject.toml`（主配置）和 `requirements-lock.txt`（锁定版本）
- 统一依赖管理

#### 临时文件清理
- 删除 `error.log` (43 KB)
- 归档 `eval_results/` (2.0 MB) 到 `data/archives/eval_results_backup_20260127/`
- 归档 `results/` (2.9 MB) 到 `data/archives/results_backup_20260127/`
- 清理所有 `__pycache__/` 目录
- 清理所有 `.pyc` 文件
- 清理 `.pytest_cache/` 目录
- 清理 `examples/__pycache__/` 和 `examples/logs/`
- 保留 `eval_results/` 空目录（代码需要）
- 释放约 5 MB 空间

#### 目录结构优化
- 保留 `cli/` 和 `examples/` 在项目根目录
- 整合 `utils/` 目录：
  - 移动 3 个维护脚本到 `scripts/`
  - 移动 `data_config.py` 到 `tradingagents/utils/`
  - 删除临时文档
- 迁移 `shared/module_registry.json` 到 `config/`
- 删除 `utils/` 和 `shared/` 目录
- 更新导入路径：
  - `tradingagents/dataflows/providers/hk/improved_hk.py`

#### 验证与测试
- 验证导入路径正确
- 验证 Python 语法正确
- 验证文件移动正确
- 验证目录清理完成
- 创建快速验证脚本 `.kiro/specs/version-next/quick-verification.sh`

#### 文档更新
- 更新 `README.md` 添加项目介绍和目录结构说明
- 创建 `CHANGELOG.md` 记录变更
- 更新 `scripts/README.md` 添加新脚本说明

### 统计数据

- 文档: 569个 → 13个 (-97.7%)
- 脚本: 404个 → 15个 (-96.3%)
- 根目录混乱: 2个目录 → 0个 (-100%)
- 释放空间: 约 10 MB+

### 影响

- ✅ 无功能影响
- ✅ 项目结构更清晰
- ✅ 更容易维护
- ✅ 更友好的新手体验

### 备份位置

- 文档: `data/archives/docs_backup_20260127/`
- eval_results: `data/archives/eval_results_backup_20260127/`
- results: `data/archives/results_backup_20260127/`

---

## 历史版本

历史版本的变更日志已归档到 `data/archives/docs_backup_20260127/docs/releases/`。

