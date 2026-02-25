# 更新日志

所有重要的更改都将记录在此文件中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
并且本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### 暂无

## [0.4.0] - 2026-02-25

### Features

- 企业级能力增强（P0-P3 阶段完成）：
  - P0：生产安全加固（移除生产 `docker.sock` 挂载、增强审计脱敏、生产环境错误信息保护）
  - P1：文档与性能门禁说明完善（README 统计更新、性能门禁文档）
  - P2：Redis 会话存储（内存回退）、异步批量审计日志、API 路由模块化拆分
  - P3：Prometheus 告警规则、Grafana Dashboard/Provisioning、nightly 性能门禁、发布自动化工作流
- 第一阶段基础加固：`mypy` CI、结构化 JSON 日志、API Schema 拆分、异常处理清理
- 第二阶段能力提升：RBAC 权限体系、OpenTelemetry 接线、性能/压测脚本与门禁能力
- 第三阶段企业合规：OIDC Bearer 基线、审计日志与敏感字段脱敏、密钥管理抽象、蓝绿/金丝雀发布策略
- API 与可观测性增强：`/ready`、Prometheus `/metrics`、扩展 `/health` 组件状态、认证中间件支持 `Authorization: Bearer <token>`
- Phase 4/5 增量：权限拒绝审计事件、关键业务操作手工 tracing spans

### Fixes

- 修复 `slowapi` 限流响应头断言兼容性问题
- 稳定异步客户端与无 Docker 环境下的测试用例
- 生产安全修复：移除生产 `docker.sock` 挂载
- 审计日志脱敏增强：补充敏感字段保护
- 生产错误响应保护：隐藏敏感错误细节

### Refactor

- `src/api/routes.py` 路由职责拆分为模块化 routers（P2.3）
- API 层 schema/依赖拆分，降低单文件复杂度
- 异常处理路径清理与日志字段标准化

### CI

- 新增 Python `3.13` CI 测试矩阵
- 新增覆盖率报告与 Codecov 集成流程
- 新增 benchmark / stress test 脚本及 CI 门禁基础
- 新增 nightly 性能门禁工作流（P3.2）
- 新增发布自动化工作流（P3.3）

### Docs

- 更新 `README.md`：企业级能力、测试/覆盖率、性能门禁命令与文档导航
- 更新 `docs/API.md`：认证、RBAC、系统端点增强
- 更新 `CHANGELOG.md`：企业阶段汇总与发布记录
- 新增 `docs/PERFORMANCE_GATES.md`：benchmark 与压测门禁说明
- 更新路线图与企业级说明文档（`docs/ROADMAP.md` 等）

### 完整 Commit 列表（v0.4.0）

- `c272a16` feat: 企业级安全增强 v0.4.0
- `b6a5943` Fix slowapi rate-limit header assertions
- `a7a2768` Stabilize tests for async client and no-docker env
- `4ba2d32` feat(ci): add Python 3.13, coverage reporting, benchmark and stress test scripts
- `1c137ec` feat(api): add prometheus metrics and readiness checks
- `a60ecee` feat(phase1): add mypy CI, JSON logging, schema split and error cleanup
- `f06e51f` feat(enterprise): complete phase2-3 TDD hardening and compliance baseline
- `b716064` docs: refresh README API docs and changelog for enterprise phases
- `0b6768a` feat(rbac): add audit logging for permission denial events - Phase 4 complete
- `63edad3` feat(tracing): add manual spans for key business operations - Phase 5 complete
- `752c4c6` fix(security): remove docker.sock mount in production - P0.1 complete
- `c9a2d64` fix(audit): enhance sensitive data redaction - P0.2 complete
- `1f65c24` fix(security): protect error details in production - P0.3 complete
- `bc165dc` docs: update README stats and add perf gate docs - P1 complete
- `6e4d998` feat(session): add Redis session store with fallback - P2.1 complete
- `8a09ff8` feat(audit): add async audit logger with batching - P2.2 complete
- `6d9e8a1` refactor(api): split routes into modular routers - P2.3 complete
- `6c831b2` feat(observability): add prometheus alerts and grafana dashboards - P3.1 complete
- `959b0b5` ci: add nightly performance gate workflow - P3.2 complete
- `45f9a66` ci: add release automation workflow - P3.3 complete

## [0.3.0] - 2026-02-19

