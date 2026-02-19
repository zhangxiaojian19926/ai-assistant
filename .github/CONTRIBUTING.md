# 贡献指南

感谢你考虑为 AI Assistant 做贡献！🎉

## 🚀 快速开始

### 1. Fork 并克隆仓库

```bash
git clone https://github.com/your-username/ai-assistant.git
cd ai-assistant
git remote add upstream https://github.com/your-org/ai-assistant.git
```

### 2. 创建开发环境

```bash
# 创建虚拟环境
python3 -m venv venv
source venv/bin/activate

# 安装依赖
pip install -r requirements.txt
pip install -r dev-requirements.txt

# 配置环境变量
cp .env.example .env
```

### 3. 运行测试

```bash
pytest tests/ -v
```

## 📝 开发流程

1. 创建分支 (`git checkout -b feature/amazing-feature`)
2. 进行修改
3. 运行测试 (`pytest tests/ -v`)
4. 提交代码 (`git commit -m 'feat: add amazing feature'`)
5. 推送分支 (`git push origin feature/amazing-feature`)
6. 创建 Pull Request

## 🧪 测试要求

- ✅ 所有测试必须通过
- ✅ 新代码必须有测试
- ✅ 不使用 mock（真实功能测试）
- ✅ 测试覆盖率 >= 80%

## 📏 代码规范

- 遵循 PEP 8
- 使用类型注解
- 编写 docstring
- 代码格式化（black）

## 🔍 代码检查

```bash
# 格式化
black src/ tests/

# 导入排序
isort src/ tests/

# 代码检查
flake8 src/ tests/

# 类型检查
mypy src/
```

## 📚 更多信息

详细指南请查看 [CONTRIBUTING.md](../CONTRIBUTING.md)
