# 更新日志

所有重要的更改都将记录在此文件中。

格式基于 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/)，
并且本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### 计划中
- Web UI 界面
- 更多编程语言支持
- WebSocket 实时通信
- 数据库持久化
- 用户管理系统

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

[Unreleased]: https://github.com/your-org/ai-assistant/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/your-org/ai-assistant/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/your-org/ai-assistant/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/your-org/ai-assistant/releases/tag/v0.1.0
