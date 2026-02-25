# AI Assistant v0.4.0 发布统计报告

- 版本：`v0.4.0`
- 统计日期：2026-02-25
- 统计基线：发布前工作区（含本次发布文档与版本号更新）
- 测试执行环境：`./venv/bin/pytest`，Python `3.13.7`

## 代码统计

### 源码（`src/`）

- Python 文件数：`50`
- 代码总行数：`6,020`

### 测试（`tests/`）

- 测试文件数：`35`
- 测试代码行数：`5,666`

### 合计（`src/` + `tests/`）

- Python 文件总数：`85`
- 代码总行数：`11,686`

## 测试统计

- 全量测试结果：`364 passed`
- 测试警告：`7`（`pytest.mark.timeout` 未注册告警，不影响通过）
- 测试耗时：`7.30s`
- 覆盖率（`pytest --cov=src`）：`85%`（`TOTAL 2649 / miss 409`）

### 覆盖率摘要（关键模块示例）

- `src/api/routes.py`：`88%`
- `src/api/audit.py`：`88%`
- `src/agent/core.py`：`83%`
- `src/agent/session_store.py`：`84%`
- `src/memory/manager.py`：`99%`

## Commit 统计

### v0.4.0 开发区间（`c272a16^..45f9a66`）

- Commit 数量：`20`
- 时间范围：`2026-02-20` 至 `2026-02-25`
- 主要主题：企业安全增强、测试稳定性、CI/覆盖率、可观测性、P0-P3 交付

### 仓库总体（截至发布前）

- 总 Commit 数：`28`

## 贡献者统计

### v0.4.0 开发区间

- `Clawdbot <clawdbot@openclaw.ai>`：`20 commits`

### 仓库总体（截至发布前）

- `Clawdbot <clawdbot@openclaw.ai>`：`28 commits`

## 统计命令（复现）

```bash
./venv/bin/pytest --cov=src tests/ -q
rg --files src -g '*.py' | wc -l
rg --files src -g '*.py' | xargs wc -l | tail -1
rg --files tests -g '*.py' | wc -l
rg --files tests -g '*.py' | xargs wc -l | tail -1
git rev-list --count c272a16^..HEAD
git shortlog -sne c272a16^..HEAD
```
