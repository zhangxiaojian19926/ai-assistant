# QA 模块文档

## 概述

问答系统基于 RAG（检索增强生成）架构，提供智能问答能力。

## 功能

| 功能 | 方法 | 描述 |
|------|------|------|
| 索引文档 | `index_documents()` | 批量索引文档 |
| 索引文件 | `index_file()` | 索引单个文件 |
| 搜索 | `search()` | 语义搜索 |
| 回答 | `answer()` | 回答问题 |
| 添加知识 | `add_knowledge()` | 手动添加问答对 |

## 使用示例

### 基础使用

```python
from src.qa import RAGSystem

rag = RAGSystem("my_knowledge")

# 索引文档
await rag.index_documents([
    "Python 是一门流行的编程语言",
    "JavaScript 用于 Web 开发",
    "Go 是 Google 开发的语言"
])

# 回答问题
answer = await rag.answer("Python 是什么？")
print(answer.answer)
print(f"置信度: {answer.confidence}")
```

### 索引文件

```python
# 索引单个文件
success = await rag.index_file("/path/to/document.txt")
```

### 添加知识

```python
# 手动添加问答对
rag.add_knowledge(
    question="什么是 OpenClaw？",
    answer="OpenClaw 是一个 AI 助手框架",
    source="manual"
)
```

### 搜索

```python
# 搜索相关文档
results = await rag.search(
    query="编程语言",
    n_results=5,
    min_score=0.3
)

for result in results:
    print(f"分数: {result.score}")
    print(f"内容: {result.content[:100]}...")
```

## 返回结构

### SearchResult

```python
@dataclass
class SearchResult:
    content: str              # 文档内容
    score: float              # 相关度分数
    metadata: Dict[str, Any]  # 元数据
    source: str               # 来源
```

### Answer

```python
@dataclass
class Answer:
    question: str             # 问题
    answer: str               # 回答
    sources: List[SearchResult]  # 引用来源
    confidence: float         # 置信度
    success: bool             # 是否成功
    error: str                # 错误信息
```

## 配置

配置 AI API 以获得更好的回答质量：

```bash
export OPENAI_API_KEY="your-api-key"
export OPENAI_API_BASE="https://api.openai.com/v1"
```

## 工作流程

```
问题 → 检索 → 重排序 → 生成回答
        ↓
    向量搜索
        ↓
    相关文档
```

1. **检索**：使用关键词匹配搜索相关文档
2. **重排序**：按相关度分数排序
3. **生成**：基于上下文生成答案（可选 AI）