### 新增 ✨

#### 安全特性
- **API Key 认证** - 所有 API 端点默认启用认证
- **Docker 隔离** - 代码执行默认使用 Docker 容器隔离
- **代码静态分析** - 执行前检测危险代码模式
- **输入大小限制** - 代码和消息长度验证
- **HTTPS 支持** - 强制 HTTPS 重定向
- **安全响应头** - HSTS/CSP/X-Frame-Options 等
- **错误信息保护** - 生产环境隐藏详细错误

#### 文档
- **实操手册** - 完整的用户指南 (USER_GUIDE.md)
- **Python SDK** - 开箱即用的客户端库 (ai_assistant.py)
- **安全文档** - 详细的安全配置说明 (SECURITY.md)

#### 测试
- **安全测试套件** - 18 个专门的安全测试
- **测试质量提升** - 所有测试均为真实功能测试（无 mock）

### 变更 ⚠️

#### Breaking Changes
- **API 认证默认启用** - 所有请求需要 `X-API-Key` 头部
- **Docker 隔离默认启用** - 需要安装 Docker

#### 优化
- 重构 API 路由，添加认证中间件
- 优化沙箱执行，默认启用 Docker
- 更新 README，强调安全特性

### 修复 🐛
- 修复测试中的认证问题
- 修复 Docker 执行路径错误
- 移除未使用的 mock 导入

### 安全 🔒
- 修复 6 个安全漏洞（VUL-001 ~ VUL-006）
- 企业级安全标准
- 100% 安全测试覆盖

## [0.2.0] - 2026-02-18

### 新增 ✨

#### 性能优化
- **懒加载** - 模块按需加载，减少启动时间
- **单例缓存** - 缓存模块实例，减少内存占用
- **响应预热** - 预加载接口，提升首次响应速度

#### 功能完善
- **Generator 模块** - AI 驱动的代码生成
- **QA 模块** - RAG 检索问答系统
- **Scheduler 模块** - 任务调度器（Cron/间隔/一次性）

### 优化
- 内存占用优化
- 启动时间优化
- 响应时间优化

### 测试
- 179 个测试全部通过
- 验收标准 100% 满足

## [0.1.0] - 2026-02-17

### 新增 ✨

#### 核心功能
- **Agent 核心** - 感知、规划、执行、学习
- **记忆系统** - 短期/长期/工作记忆
- **技能系统** - 注册、调用、编排
- **MCP 协议** - 工具/资源/Prompt 管理
- **代码执行** - 安全沙箱、多语言支持

#### API 接口
- `/api/v1/chat` - 对话接口
- `/api/v1/execute` - 代码执行
- `/api/v1/skills` - 技能管理
- `/api/v1/mcp/*` - MCP 接口

#### 测试
- TDD 开发流程
- 143 个测试
- 完整的测试覆盖

#### 文档
- API 文档
- 模块文档
- TDD 验收报告

### 验收
- 9 个验收标准全部满足
- 可 Docker 部署
- 完整的文档

---

## 版本说明

- **[Unreleased]** - 计划中的功能
- **[0.4.0]** - 企业级生产就绪版本
- **[0.3.0]** - 企业安全版
- **[0.2.0]** - 性能优化版
- **[0.1.0]** - 初始版本

## 升级指南

### 从 0.2.0 升级到 0.3.0

⚠️ **Breaking Changes:**

1. **配置 API Key**
   ```bash
   # 复制配置示例
   cp .env.example .env
   
   # 修改 API_KEY
   vim .env
   ```

2. **安装 Docker**（如果还没有）
   ```bash
   # Linux
   curl -fsSL https://get.docker.com | bash
   
   # macOS
   brew install --cask docker
   ```

3. **更新请求代码**
   ```python
   # 旧版本
   response = requests.post(url, json=data)
   
   # 新版本（需要认证）
   response = requests.post(
       url,
       headers={"X-API-Key": "your-api-key"},
       json=data
   )
   ```

4. **运行测试**
   ```bash
   pytest tests/ -v
   # 197 passed
   ```

---

[Unreleased]: https://github.com/your-org/ai-assistant/compare/v0.4.0...HEAD
[0.4.0]: https://github.com/your-org/ai-assistant/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/your-org/ai-assistant/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/your-org/ai-assistant/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/your-org/ai-assistant/releases/tag/v0.1.0
