# API 文档

## 概述

AI Assistant 提供基于 FastAPI 的 REST API 接口。

## 快速开始

```bash
# 启动服务
cd ai-assistant
source venv/bin/activate
uvicorn src.api:app --reload --host 0.0.0.0 --port 8000

# 访问文档
open http://localhost:8000/docs
```

## 端点

### 根路径

```
GET /
```

返回 API 基本信息。

**响应示例：**
```json
{
  "name": "AI Assistant",
  "version": "0.1.0",
  "docs": "/docs"
}
```

### 健康检查

```
GET /health
```

检查服务健康状态。

**响应示例：**
```json
{
  "status": "healthy",
  "version": "0.1.0",
  "components": {
    "agent": true,
    "skills": true,
    "mcp": true
  }
}
```

### 对话接口

```
POST /api/v1/chat
```

与 AI 助手对话。

**请求体：**
```json
{
  "message": "你好",
  "session_id": "optional-session-id"
}
```

**响应示例：**
```json
{
  "response": "你好！我是 AI 助手，有什么可以帮助你的？",
  "session_id": "session_202602180001_1234",
  "intent": null
}
```

### 代码执行

```
POST /api/v1/execute
```

在沙箱中执行代码。

**请求体：**
```json
{
  "code": "print('Hello, World!')",
  "language": "python",
  "timeout": 30
}
```

**响应示例：**
```json
{
  "success": true,
  "output": "Hello, World!\n",
  "error": null,
  "execution_time": 0.123
}
```

### 技能列表

```
GET /api/v1/skills
```

获取所有可用技能。

**响应示例：**
```json
[
  {
    "name": "code_execute",
    "description": "执行 Python 代码",
    "parameters": {...}
  }
]
```

### 调用技能

```
POST /api/v1/skills/call
```

调用指定技能。

**请求体：**
```json
{
  "name": "code_execute",
  "arguments": {
    "code": "print(1 + 1)"
  }
}
```

**响应示例：**
```json
{
  "success": true,
  "result": {
    "output": "2\n"
  },
  "error": null
}
```

### MCP 接口

```
GET /api/v1/mcp/tools      # 获取工具列表
GET /api/v1/mcp/resources  # 获取资源列表
GET /api/v1/mcp/prompts    # 获取模板列表
```

## 错误处理

所有接口在出错时返回适当的 HTTP 状态码：

- `400` - 请求参数错误
- `404` - 资源不存在
- `500` - 服务器内部错误

## 示例

### cURL

```bash
# 对话
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "你好"}'

# 执行代码
curl -X POST http://localhost:8000/api/v1/execute \
  -H "Content-Type: application/json" \
  -d '{"code": "print(1 + 1)"}'
```

### Python

```python
import requests

# 对话
response = requests.post(
    "http://localhost:8000/api/v1/chat",
    json={"message": "你好"}
)
print(response.json())

# 执行代码
response = requests.post(
    "http://localhost:8000/api/v1/execute",
    json={"code": "print(1 + 1)"}
)
print(response.json())
```
