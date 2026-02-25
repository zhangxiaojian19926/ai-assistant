# AI Assistant v0.4.0 发布报告

- 版本号：`v0.4.0`
- 发布级别：企业级生产就绪版本（Enterprise Production Ready）
- 发布日期：2026-02-25
- 发布范围：覆盖企业化改造 P0-P3 阶段成果，并包含前置 Phase 1-5 能力增强

## 发布摘要

`v0.4.0` 标志项目从“企业安全版”升级为“企业级生产就绪版本”。本次发布完成了生产安全加固、性能门禁落地、会话与审计能力增强、API 模块化重构、告警与仪表板补齐、nightly 性能门禁与发布自动化等关键工作，为企业环境部署、运维和持续发布提供了完整基础设施。

发布前验证结果：全量测试 `364 passed`，`pytest --cov=src` 覆盖率 `85%`。

## P0-P3 阶段改动汇总

### P0（生产安全修复）

- P0.1：移除生产环境 `docker.sock` 挂载，降低宿主机逃逸与提权风险
- P0.2：增强审计日志敏感字段脱敏（覆盖更多敏感键值）
- P0.3：生产环境错误响应保护，避免泄露内部异常细节

### P1（文档与基线完善）

- 更新 `README.md` 项目统计与企业级特性说明
- 新增 `docs/PERFORMANCE_GATES.md`，规范 benchmark / stress / SLA 门禁执行方式
- 补充发布前后验证所需的性能门禁说明与示例工作流

### P2（能力增强与架构整理）

- P2.1：新增 Redis 会话存储（含内存回退机制）
- P2.2：新增异步批量审计日志写入能力，降低写盘阻塞影响
- P2.3：API 路由模块化拆分，降低单文件复杂度并提升维护性

### P3（可观测性与交付自动化）

- P3.1：新增 Prometheus 告警规则与 Grafana dashboards/provisioning 模板
- P3.2：新增 nightly 性能门禁 GitHub Actions 工作流
- P3.3：新增发布自动化 GitHub Actions 工作流

## 新增功能

- 企业认证授权能力：RBAC 三角色模型、OIDC Bearer Token 基线接入
- 企业合规能力：审计日志、敏感字段脱敏、权限拒绝事件审计
- 密钥管理抽象：`EnvSecretProvider` 与 `Vault/KMS` 占位 provider
- 发布策略能力：蓝绿/金丝雀配置与门禁评估逻辑
- 可观测性能力：Prometheus `/metrics`、扩展 `/health`、`/ready` 探针、手工 tracing spans
- 工程质量能力：Python 3.13 CI、覆盖率报告、benchmark / stress 测试脚本
- 运维交付能力：nightly 性能门禁、发布自动化 workflow
- 会话与审计增强：Redis 会话存储回退、异步批量审计写入

## 修复问题

- 修复生产部署中 `docker.sock` 暴露风险
- 修复审计日志敏感字段脱敏覆盖不足问题
- 修复生产环境错误信息泄露风险
- 修复 `slowapi` 限流响应头断言兼容性问题
- 修复异步客户端与无 Docker 环境下测试稳定性问题

## 性能改进

- 引入 benchmark baseline 对比与回归阈值判定，防止性能回退进入主干
- 引入 stress test SLA 门禁（成功率/吞吐/p95）作为可执行标准
- 异步批量审计日志降低同步写入对请求路径的阻塞风险
- API 路由模块化拆分改善后续性能定位与维护效率
- 新增 nightly 性能门禁工作流，实现持续性能趋势监控

## 升级指南（从 v0.3.0 到 v0.4.0）

1. 拉取最新代码并安装依赖（含测试依赖）

```bash
git pull
pip install -r requirements.txt
pip install -r test-requirements.txt
```

2. 检查并更新环境变量（新增/重点项）

```bash
# OIDC（可选）
OIDC_ENABLED=false
OIDC_ISSUER=
OIDC_AUDIENCE=

# 审计日志
AUDIT_LOG_ENABLED=true
AUDIT_LOG_PATH=./logs/audit.log

# 会话存储（可选 Redis）
REDIS_URL=redis://localhost:6379/0

# 密钥管理 provider
SECRET_PROVIDER=env
```

3. 若启用 Redis 会话存储，先完成 Redis 服务部署与连通性验证

4. 若接入 Prometheus/Grafana，部署 `prometheus/` 与相关 Grafana provisioning/dashboard 配置

5. 运行发布后验证（推荐）

```bash
pytest -q
pytest --cov=src --cov-report=term-missing -q
python scripts/benchmark.py --iterations 200
API_KEY=test-key python scripts/stress_test.py --mode inprocess --path /health --requests 100
```

## 已知问题

- OIDC 当前为企业接入基线，真实 JWKS 校验/轮换需按实际身份提供方集成
- `Vault/KMS` provider 目前为占位实现，生产使用需接入真实后端
- 部分 AI/技能模块仍包含占位逻辑，需结合业务场景实现实际模型与执行策略

## 发布验收清单（建议）

- [x] 版本号更新为 `0.4.0`
- [x] CHANGELOG 添加 `v0.4.0` 条目
- [x] 发布报告生成（本文件）
- [x] 发布统计报告生成（`docs/RELEASE_STATS.md`）
- [x] 全量测试与覆盖率回归验证（`364 passed` / `85%`）
- [x] Git Tag 创建与校验（本次发布执行）
