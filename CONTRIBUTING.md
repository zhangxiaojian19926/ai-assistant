# 贡献指南

感谢你考虑为 AI Assistant 做贡献！🎉

## 📋 目录

- [行为准则](#行为准则)
- [我能做什么贡献？](#我能做什么贡献)
- [开发流程](#开发流程)
- [提交规范](#提交规范)
- [代码规范](#代码规范)
- [测试要求](#测试要求)

---

## 行为准则

本项目采用贡献者公约作为行为准则。参与此项目即表示你同意遵守其条款。请阅读 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) 了解详情。

---

## 我能做什么贡献？

### 🐛 报告 Bug

在提交 Bug 报告之前，请：
1. 检查 [Issues](https://github.com/your-org/ai-assistant/issues) 中是否已有相同问题
2. 确认你使用的是最新版本
3. 阅读文档，确认不是使用方式问题

提交 Bug 报告时，请包含：
- **清晰的标题和描述**
- **复现步骤**（越详细越好）
- **预期行为** vs **实际行为**
- **环境信息**（OS、Python 版本、Docker 版本等）
- **日志/截图**（如果适用）

### 💡 提出新功能

我们欢迎任何新功能建议！请：
1. 先在 [Issues](https://github.com/your-org/ai-assistant/issues) 中讨论
2. 说明功能的使用场景
3. 提供可能的实现思路

### 📝 改进文档

文档改进包括但不限于：
- 修正拼写/语法错误
- 添加缺失的文档
- 改进文档结构
- 添加更多示例

### 🔧 提交代码

见下方开发流程。

---

## 开发流程

### 1. Fork 并克隆仓库

```bash
# Fork 后克隆你的仓库
git clone https://github.com/your-username/ai-assistant.git
cd ai-assistant

# 添加上游仓库
git remote add upstream https://github.com/your-org/ai-assistant.git
```

### 2. 创建分支

```bash
# 创建并切换到新分支
git checkout -b feature/your-feature-name

# 或修复 bug
git checkout -b fix/your-bug-fix
```

分支命名规范：
- `feature/` - 新功能
- `fix/` - Bug 修复
- `docs/` - 文档改进
- `refactor/` - 代码重构
- `test/` - 测试改进

### 3. 设置开发环境

```bash
# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate  # Linux/macOS
# 或
.\venv\Scripts\activate  # Windows

# 安装依赖
pip install -r requirements.txt

# 安装开发依赖（如果有）
pip install -r dev-requirements.txt

# 配置环境变量
cp .env.example .env
vim .env  # 修改配置

# 运行测试
pytest tests/ -v
```

### 4. 进行开发

- **遵循 TDD 流程**：先写测试，再写代码
- **保持测试覆盖**：确保新代码有测试
- **遵循代码规范**：见下方代码规范

### 5. 运行测试

```bash
# 运行所有测试
pytest tests/ -v

# 运行特定测试
pytest tests/test_api.py -v

# 检查测试覆盖率
pytest --cov=src tests/
```

**要求：所有测试必须通过！**

### 6. 提交代码

```bash
# 添加文件
git add .

# 提交（遵循提交规范）
git commit -m "feat: 添加用户认证功能"

# 推送到你的仓库
git push origin feature/your-feature-name
```

### 7. 创建 Pull Request

1. 访问你 Fork 的仓库页面
2. 点击 "New Pull Request"
3. 填写 PR 模板
4. 等待代码审查

---

## 提交规范

我们使用 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/) 规范。

### 格式

```
<type>(<scope>): <subject>

<body>

<footer>
```

### 类型 (type)

- `feat` - 新功能
- `fix` - Bug 修复
- `docs` - 文档改进
- `style` - 代码格式（不影响功能）
- `refactor` - 代码重构
- `test` - 测试相关
- `chore` - 构建/工具链相关
- `perf` - 性能优化

### 示例

```bash
# 新功能
feat(api): 添加用户认证中间件

# Bug 修复
fix(sandbox): 修复 Docker 执行路径错误

# 文档
docs(readme): 更新安装说明

# 重构
refactor(agent): 优化 Agent 核心逻辑

# 测试
test(security): 添加安全测试套件
```

---

## 代码规范

### Python 代码规范

- 遵循 **PEP 8** 规范
- 使用 **4 空格缩进**
- 最大行长度 **88 字符**（Black 默认）
- 使用 **类型注解**
- 编写 **docstring**

### 示例

```python
from typing import Optional, List


def calculate_sum(numbers: List[int], initial: Optional[int] = None) -> int:
    """
    计算数字列表的总和。
    
    Args:
        numbers: 数字列表
        initial: 初始值（可选）
    
    Returns:
        数字总和
    
    Raises:
        ValueError: 如果列表为空且没有初始值
    
    Example:
        >>> calculate_sum([1, 2, 3])
        6
    """
    if not numbers and initial is None:
        raise ValueError("列表为空且没有初始值")
    
    total = initial or 0
    return total + sum(numbers)
```

### 导入顺序

```python
# 标准库
import os
import sys
from typing import List, Optional

# 第三方库
import requests
from fastapi import FastAPI

# 本地模块
from src.agent import Agent
from src.memory import Memory
```

---

## 测试要求

### 测试原则

1. **不使用 Mock** - 所有测试必须是真实功能测试
2. **100% 覆盖核心逻辑** - 确保关键路径有测试
3. **TDD 流程** - 先写测试，再写代码
4. **清晰的测试名称** - 测试名称应描述测试内容

### 测试结构

```python
class TestYourFeature:
    """功能测试"""
    
    def test_normal_case(self):
        """测试正常情况"""
        # Arrange
        data = {"key": "value"}
        
        # Act
        result = your_function(data)
        
        # Assert
        assert result.success is True
    
    def test_edge_case(self):
        """测试边界情况"""
        # ...
    
    def test_error_case(self):
        """测试错误情况"""
        # ...
```

---

## 代码审查

所有 PR 都需要至少一位维护者的审查。

审查重点：
- ✅ 代码质量
- ✅ 测试覆盖
- ✅ 文档完整性
- ✅ 安全性
- ✅ 性能影响

---

## 获取帮助

- 💬 [GitHub Discussions](https://github.com/your-org/ai-assistant/discussions)
- 🐛 [GitHub Issues](https://github.com/your-org/ai-assistant/issues)
- 📧 Email: support@example.com

---

## 许可证

通过贡献代码，你同意你的代码将使用 MIT 许可证发布。

---

再次感谢你的贡献！🙏
