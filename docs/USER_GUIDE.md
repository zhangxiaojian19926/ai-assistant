# AI Assistant 实操手册

> **版本**: v0.3.0 (企业安全版)  
> **更新日期**: 2026-02-19  
> **适用人群**: 开发者、运维人员、测试人员

---

## 📋 目录

1. [环境准备](#环境准备)
2. [快速启动](#快速启动)
3. [API 使用指南](#api-使用指南)
4. [配置说明](#配置说明)
5. [安全配置](#安全配置)
6. [常见问题](#常见问题)
7. [故障排查](#故障排查)

---

## 环境准备

### 1. 系统要求

| 要求 | 说明 |
|------|------|
| Python | 3.11+ |
| Docker | 20.10+ (用于代码隔离) |
| 操作系统 | Linux / macOS / Windows (WSL2) |
| 内存 | 至少 2GB |
| 磁盘 | 至少 5GB |

### 2. 安装 Docker（必需）

**Linux (Ubuntu/Debian):**
```bash
# 安装 Docker
curl -fsSL https://get.docker.com | bash

# 添加当前用户到 docker 组（可选，避免使用 sudo）
sudo usermod -aG docker $USER

# 重新登录后验证
docker --version
# Docker version 24.0.7, build afdd53b
```

**macOS:**
```bash
# 安装 Docker Desktop
brew install --cask docker

# 启动 Docker Desktop
open /Applications/Docker.app

# 验证
docker --version
```

**Windows (WSL2):**
```powershell
# 安装 Docker Desktop for Windows
# 下载: https://www.docker.com/products/docker-desktop

# 在 WSL2 中验证
docker --version
```

### 3. 克隆项目

```bash
cd /path/to/your/workspace
git clone <repository-url> ai-assistant
cd ai-assistant
```

### 4. 安装 Python 依赖

```bash
# 创建虚拟环境
python3 -m venv venv

# 激活虚拟环境
source venv/bin/activate  # Linux/macOS
# 或
.\venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt
```

### 5. 配置环境变量

```bash
# 复制环境变量模板
cp .env.example .env

# 编辑配置
vim .env  # 或使用你喜欢的编辑器
```

**关键配置项:**
```bash
# API 认证密钥（生产环境必须修改！）
API_KEY=your-secure-api-key-here

# 是否启用认证（生产环境建议 true）
ENABLE_AUTH=true

# 是否使用 Docker 隔离（强烈建议 true）
USE_DOCKER=true

# 环境标识
ENV=development  # 或 production
```

---

## 快速启动

### 方式一: 直接启动（开发环境）

```bash
# 激活虚拟环境
source venv/bin/activate

# 启动 API 服务
uvicorn src.api.routes:app --reload --host 0.0.0.0 --port 8000
```

### 方式二: Docker 启动（推荐）

```bash
# 构建镜像
docker build -t ai-assistant:latest .

# 启动容器
docker run -d \
  --name ai-assistant \
  -p 8000:8000 \
  -e API_KEY=your-api-key \
  -v /var/run/docker.sock:/var/run/docker.sock \
  ai-assistant:latest

# 查看日志
docker logs -f ai-assistant
```

### 验证启动

```bash
# 健康检查（无需认证）
curl http://localhost:8000/health

# 预期响应
{
  "status": "healthy",
  "version": "0.3.0",
  "components": {
    "agent": false,
    "skills": false,
    "mcp": false
  }
}
```

### 访问 API 文档

浏览器打开:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

## API 使用指南

### 🔑 认证说明

**⚠️ 重要**: v0.3.0 版本默认启用 API 认证，所有请求需要携带 `X-API-Key` 头部。

#### 获取 API Key

1. 查看 `.env` 文件中的 `API_KEY` 配置
2. 或通过环境变量设置: `export API_KEY=your-key`

#### 使用认证

```bash
# 设置 API Key 变量
export API_KEY="your-api-key"

# 所有请求携带 X-API-Key 头部
curl -H "X-API-Key: $API_KEY" http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "你好"}'
```

### 📡 API 端点

#### 1. 健康检查（无需认证）

```bash
curl http://localhost:8000/health
```

**响应:**
```json
{
  "status": "healthy",
  "version": "0.3.0",
  "components": {
    "agent": false,
    "skills": false,
    "mcp": false
  }
}
```

#### 2. 安全状态（无需认证）

```bash
curl http://localhost:8000/security
```

**响应:**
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

#### 3. 对话接口

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "帮我写一个 Python 函数",
    "session_id": "test-session-001"
  }'
```

**响应:**
```json
{
  "response": "好的，我来帮你写一个...",
  "session_id": "test-session-001",
  "intent": null
}
```

#### 4. 代码执行

```bash
curl -X POST http://localhost:8000/api/v1/execute \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "code": "print(\"Hello, World!\")",
    "language": "python",
    "timeout": 30
  }'
```

**响应:**
```json
{
  "success": true,
  "output": "Hello, World!\n",
  "error": "",
  "execution_time": 0.123
}
```

#### 5. 获取技能列表

```bash
curl -H "X-API-Key: $API_KEY" \
  http://localhost:8000/api/v1/skills
```

**响应:**
```json
[
  {
    "name": "code_execute",
    "description": "执行代码",
    "parameters": {}
  },
  {
    "name": "code_generate",
    "description": "生成代码",
    "parameters": {}
  }
]
```

#### 6. 调用技能

```bash
curl -X POST http://localhost:8000/api/v1/skills/call \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "code_execute",
    "arguments": {
      "code": "print(1 + 1)",
      "language": "python"
    }
  }'
```

#### 7. MCP 工具列表

```bash
curl -H "X-API-Key: $API_KEY" \
  http://localhost:8000/api/v1/mcp/tools
```

### 🔧 Python SDK 示例

```python
import requests
import os

class AIAssistantClient:
    def __init__(self, base_url="http://localhost:8000", api_key=None):
        self.base_url = base_url
        self.api_key = api_key or os.getenv("API_KEY")
        self.headers = {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json"
        }
    
    def chat(self, message, session_id=None):
        """对话接口"""
        response = requests.post(
            f"{self.base_url}/api/v1/chat",
            headers=self.headers,
            json={"message": message, "session_id": session_id}
        )
        return response.json()
    
    def execute(self, code, language="python", timeout=30):
        """代码执行"""
        response = requests.post(
            f"{self.base_url}/api/v1/execute",
            headers=self.headers,
            json={"code": code, "language": language, "timeout": timeout}
        )
        return response.json()
    
    def health(self):
        """健康检查"""
        response = requests.get(f"{self.base_url}/health")
        return response.json()


# 使用示例
if __name__ == "__main__":
    client = AIAssistantClient(api_key="your-api-key")
    
    # 健康检查
    print("Health:", client.health())
    
    # 对话
    result = client.chat("你好，请介绍一下你自己")
    print("Response:", result["response"])
    
    # 代码执行
    result = client.execute("print(sum(range(1, 101)))")
    print("Output:", result["output"])
```

### 🌐 JavaScript/TypeScript 示例

```javascript
const axios = require('axios');

const API_URL = 'http://localhost:8000';
const API_KEY = process.env.API_KEY;

const client = axios.create({
  baseURL: API_URL,
  headers: {
    'X-API-Key': API_KEY,
    'Content-Type': 'application/json'
  }
});

// 对话
async function chat(message, sessionId = null) {
  const response = await client.post('/api/v1/chat', {
    message,
    session_id: sessionId
  });
  return response.data;
}

// 代码执行
async function execute(code, language = 'python') {
  const response = await client.post('/api/v1/execute', {
    code,
    language,
    timeout: 30
  });
  return response.data;
}

// 使用示例
(async () => {
  try {
    // 对话
    const chatResult = await chat('你好');
    console.log('Response:', chatResult.response);
    
    // 执行代码
    const execResult = await execute('print("Hello from JS!")');
    console.log('Output:', execResult.output);
  } catch (error) {
    console.error('Error:', error.response?.data || error.message);
  }
})();
```

---

## 配置说明

### 环境变量完整列表

| 变量 | 说明 | 默认值 | 必需 |
|------|------|--------|------|
| `API_KEY` | API 认证密钥 | `change-me-in-production` | ✅ |
| `ENABLE_AUTH` | 是否启用认证 | `true` | ✅ |
| `USE_DOCKER` | 是否使用 Docker 隔离 | `true` | ✅ |
| `MEMORY_LIMIT` | Docker 内存限制 (MB) | `256` | |
| `CPU_LIMIT` | Docker CPU 限制 (核心数) | `1.0` | |
| `EXECUTION_TIMEOUT` | 代码执行超时 (秒) | `30` | |
| `MAX_CODE_LENGTH` | 代码最大长度 (字符) | `50000` | |
| `MAX_MESSAGE_LENGTH` | 消息最大长度 (字符) | `10000` | |
| `FORCE_HTTPS` | 是否强制 HTTPS | `false` | |
| `SSL_CERT_FILE` | SSL 证书路径 | | |
| `SSL_KEY_FILE` | SSL 密钥路径 | | |
| `ENV` | 环境标识 | `development` | ✅ |

### 生产环境配置示例

```bash
# .env (生产环境)
API_KEY=<generate-a-strong-random-key>
ENABLE_AUTH=true
USE_DOCKER=true
MEMORY_LIMIT=512
CPU_LIMIT=2.0
EXECUTION_TIMEOUT=60
MAX_CODE_LENGTH=100000
MAX_MESSAGE_LENGTH=20000
FORCE_HTTPS=true
SSL_CERT_FILE=/etc/ssl/certs/server.crt
SSL_KEY_FILE=/etc/ssl/private/server.key
ENV=production
LOG_LEVEL=WARNING
```

### 生成强 API Key

```bash
# 方式 1: 使用 openssl
openssl rand -hex 32

# 方式 2: 使用 Python
python3 -c "import secrets; print(secrets.token_urlsafe(32))"

# 方式 3: 使用 /dev/urandom
head -c 32 /dev/urandom | base64
```

---

## 安全配置

### 1. 认证配置

```python
# config/security.py

# API Key（生产环境必须修改！）
API_KEY = os.getenv("API_KEY", "change-me-in-production")

# 公开路由（无需认证）
PUBLIC_ROUTES = ["/", "/health", "/docs", "/openapi.json", "/redoc"]
```

### 2. Docker 隔离配置

```python
# 默认配置
USE_DOCKER = True  # 默认启用
MEMORY_LIMIT = 256  # 256MB
CPU_LIMIT = 1.0     # 1 核心
DISABLE_NETWORK = True  # 禁用网络
```

### 3. 代码验证

被阻止的代码模式:
- `import os`, `import subprocess`
- `eval()`, `exec()`, `compile()`
- 文件操作 `open()`
- 系统调用 `.system()`

### 4. 安全响应头

所有响应自动添加:
```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'
```

### 5. 生产环境清单

- [ ] 修改 `API_KEY` 为强随机值
- [ ] 设置 `ENV=production`
- [ ] 启用 `USE_DOCKER=true`
- [ ] 配置 HTTPS 证书
- [ ] 设置 `FORCE_HTTPS=true`
- [ ] 调整资源限制（根据需求）
- [ ] 配置日志和监控
- [ ] 设置防火墙规则

---

## 常见问题

### Q1: 忘记 API Key 怎么办？

```bash
# 查看当前配置
cat .env | grep API_KEY

# 或查看环境变量
echo $API_KEY
```

### Q2: Docker 未安装会怎样？

代码执行会返回错误:
```json
{
  "success": false,
  "error": "Docker 未安装或未启动"
}
```

**解决:** 安装并启动 Docker

### Q3: 如何禁用认证（仅开发环境）？

```bash
# .env
ENABLE_AUTH=false
```

⚠️ **警告**: 生产环境必须启用认证！

### Q4: 如何测试代码执行？

```bash
# 简单测试
curl -X POST http://localhost:8000/api/v1/execute \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"code": "print(1 + 1)"}'

# 预期输出: 2
```

### Q5: 如何查看日志？

```bash
# 实时日志
tail -f logs/app.log

# Docker 日志
docker logs -f ai-assistant
```

### Q6: 端口被占用怎么办？

```bash
# 查看端口占用
lsof -i :8000

# 使用其他端口启动
uvicorn src.api.routes:app --port 8001
```

---

## 故障排查

### 问题 1: 启动失败

**症状:**
```
ModuleNotFoundError: No module named 'fastapi'
```

**解决:**
```bash
# 确保虚拟环境已激活
source venv/bin/activate

# 重新安装依赖
pip install -r requirements.txt
```

### 问题 2: 401 Unauthorized

**症状:**
```json
{"detail": "缺少 API Key"}
```

**解决:**
```bash
# 检查 API Key 是否设置
echo $API_KEY

# 请求时添加头部
curl -H "X-API-Key: $API_KEY" ...
```

### 问题 3: Docker 执行失败

**症状:**
```json
{"detail": "Docker 未安装或未启动"}
```

**解决:**
```bash
# 检查 Docker 状态
docker ps

# 启动 Docker 服务（Linux）
sudo systemctl start docker

# 或禁用 Docker 隔离（仅开发环境）
# .env
USE_DOCKER=false
```

### 问题 4: 代码执行超时

**症状:**
```json
{
  "success": false,
  "error": "执行超时（30秒）"
}
```

**解决:**
```bash
# 增加超时时间
curl -X POST http://localhost:8000/api/v1/execute \
  -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "code": "import time; time.sleep(60); print(\"done\")",
    "timeout": 120
  }'
```

### 问题 5: 内存不足

**症状:**
```
MemoryError
```

**解决:**
```bash
# 增加内存限制
# .env
MEMORY_LIMIT=512
```

---

## 性能优化

### 1. 预热 API

```bash
# 启动后预热（加载所有模块）
curl -X POST http://localhost:8000/api/v1/warmup \
  -H "X-API-Key: $API_KEY"
```

### 2. 使用 Gunicorn（生产环境）

```bash
# 安装
pip install gunicorn

# 启动（多进程）
gunicorn src.api.routes:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000
```

### 3. 使用 Nginx 反向代理

```nginx
# /etc/nginx/sites-available/ai-assistant
server {
    listen 80;
    server_name api.example.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## 更新日志

### v0.3.0 (2026-02-19) - 企业安全版

**新增:**
- ✅ API Key 认证
- ✅ Docker 隔离（默认启用）
- ✅ 代码静态分析
- ✅ 输入大小限制
- ✅ HTTPS 支持
- ✅ 安全响应头
- ✅ 错误信息保护

**变更:**
- ⚠️ API 认证默认启用（Breaking Change）
- ⚠️ Docker 隔离默认启用（Breaking Change）

### v0.2.0 (2026-02-18) - 性能优化版

- 懒加载模块
- 单例缓存
- 响应预热

### v0.1.0 (2026-02-17) - 初始版本

- 基础功能实现
- 9 个验收标准全部满足

---

## 联系支持

- 📧 Email: support@example.com
- 📖 文档: `/docs` 目录
- 🐛 Bug 报告: GitHub Issues
- 💬 社区: Discord

---

**Happy Coding! 🚀**
