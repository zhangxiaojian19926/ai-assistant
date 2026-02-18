# Generator 模块文档

## 概述

代码生成器模块提供 AI 驱动的代码生成能力。

## 功能

| 功能 | 方法 | 描述 |
|------|------|------|
| 生成代码 | `generate()` | 根据描述生成代码 |
| 生成函数 | `generate_function()` | 生成函数定义 |
| 生成类 | `generate_class()` | 生成类定义 |
| 重构代码 | `refactor()` | 根据指令重构代码 |

## 支持的语言

- Python
- JavaScript
- TypeScript
- Go
- Rust
- Java

## 使用示例

### 基础使用

```python
from src.generator import CodeGenerator

generator = CodeGenerator()

# 生成代码
result = await generator.generate(
    description="实现一个快速排序算法",
    language="python"
)

if result.success:
    print(result.code)
```

### 生成函数

```python
result = await generator.generate_function(
    name="calculate_sum",
    description="计算列表中所有数字的和",
    parameters=[
        {"name": "numbers", "type": "List[int]", "desc": "数字列表"}
    ],
    return_type="int",
    language="python"
)
```

### 生成类

```python
result = await generator.generate_class(
    name="UserManager",
    description="用户管理器",
    attributes=[
        {"name": "users", "type": "List[User]"},
        {"name": "db", "type": "Database"}
    ],
    methods=["add_user", "remove_user", "get_user"],
    language="python"
)
```

### 重构代码

```python
original = """
def calc(a,b):
    return a+b
"""

result = await generator.refactor(
    code=original,
    instructions="添加类型注解和文档字符串",
    language="python"
)
```

## 配置

通过环境变量配置 AI API：

```bash
export OPENAI_API_KEY="your-api-key"
export OPENAI_API_BASE="https://api.openai.com/v1"  # 可选
```

如果没有配置 API，将使用模板生成。

## 返回结构

```python
@dataclass
class GeneratedCode:
    code: str              # 生成的代码
    language: str          # 语言
    description: str       # 描述
    explanation: str       # 代码解释
    imports: List[str]     # 导入语句
    functions: List[str]   # 函数列表
    success: bool          # 是否成功
    error: str             # 错误信息
```

## 代码风格

支持三种代码风格：

- `clean`: 简洁清晰，遵循最佳实践（默认）
- `verbose`: 详细完整，包含错误处理和日志
- `minimal`: 最简实现，只有核心功能
