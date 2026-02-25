# AI Assistant - 企业级自动化助手

[![Version](https://img.shields.io/badge/version-0.4.0-blue.svg)](https://github.com/your-org/ai-assistant)
[![Python](https://img.shields.io/badge/python-3.11%2B-green.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-orange.svg)](LICENSE)
[![Coverage](https://img.shields.io/badge/coverage-83%25-brightgreen.svg)](docs/API.md)

企业级 AI 自动化助手，基于 FastAPI，包含安全沙箱执行、RBAC、OIDC 基线接入、可观测性、健康检查、审计日志与测试驱动工程体系。

## 项目概述

项目目标是提供一个可在企业环境中落地的 AI Assistant 服务端骨架，而不是仅用于演示的 Demo。当前已具备：

- 安全基线：API Key 认证、输入限制、限流、Docker 沙箱、技能白名单
- 企业能力：RBAC、OIDC Bearer Token 基线、审计日志、密钥管理抽象、发布策略配置
- 可观测性：`trace_id`、Prometheus `/metrics`、`/health`、`/ready`、Grafana 配置
- 工程质量：多版本 CI（3.11/3.12/3.13）、覆盖率报告、性能/压测脚本与阈值门禁
- 测试体系：`353` 个测试通过，覆盖率 `83%`

## 新增功能列表（三个阶段）

### 第一阶段（基础加固）

- `mypy` 类型检查 CI 集成（`typecheck` job）
- 结构化日志（JSON formatter）与 API 异常路径标准字段
- API 层 schema 拆分（`src/api/schemas.py`）与依赖入口（`src/api/dependencies.py`）
- 异常处理清理（`AppException` 透传、超时协程回收）

### 第二阶段（能力提升）

- RBAC 权限体系（`Role` / `Permission` + 授权中间件）
- OpenTelemetry 分布式追踪接线（可选依赖，缺失自动降级）
- Grafana Dashboard 与 Provisioning 配置（Prometheus 数据源）
- 性能回归阈值门禁（benchmark baseline 比较 + stress SLA 阈值）

### 第三阶段（企业合规）

- OAuth2/OIDC 基线集成（Bearer token，注入式 validator）
- 审计日志与合规留痕（JSONL、敏感字段脱敏）
- 密钥管理抽象（Env provider + Vault/KMS 占位 provider）
- 蓝绿/金丝雀发布策略配置与门禁评估

## 安装和配置说明

### 环境要求

- Python `3.11+`（CI 已验证 `3.11 / 3.12 / 3.13`）
- Docker（代码执行功能必需）

### 安装

```bash
git clone <repository-url> ai-assistant
cd ai-assistant

python3 -m venv .venv
source .venv/bin/activate

pip install -r requirements.txt
pip install -r test-requirements.txt  # 开发/测试推荐
```

### 启动前配置（最少配置）

```bash
export API_KEY="replace-with-strong-random-key"
# 可选
export ENABLE_AUTH=true
export OIDC_ENABLED=false
```

### 常用配置项（节选）

```bash
# 认证
API_KEY=replace-me
ENABLE_AUTH=true

# OIDC（第三阶段基线）
OIDC_ENABLED=false
OIDC_ISSUER=
OIDC_AUDIENCE=

# 审计日志
AUDIT_LOG_ENABLED=true
AUDIT_LOG_PATH=./logs/audit.log

# 密钥管理 Provider
SECRET_PROVIDER=env          # env / vault / kms / vault_kms
SECRET_ENV_PREFIX=APP_

# OpenTelemetry（可选依赖安装后生效）
OTEL_ENABLED=1
OTEL_SERVICE_NAME=ai-assistant
OTEL_EXPORTER_OTLP_ENDPOINT=
```

### 启动服务

```bash
uvicorn src.api.routes:app --host 0.0.0.0 --port 8000 --reload
```

## API 端点说明

### 系统端点

- `GET /`：服务元信息
- `GET /health`：详细健康状态（components / dependencies / security）
- `GET /ready`：就绪检查（readiness probe）
- `GET /security`：安全配置状态摘要
- `GET /metrics`：Prometheus 指标（依赖缺失时返回 `503` 占位）
- `POST /api/v1/warmup`：预热核心模块

### 业务端点

- `POST /api/v1/chat`：对话接口
- `POST /api/v1/execute`：代码执行（Docker 沙箱）
- `GET /api/v1/skills`：技能列表
- `POST /api/v1/skills/call`：技能调用（受白名单与 RBAC 约束）
- `GET /api/v1/mcp/tools`：MCP 工具列表
- `GET /api/v1/mcp/resources`：MCP 资源列表
- `GET /api/v1/mcp/prompts`：MCP Prompt 列表

详细请求/响应示例见 `docs/API.md`。

## 认证与授权

### 认证方式

- `X-API-Key`（默认启用）
- `Authorization: Bearer <token>`（启用 OIDC 且配置 validator 时）

### RBAC 权限模型（当前实现）

- `readonly`：读取 API / MCP 只读能力
- `operator`：读取 + 代码执行 + 技能调用 + warmup
- `admin`：全部权限（枚举权限全集）

说明：当前 RBAC 基于 `app.state.api_key_roles` 映射实现，适合作为 OIDC claims 映射前的基线。

## 测试和覆盖率

### 当前状态（本地验证）

- 全量测试：`353 passed`
- 覆盖率：`83%`
- 主要阶段 TDD 测试：`52` 个（`tests/test_phase*.py`）

### 常用命令

```bash
# 全量测试
pytest -q

# 覆盖率
pytest --cov=src --cov-report=term-missing -q

# Phase 测试（CI 同类）
pytest tests/test_phase*.py -v
```

### 性能与压测脚本

```bash
# 微基准
python scripts/benchmark.py --iterations 200 --json-output artifacts/benchmark.json

# 基准回归阈值门禁
python scripts/benchmark.py \
  --iterations 200 \
  --baseline-json ops/perf/baselines/benchmark_smoke_baseline.json \
  --max-regression-pct 400

# in-process 压测
API_KEY=test-key python scripts/stress_test.py --mode inprocess --path /health --requests 100

# 压测 SLA 阈值门禁
API_KEY=test-key python scripts/stress_test.py \
  --mode inprocess --path /health --requests 100 --concurrency 20 \
  --min-success-rate 99 --min-throughput-rps 20 --max-p95-ms 1000
```

## 企业级特性

### 安全与合规

- Docker 沙箱隔离执行（禁止宿主机降级执行）
- 请求体大小限制、消息长度限制、危险模式拦截
- API Key 认证 + OIDC 基线（Bearer token）
- RBAC 授权控制（代码执行/技能调用/读取接口分权）
- 审计日志（JSONL、敏感字段脱敏）
- 密钥管理抽象（Env / Vault/KMS 占位 provider）
- 蓝绿/金丝雀策略配置与门禁评估

### 可观测性与运维

- `X-Trace-Id` 透传与异常响应追踪
- Prometheus 指标（请求数、延迟、错误数、错误率）
- OpenTelemetry 接线（可选依赖）
- `/health` 与 `/ready` 探针
- Grafana Dashboard/Provisioning 模板

### 工程质量

- TDD 开发流程（阶段性红灯->绿灯）
- 多版本 Python CI（3.11/3.12/3.13）
- 覆盖率报告 + Codecov 集成
- 性能 smoke + 阈值门禁

## 文档导航

- `docs/API.md`：API 端点、认证、RBAC 说明
- `docs/SECURITY.md`：安全配置与策略
- `docs/PERFORMANCE_GATES.md`：性能基准与压测门禁说明（含 nightly 示例）
- `docs/ROADMAP.md`：企业级提升路线图（30/60/90 天）
- `CHANGELOG.md`：版本变更记录
