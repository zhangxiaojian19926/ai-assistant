# AI Assistant - 企业级自动化助手

[![Version](https://img.shields.io/badge/version-0.4.0-blue.svg)](https://github.com/your-org/ai-assistant)
[![Python](https://img.shields.io/badge/python-3.11+-green.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-orange.svg)](LICENSE)
[![Security](https://img.shields.io/badge/security-enterprise%20grade-brightgreen.svg)](docs/SECURITY.md)

> **企业级 AI 自动化助手** - 安全、可靠、高性能

---

## 📖 快速导航

| 文档 | 说明 |
|------|------|
| **[实操手册](docs/USER_GUIDE.md)** | 📘 完整使用指南（推荐） |
| **[安全文档](docs/SECURITY.md)** | 🔒 安全配置说明 |
| **[API 文档](docs/API.md)** | 📡 API 接口文档 |
| **[开发文档](docs/)** | 🛠️ 开发者文档 |

---

## ✨ 核心特性

### 🎯 功能模块

| 模块 | 功能 | 状态 |
|------|------|------|
| **Agent 核心** | 感知、规划、执行、学习 | ✅ |
| **记忆系统** | 短期/长期/工作记忆 | ✅ |
| **技能系统** | 注册、调用、编排 | ✅ |
| **MCP 协议** | 工具/资源/Prompt 管理 | ✅ |
| **代码执行** | 安全沙箱、多语言支持 | ✅ |
| **代码生成** | AI 驱动、模板支持 | ✅ |
| **问答系统** | RAG 检索、知识库 | ✅ |
| **任务调度** | Cron/间隔/一次性任务 | ✅ |

### 🔒 企业级安全（v0.4.0 全面升级）

| 安全特性 | 说明 | 默认 |
|---------|------|------|
| **API 认证** | API Key 认证（hmac.compare_digest 防时序攻击） | ✅ 启用 |
| **默认 Key 阻断** | 检测到默认 API_KEY 直接拒绝启动 | ✅ 启用 |
| **会话隔离** | 显式 session_id 参数，无状态 Agent | ✅ 启用 |
| **技能白名单** | 高危技能禁止对外调用 | ✅ 启用 |
| **Docker 隔离** | 硬件级隔离执行代码 | ✅ 启用 |
| **超时限制** | 执行超时限制 1-60 秒 | ✅ 启用 |
| **容器清理** | Docker 超时后强制清理容器 | ✅ 启用 |
| **调度防重入** | 任务级 asyncio.Lock 防并发重复执行 | ✅ 启用 |
| **统一错误处理** | 业务码 + 通用文案，详细错误仅日志 | ✅ 启用 |
| **输入限制** | 大小/长度验证 | ✅ 启用 |
| **HTTPS 支持** | 强制 HTTPS 重定向 | ⚙️ 可配置 |
| **安全响应头** | HSTS/CSP/X-Frame-Options | ✅ 启用 |

---

## 🚀 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <repository-url> ai-assistant
cd ai-assistant

# 安装依赖
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
vim .env  # 修改 API_KEY
```

### 2. 安装 Docker（必需）

```bash
# Linux
curl -fsSL https://get.docker.com | bash

# macOS
brew install --cask docker

# 验证
docker --version
```

### 3. 启动服务

```bash
# 开发环境
uvicorn src.api.routes:app --reload --port 8000

# 生产环境
gunicorn src.api.routes:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000
```

### 4. 验证启动

```bash
# 健康检查
curl http://localhost:8000/health

# API 文档
open http://localhost:8000/docs
```

---

## 📡 API 使用示例

### 🔑 认证（必需）

所有 API 请求需要携带 `X-API-Key` 头部：

```bash
export API_KEY="your-api-key"

curl -H "X-API-Key: $API_KEY" \
  http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "你好"}'
```

### 对话接口

> ⚠️ **重要**: `session_id` 为必填参数，用于会话隔离

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "帮我写一个 Python 函数",
    "session_id": "session-001"
  }'
```

### 代码执行

```bash
curl -X POST http://localhost:8000/api/v1/execute \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "code": "print(sum(range(1, 101)))",
    "language": "python",
    "timeout": 30
  }'
```

**响应:**
```json
{
  "success": true,
  "output": "5050\n",
  "error": "",
  "execution_time": 0.123
}
```

### Python SDK

```python
from ai_assistant import AIAssistantClient

client = AIAssistantClient(
    base_url="http://localhost:8000",
    api_key="your-api-key"
)

# 对话
result = client.chat("你好")
print(result["response"])

# 执行代码
result = client.execute("print(1 + 1)")
print(result["output"])  # 2
```

---

## 📁 项目结构

```
ai-assistant/
├── src/
│   ├── agent/       # Agent 核心
│   ├── memory/      # 记忆系统
│   ├── skills/      # 技能系统
│   ├── mcp/         # MCP 协议
│   ├── executor/    # 代码执行器（Docker 隔离）
│   ├── generator/   # 代码生成器
│   ├── qa/          # 问答系统
│   ├── scheduler/   # 任务调度
│   └── api/         # API 接口（认证中间件）
├── config/
│   └── security.py  # 安全配置
├── tests/           # 测试（210个测试全部通过）
│   ├── test_security.py    # 安全测试
│   ├── test_attack_cases.py # 攻击用例测试（v0.4.0 新增）
│   ├── test_api.py         # API 测试
│   └── ...
├── docs/            # 文档
│   ├── USER_GUIDE.md    # 📘 实操手册（推荐）
│   ├── SECURITY.md      # 🔒 安全文档
│   └── API.md           # 📡 API 文档
├── .env.example     # 环境变量示例
├── Dockerfile       # Docker 镜像
└── requirements.txt
```

---

## 🧪 测试

```bash
# 运行所有测试
source venv/bin/activate
pip install -r test-requirements.txt
python -m pytest tests/ -v

# 运行安全测试
python -m pytest tests/test_security.py -v

# 运行攻击用例测试
python -m pytest tests/test_attack_cases.py -v

# 测试结果
# ✅ 210 passed
```

---

## 🔧 配置

### 环境变量

```bash
# .env 文件

# ==================== API 认证 ====================
# ⚠️ 必须修改！使用强随机密钥（openssl rand -hex 32）
# 检测到默认值将拒绝启动
API_KEY=change-me-in-production
ENABLE_AUTH=true

# ==================== Docker 隔离 ====================
USE_DOCKER=true
MEMORY_LIMIT=256  # MB
CPU_LIMIT=1.0     # 核心数
EXECUTION_TIMEOUT=30  # 秒（范围：1-60）

# ==================== 输入限制 ====================
MAX_CODE_LENGTH=50000      # 字符
MAX_MESSAGE_LENGTH=10000   # 字符
MAX_REQUEST_SIZE=10485760  # 字节（10MB）

# ==================== HTTPS ====================
FORCE_HTTPS=false
SSL_CERT_FILE=/path/to/cert.pem
SSL_KEY_FILE=/path/to/key.pem

# ==================== 环境 ====================
ENV=development  # 或 production
HIDE_ERROR_DETAILS=true  # 生产环境隐藏错误详情
```

---

## 🛡️ 安全特性

### 已修复的漏洞

| 漏洞 | 风险 | 修复版本 | 修复方案 |
|------|------|---------|---------|
| VUL-001: 代码执行无隔离 | 🔴 严重 | v0.3.0 | Docker 默认隔离 |
| VUL-002: API 无认证 | 🔴 严重 | v0.3.0 | API Key 认证 |
| VUL-003: 无 HTTPS | 🔴 严重 | v0.3.0 | HTTPS 支持 |
| VUL-004: 代码验证可绕过 | 🟠 高 | v0.3.0 | 静态分析 |
| VUL-005: 无输入限制 | 🟠 高 | v0.3.0 | 大小验证 |
| VUL-006: 错误信息泄露 | 🟠 高 | v0.3.0 | 错误隐藏 |
| VUL-007: code_execute 绕过沙箱 | 🔴 严重 | v0.4.0 | 强制 CodeSandbox |
| VUL-008: 会话隔离失效 | 🔴 严重 | v0.4.0 | 显式 session_id |
| VUL-009: 调度器并发重入 | 🔴 严重 | v0.4.0 | asyncio.Lock |
| VUL-010: 默认 Key 可启动 | 🟠 高 | v0.4.0 | 启动阻断校验 |
| VUL-011: 认证时序攻击 | 🟠 高 | v0.4.0 | hmac.compare_digest |

详细说明请查看 [安全文档](docs/SECURITY.md)

---

## 📊 性能

| 指标 | 数值 |
|------|------|
| 测试覆盖 | 210 个测试 |
| 测试通过率 | 100% |
| 平均响应时间 | < 100ms |
| 启动时间 | < 2s |
| 内存占用 | ~100MB |

---

## 🔄 更新日志

### v0.4.0 (2026-02-20) - 企业级安全增强版 🔒🔒

**安全修复 (P0):**
- 🔴 修复 `code_execute` 绕过沙箱漏洞，强制使用 CodeSandbox
- 🔴 修复会话隔离失效，`session_id` 改为显式必填参数
- 🔴 修复调度器并发重入漏洞，增加任务级 asyncio.Lock
- 🔴 限制执行超时 1-60 秒，超时后强制清理 Docker 容器

**安全增强 (P1):**
- 🟠 默认 API_KEY 启动阻断校验
- 🟠 认证改用 `hmac.compare_digest` 防时序攻击
- 🟠 统一错误处理为业务码 + 通用文案
- 🟠 技能白名单机制，高危技能禁止对外调用
- 🟠 请求体大小限制中间件

**工程化 (P2):**
- 🟢 版本号统一为 `src.__version__`
- 🟢 移除所有 `sys.path.insert`，使用标准包结构
- 🟢 依赖分离：requirements.txt / dev-requirements.txt / test-requirements.txt
- 🟢 新增 `tests/test_attack_cases.py` 攻击用例测试

**架构优化:**
- 📦 新增 `src/agent/session_store.py` 外置会话存储
- 📦 Agent 改为无状态设计，支持水平扩展

**测试:**
- ✅ 测试数量从 197 增加到 210
- ✅ 新增调度器防重入测试
- ✅ 新增沙箱执行验证测试
- ✅ 新增容器清理验证测试

### v0.3.0 (2026-02-19) - 企业安全版 🔒

**新增:**
- ✅ API Key 认证中间件
- ✅ Docker 默认隔离
- ✅ 代码静态分析
- ✅ 输入大小限制
- ✅ HTTPS 支持
- ✅ 安全响应头
- ✅ 错误信息保护
- ✅ 18 个安全测试

**变更:**
- ⚠️ **Breaking**: API 认证默认启用
- ⚠️ **Breaking**: Docker 隔离默认启用

**文档:**
- 📘 新增完整实操手册
- 🔒 新增安全配置文档

### v0.2.0 (2026-02-18) - 性能优化版 ⚡

- 懒加载模块
- 单例缓存
- 响应预热
- 内存优化

### v0.1.0 (2026-02-17) - 初始版本 🎉

- 9 个验收标准全部满足
- 基础功能实现

---

## 🤝 贡献

欢迎贡献！请查看 [贡献指南](CONTRIBUTING.md)

---

## 📄 License

MIT License - 详见 [LICENSE](LICENSE) 文件

---

## 📞 联系支持

- 📘 [实操手册](docs/USER_GUIDE.md) - 完整使用指南
- 🔒 [安全文档](docs/SECURITY.md) - 安全配置说明
- 📧 Email: support@example.com
- 🐛 Issues: GitHub Issues

---

**Made with ❤️ by AI Assistant Team**
