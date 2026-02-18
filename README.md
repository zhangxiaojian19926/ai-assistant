# AI Assistant - 企业级自动化助手

企业级 AI 自动化助手，集成 Agent 核心能力。

## 核心功能

| 模块 | 功能 |
|------|------|
| **Agent 核心** | 感知、规划、执行、学习 |
| **记忆系统** | 短期记忆、长期记忆、工作记忆 |
| **技能系统** | 技能注册、调用、编排 |
| **MCP 协议** | 工具管理、资源管理、Prompt 模板 |
| **代码执行** | 安全沙箱、多语言支持 |
| **代码生成** | AI 驱动、模板支持 |
| **问答系统** | RAG 检索、知识库 |

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 启动服务
python -m src.api

# CLI 使用
python -m src.agent "帮我写一个 Python 爬虫"
```

## 项目结构

```
ai-assistant/
├── src/
│   ├── agent/       # Agent 核心
│   ├── memory/      # 记忆系统
│   ├── skills/      # 技能系统
│   ├── mcp/         # MCP 协议
│   ├── executor/    # 代码执行器
│   ├── generator/   # 代码生成器
│   ├── qa/          # 问答系统
│   ├── scheduler/   # 任务调度
│   └── api/         # API 接口
├── tests/           # 测试
├── specs/           # 规格文档
├── docs/            # 文档
├── logs/            # 日志
└── data/            # 数据
```

## 开发状态

- [x] 步骤 1: 创建项目目录
- [x] 步骤 2: 验证 Claude Fleet
- [x] 步骤 3: 初始化项目文件
- [x] 步骤 4: 实现 API 接口
- [x] 步骤 5: 实现 Generator 模块
- [x] 步骤 6: 实现 QA 模块
- [x] 步骤 7: 实现 Scheduler 模块

## 测试

```bash
source venv/bin/activate
python -m pytest tests/ -v
# 143 tests passed
```

## License

MIT
