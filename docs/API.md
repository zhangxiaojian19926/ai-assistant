# API 文档

## 概述

AI Assistant 提供基于 FastAPI 的 REST API，包含安全认证、限流、RBAC、健康检查、Prometheus 指标和可选 OIDC Bearer Token 认证。

基础信息：

- Base URL：`http://localhost:8000`
- OpenAPI：`/docs`
- ReDoc：`/redoc`

## 认证方式（API Key + OIDC）

### 1. API Key（默认）

受保护接口默认需要 `X-API-Key`：

```bash
curl -H "X-API-Key: $API_KEY" http://localhost:8000/api/v1/mcp/tools
```

认证失败响应：

- `401 AUTH_MISSING`：缺少 `X-API-Key`
- `401 AUTH_INVALID`：API Key 无效

### 2. OIDC Bearer Token（可选）

当 OIDC 启用且服务配置了 token validator 时，支持 Bearer Token：

```bash
curl -H "Authorization: Bearer <access_token>" \
  http://localhost:8000/api/v1/mcp/tools
```

认证失败响应：

- `401 OIDC_INVALID_TOKEN`：Bearer token 校验失败

说明：当前实现为“基线集成”，通过 `app.state.oidc_validator` 注入 token 校验器，便于后续接入真实 JWKS/JWT 校验。

## 权限模型（RBAC）

当前权限模型定义在 `src/api/rbac.py`，按接口路径映射权限。

### 角色

- `readonly`
- `operator`
- `admin`

### 权限

- `api:read`
- `mcp:read`
- `code:execute`
- `skill:call`
- `system:warmup`

### 角色权限矩阵

| 角色 | API Read | MCP Read | Code Execute | Skill Call | Warmup |
|---|---:|---:|---:|---:|---:|
| `readonly` | ✅ | ✅ | ❌ | ❌ | ❌ |
| `operator` | ✅ | ✅ | ✅ | ✅ | ✅ |
| `admin` | ✅ | ✅ | ✅ | ✅ | ✅ |

### 授权行为

- 未配置 `app.state.api_key_roles` 时，为兼容旧部署，RBAC 中间件默认放行
- 配置映射后，不满足权限时返回：`403 FORBIDDEN`

## 系统端点

### `GET /`

返回服务基本信息。

示例响应：

```json
{
  "name": "AI Assistant",
  "version": "0.4.0",
  "docs": "/docs"
}
```

### `GET /health`

返回详细健康状态，适合运维诊断。包含：

- `components`
- `dependencies`
- `security`
- `timestamp`
- `uptime_seconds`

示例响应（节选）：

```json
{
  "status": "healthy",
  "version": "0.4.0",
  "components": {
    "agent": {"ok": true, "status": "healthy", "required": true},
    "rbac": {"ok": false, "status": "degraded", "enabled": false, "required": false},
    "oidc": {"ok": false, "status": "disabled", "enabled": false, "required": false},
    "metrics": {"ok": false, "status": "degraded", "required": false},
    "tracing": {"ok": false, "status": "degraded", "required": false},
    "audit": {"ok": true, "status": "healthy", "required": false},
    "secrets": {"ok": true, "status": "healthy", "required": false},
    "rollout": {"ok": true, "status": "healthy", "required": false}
  },
  "dependencies": {
    "database": {"ok": false, "status": "not_configured"},
    "cache": {"ok": false, "status": "not_configured"}
  },
  "security": {
    "auth_enabled": true
  }
}
```

### `GET /ready`

返回就绪检查结果，适合 Kubernetes readiness probe。

- 成功：`200` 且 `{"ready": true, "status": "ready"}`
- 失败：`503`

### `GET /security`

返回安全配置摘要（认证、HTTPS、安全头等状态）。

### `GET /metrics`

Prometheus metrics 端点。

- 依赖已安装：返回 Prometheus 文本格式指标
- 依赖缺失：返回 `503` 占位文本（便于排障）

### `POST /api/v1/warmup`

预热核心模块（Agent / SkillRegistry / MCP）。

## 业务端点

### `POST /api/v1/chat`

对话接口。

请求体：

```json
{
  "message": "帮我写一个 Python 函数",
  "session_id": "session-001"
}
```

响应体（示例）：

```json
{
  "response": "...",
  "session_id": "session-001",
  "intent": null
}
```

说明：

- 受限流保护（默认 `10/minute`）
- 响应可能带 `X-RateLimit-*` 头（取决于 slowapi 配置）

### `POST /api/v1/execute`

在 Docker 沙箱中执行代码。

请求体：

```json
{
  "code": "print(sum(range(10)))",
  "language": "python",
  "timeout": 30
}
```

响应体（示例）：

```json
{
  "success": true,
  "output": "45\n",
  "error": null,
  "execution_time": 0.12,
  "code": "OK",
  "message": "ok"
}
```

说明：

- 受 RBAC 权限 `code:execute` 控制
- 审计日志会记录 `code.execute` 事件

### `GET /api/v1/skills`

获取技能列表。

### `POST /api/v1/skills/call`

调用技能。

请求体：

```json
{
  "name": "qa",
  "arguments": {
    "question": "什么是 RAG？"
  }
}
```

说明：

- 先经过技能白名单校验
- 受 RBAC 权限 `skill:call` 控制
- 审计日志会记录 `skill.call` 事件

### MCP 接口

- `GET /api/v1/mcp/tools`
- `GET /api/v1/mcp/resources`
- `GET /api/v1/mcp/prompts`

说明：受 RBAC 权限 `mcp:read` 控制。

## 错误处理

统一错误响应格式（示例）：

```json
{
  "code": "INVALID_INPUT",
  "message": "参数错误",
  "trace_id": "abc123..."
}
```

常见状态码：

- `400` 参数错误
- `401` 未认证（API Key 或 OIDC token 问题）
- `403` 已认证但无权限（RBAC）
- `413` 请求体过大
- `429` 限流
- `500` 服务器内部错误

## 示例

### API Key 调用 chat

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"message": "你好", "session_id": "demo-1"}'
```

### OIDC Bearer 调用 MCP

```bash
curl http://localhost:8000/api/v1/mcp/tools \
  -H "Authorization: Bearer <access_token>"
```

### 查询健康与指标

```bash
curl http://localhost:8000/health
curl http://localhost:8000/ready
curl http://localhost:8000/metrics
```
