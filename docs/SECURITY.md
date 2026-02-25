# 安全指南

## 概述

AI Assistant 实现了企业级安全措施，保护系统和用户数据。

## 已实施的安全措施

### 1. 🔒 API 认证 (VUL-002)

**风险等级**: 🔴 严重

**解决方案**: API Key 认证

**实施**:
- 所有 API 端点需要有效的 `X-API-Key` 头部
- 健康检查端点 (`/health`) 和文档端点无需认证
- 认证失败返回 401 状态码

**配置**:
```bash
# .env 文件
API_KEY=your-secure-api-key-here
ENABLE_AUTH=true
```

**使用示例**:
```bash
curl -H "X-API-Key: your-api-key" http://localhost:8000/api/v1/chat
```

### 2. 🐳 Docker 隔离 (VUL-001)

**风险等级**: 🔴 严重

**解决方案**: Docker 容器隔离

**实施**:
- 代码执行默认在 Docker 容器中运行
- 内存限制: 256MB（可配置）
- CPU 限制: 1.0 核心（可配置）
- 网络完全禁用
- 自动清理容器

**配置**:
```bash
USE_DOCKER=true
ALLOW_HOST_DOCKER_SOCKET=false  # 默认禁止宿主机 docker.sock
MEMORY_LIMIT=256
CPU_LIMIT=1.0
```

**安全特性**:
- ✅ 硬件级隔离
- ✅ 资源限制
- ✅ 网络隔离
- ✅ 文件系统隔离

**生产环境限制（新增）**:
- 生产环境 `docker-compose.yml` 不再示例挂载 `/var/run/docker.sock`
- `ALLOW_HOST_DOCKER_SOCKET` 默认 `false`
- 当 `ENV=production` 且 `ALLOW_HOST_DOCKER_SOCKET=true` 时，服务启动会被拒绝
- 如需本地调试访问宿主机 Docker，请仅在本地覆盖配置（例如 `docker-compose.override.yml`）

### 3. 🔐 HTTPS 加密 (VUL-003)

**风险等级**: 🔴 严重

**解决方案**: 强制 HTTPS

**实施**:
- 支持强制 HTTPS 重定向
- HSTS 头部
- SSL/TLS 证书配置

**配置**:
```bash
FORCE_HTTPS=true
SSL_CERT_FILE=/path/to/cert.pem
SSL_KEY_FILE=/path/to/key.pem
```

**启动 HTTPS 服务**:
```bash
# 使用 uvicorn
uvicorn src.api.routes:app --ssl-keyfile=key.pem --ssl-certfile=cert.pem
```

### 4. 🛡️ 代码验证 (VUL-004)

**风险等级**: 🟠 高

**解决方案**: 代码静态分析

**实施**:
- 执行前检查危险代码模式
- 阻止导入危险模块
- 黑名单模式匹配

**被阻止的操作**:
- `import os`, `import subprocess`
- `eval()`, `exec()`, `compile()`
- 文件操作 `open()`
- 系统调用 `.system()`

**示例**:
```python
# ❌ 被阻止
code = "import os; os.system('rm -rf /')"

# ✅ 允许
code = "print('Hello, World!')"
```

### 5. 📏 输入大小限制 (VUL-005)

**风险等级**: 🟠 高

**解决方案**: 请求大小验证

**实施**:
- 代码长度限制: 50KB
- 消息长度限制: 10KB
- 请求体大小限制: 1MB

**配置**:
```bash
MAX_CODE_LENGTH=50000
MAX_MESSAGE_LENGTH=10000
MAX_REQUEST_SIZE=1048576
```

### 6. 🔇 错误信息保护 (VUL-006)

**风险等级**: 🟠 高

**解决方案**: 生产环境错误隐藏

**实施**:
- 生产环境隐藏堆栈跟踪
- 返回通用错误消息
- 详细错误仅记录在日志中

**配置**:
```bash
ENV=production  # 自动启用错误隐藏
```

## 安全响应头

所有响应都包含以下安全头:

```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'
```

## 安全检查

访问 `/security` 端点查看当前安全配置:

```bash
curl http://localhost:8000/security
```

响应示例:
```json
{
  "auth_enabled": true,
  "docker_enabled": true,
  "https_enabled": false,
  "is_production": false,
  "memory_limit_mb": 256,
  "cpu_limit": 1.0,
  "max_code_length": 50000,
  "max_message_length": 10000
}
```

## 生产环境清单

部署到生产环境前，确保:

- [ ] 修改 `API_KEY` 为强随机值
- [ ] 设置 `ENV=production`
- [ ] 启用 `USE_DOCKER=true`
- [ ] 确认 `ALLOW_HOST_DOCKER_SOCKET=false`
- [ ] 配置 HTTPS 证书
- [ ] 设置 `FORCE_HTTPS=true`
- [ ] 审查并调整资源限制
- [ ] 配置日志和监控
- [ ] 设置防火墙规则

## 告警与监控（P3.1 运维闭环）

为提升安全事件与稳定性问题的可见性，仓库已补充 Prometheus/Grafana 运维告警配置：

- Prometheus 告警规则：`prometheus/alerts.yml`
- Grafana 运维仪表盘：`ops/grafana/dashboards/ai-assistant-ops-overview.json`

已配置的核心告警：

- `HighErrorRate`：5 分钟窗口错误率 > 5%
- `HighLatency`：P99 延迟 > 1s（持续 10 分钟）
- `HighMemoryUsage`：节点或容器内存使用率 > 80%
- `ServiceDown`：`up{job=\"ai-assistant\"} == 0`（服务不可达）

建议：

- 将告警接收方接入 Pager/IM（如 Slack、飞书、PagerDuty）
- 为 `job=\"ai-assistant\"` 配置稳定的 Prometheus scrape target 标签
- 在生产环境同时部署 `node_exporter`（CPU/内存）与应用 `/metrics` 采集
- 根据实际流量分层设置 `warning`/`critical` 阈值，避免夜间误报

## 安全测试

运行安全测试套件:

```bash
pytest tests/test_security.py -v
```

## 报告安全问题

如果发现安全漏洞，请负责任地披露:
1. 不要公开披露
2. 联系安全团队
3. 提供详细的复现步骤

## 更新日志

### v0.3.0 (2026-02-19)
- ✅ 实现 API Key 认证
- ✅ 默认启用 Docker 隔离
- ✅ 添加代码验证
- ✅ 实施输入大小限制
- ✅ 添加 HTTPS 支持
- ✅ 实现错误信息保护
- ✅ 添加安全响应头
