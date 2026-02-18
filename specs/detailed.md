# AI Assistant 详细方案

## 1. Agent 核心设计

### 1.1 Agent 类设计

```python
class Agent:
    """Agent 核心类"""
    
    def __init__(self):
        self.memory = MemoryManager()      # 记忆管理器
        self.skills = SkillRegistry()      # 技能注册表
        self.mcp = MCPProtocol()           # MCP 协议
        self.planner = Planner()           # 规划器
        self.executor = Executor()         # 执行器
    
    async def process(self, user_input: str) -> str:
        """处理用户输入"""
        # 1. 感知：理解意图
        intent = await self.perceive(user_input)
        
        # 2. 检索：查询相关记忆
        context = await self.memory.retrieve(intent)
        
        # 3. 规划：制定执行计划
        plan = await self.planner.plan(intent, context)
        
        # 4. 执行：调用技能
        result = await self.executor.execute(plan)
        
        # 5. 学习：存储经验
        await self.memory.store(intent, result)
        
        return result
```

### 1.2 状态机设计

```
[IDLE] ──输入──→ [PERCEIVING] ──理解──→ [PLANNING]
                    │                      │
                    │                      ▼
                    │               [EXECUTING] ──执行──→ [LEARNING]
                    │                      │                │
                    │                      │                ▼
                    └──────────────────────┴──────────→ [IDLE]
```

---

## 2. 记忆系统设计

### 2.1 记忆类型

#### 短期记忆 (ShortTermMemory)

```python
class ShortTermMemory:
    """短期记忆 - 对话上下文"""
    
    def __init__(self, redis_client, ttl=3600):
        self.redis = redis_client
        self.ttl = ttl
        self.max_tokens = 8000
    
    async def add(self, session_id: str, message: dict):
        """添加消息到短期记忆"""
        key = f"short_memory:{session_id}"
        await self.redis.lpush(key, json.dumps(message))
        await self.redis.ltrim(key, 0, 50)  # 保留最近50条
        await self.redis.expire(key, self.ttl)
    
    async def get(self, session_id: str) -> list:
        """获取短期记忆"""
        key = f"short_memory:{session_id}"
        messages = await self.redis.lrange(key, 0, -1)
        return [json.loads(m) for m in messages]
```

#### 长期记忆 (LongTermMemory)

```python
class LongTermMemory:
    """长期记忆 - 向量存储"""
    
    def __init__(self, collection_name="ai_assistant"):
        self.collection = chromadb.Client().get_or_create_collection(collection_name)
        self.embedder = SentenceTransformer("all-MiniLM-L6-v2")
    
    async def store(self, text: str, metadata: dict = None):
        """存储到长期记忆"""
        embedding = self.embedder.encode(text).tolist()
        doc_id = hashlib.md5(text.encode()).hexdigest()
        self.collection.add(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata or {}]
        )
    
    async def search(self, query: str, n_results: int = 5) -> list:
        """检索相关记忆"""
        embedding = self.embedder.encode(query).tolist()
        results = self.collection.query(
            query_embeddings=[embedding],
            n_results=n_results
        )
        return results["documents"][0]
```

#### 工作记忆 (WorkingMemory)

```python
class WorkingMemory:
    """工作记忆 - 任务状态"""
    
    def __init__(self, db_store):
        self.db = db_store
    
    async def set_state(self, task_id: str, state: dict):
        """设置任务状态"""
        # 存储到 PostgreSQL
    
    async def get_state(self, task_id: str) -> dict:
        """获取任务状态"""
        # 从 PostgreSQL 读取
```

### 2.2 记忆管理器

```python
class MemoryManager:
    """记忆管理器"""
    
    def __init__(self):
        self.short_term = ShortTermMemory()
        self.long_term = LongTermMemory()
        self.working = WorkingMemory()
    
    async def remember(self, content: str, type: str = "auto"):
        """记住内容"""
        if type == "auto":
            # 自动判断类型
            if self._is_conversation(content):
                await self.short_term.add(content)
            else:
                await self.long_term.store(content)
    
    async def recall(self, query: str) -> str:
        """回忆相关内容"""
        # 1. 先查短期记忆
        recent = await self.short_term.get()
        
        # 2. 再查长期记忆
        relevant = await self.long_term.search(query)
        
        # 3. 合并返回
        return self._merge(recent, relevant)
```

---

## 3. 技能系统设计

### 3.1 技能基类

```python
class BaseSkill(ABC):
    """技能基类"""
    
    name: str = "base"
    description: str = "基础技能"
    parameters: dict = {}
    
    @abstractmethod
    async def execute(self, **kwargs) -> dict:
        """执行技能"""
        pass
    
    def validate(self, **kwargs) -> bool:
        """验证参数"""
        # JSON Schema 验证
        return True
```

### 3.2 内置技能

#### 代码执行技能

```python
class CodeExecuteSkill(BaseSkill):
    """代码执行技能"""
    
    name = "code_execute"
    description = "执行 Python 代码"
    parameters = {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python 代码"},
            "timeout": {"type": "integer", "default": 30}
        },
        "required": ["code"]
    }
    
    async def execute(self, code: str, timeout: int = 30) -> dict:
        """执行代码"""
        sandbox = CodeSandbox(timeout=timeout)
        result = await sandbox.run(code)
        return {
            "success": result.success,
            "output": result.output,
            "error": result.error
        }
```

#### 代码生成技能

```python
class CodeGenerateSkill(BaseSkill):
    """代码生成技能"""
    
    name = "code_generate"
    description = "根据描述生成代码"
    parameters = {
        "type": "object",
        "properties": {
            "description": {"type": "string"},
            "language": {"type": "string", "default": "python"}
        },
        "required": ["description"]
    }
    
    async def execute(self, description: str, language: str = "python") -> dict:
        """生成代码"""
        generator = CodeGenerator()
        code = await generator.generate(description, language)
        return {
            "success": True,
            "code": code,
            "language": language
        }
```

### 3.3 技能注册表

```python
class SkillRegistry:
    """技能注册表"""
    
    def __init__(self):
        self.skills: Dict[str, BaseSkill] = {}
        self._load_builtin_skills()
    
    def register(self, skill: BaseSkill):
        """注册技能"""
        self.skills[skill.name] = skill
    
    def get(self, name: str) -> BaseSkill:
        """获取技能"""
        return self.skills.get(name)
    
    def list(self) -> List[dict]:
        """列出所有技能"""
        return [
            {
                "name": s.name,
                "description": s.description,
                "parameters": s.parameters
            }
            for s in self.skills.values()
        ]
    
    async def call(self, name: str, **kwargs) -> dict:
        """调用技能"""
        skill = self.get(name)
        if not skill:
            raise ValueError(f"技能不存在: {name}")
        
        # 验证参数
        if not skill.validate(**kwargs):
            raise ValueError(f"参数验证失败")
        
        # 执行
        return await skill.execute(**kwargs)
```

---

## 4. MCP 协议设计

### 4.1 协议结构

```python
class MCPProtocol:
    """Model Context Protocol 实现"""
    
    def __init__(self):
        self.tools: Dict[str, MCPTool] = {}
        self.resources: Dict[str, MCPResource] = {}
        self.prompts: Dict[str, MCPPrompt] = {}
    
    # Tool 管理
    def register_tool(self, tool: MCPTool):
        """注册工具"""
        self.tools[tool.name] = tool
    
    async def call_tool(self, name: str, arguments: dict) -> dict:
        """调用工具"""
        tool = self.tools[name]
        return await tool.execute(arguments)
    
    # Resource 管理
    def register_resource(self, resource: MCPResource):
        """注册资源"""
        self.resources[resource.uri] = resource
    
    async def read_resource(self, uri: str) -> bytes:
        """读取资源"""
        resource = self.resources[uri]
        return await resource.read()
    
    # Prompt 模板
    def register_prompt(self, prompt: MCPPrompt):
        """注册 Prompt 模板"""
        self.prompts[prompt.name] = prompt
    
    def get_prompt(self, name: str, **kwargs) -> str:
        """获取 Prompt"""
        prompt = self.prompts[name]
        return prompt.render(**kwargs)
```

### 4.2 工具定义

```python
@dataclass
class MCPTool:
    """MCP 工具定义"""
    
    name: str
    description: str
    input_schema: dict
    
    async def execute(self, arguments: dict) -> dict:
        """执行工具"""
        pass

# 示例工具
code_execute_tool = MCPTool(
    name="code_execute",
    description="执行 Python 代码",
    input_schema={
        "type": "object",
        "properties": {
            "code": {"type": "string"}
        },
        "required": ["code"]
    }
)
```

---

## 5. 代码执行器设计

### 5.1 沙箱设计

```python
class CodeSandbox:
    """代码执行沙箱"""
    
    def __init__(self, timeout: int = 30, memory_limit: int = 256):
        self.timeout = timeout
        self.memory_limit = memory_limit  # MB
    
    async def run(self, code: str) -> ExecutionResult:
        """执行代码"""
        # 方式1: subprocess（简单）
        # 方式2: Docker（安全）
        
        try:
            # 使用 Docker 执行
            result = await self._run_in_docker(code)
            return ExecutionResult(
                success=True,
                output=result.stdout,
                error=result.stderr
            )
        except TimeoutError:
            return ExecutionResult(
                success=False,
                error="执行超时"
            )
        except Exception as e:
            return ExecutionResult(
                success=False,
                error=str(e)
            )
    
    async def _run_in_docker(self, code: str):
        """在 Docker 中执行"""
        # 创建临时容器
        # 执行代码
        # 收集结果
        # 清理容器
        pass
```

---

## 6. 问答系统设计

### 6.1 RAG 系统

```python
class RAGSystem:
    """检索增强生成系统"""
    
    def __init__(self):
        self.embedder = SentenceTransformer("all-MiniLM-L6-v2")
        self.vector_store = ChromaDB()
        self.reranker = Reranker()
    
    async def answer(self, question: str) -> str:
        """回答问题"""
        # 1. 向量检索
        docs = await self._retrieve(question)
        
        # 2. 重排序
        ranked = await self.reranker.rerank(question, docs)
        
        # 3. 生成答案
        context = "\n".join(ranked[:3])
        answer = await self._generate(question, context)
        
        return answer
    
    async def _retrieve(self, query: str, k: int = 10) -> list:
        """检索相关文档"""
        embedding = self.embedder.encode(query).tolist()
        return self.vector_store.query(embedding, n_results=k)
    
    async def _generate(self, question: str, context: str) -> str:
        """生成答案"""
        prompt = f"""
基于以下上下文回答问题：

上下文：
{context}

问题：{question}

答案：
"""
        # 调用 AI 生成
        return await self.ai_client.generate(prompt)
```

---

## 7. API 接口设计

### 7.1 REST API

```python
from fastapi import FastAPI

app = FastAPI(title="AI Assistant")

@app.post("/api/v1/chat")
async def chat(request: ChatRequest):
    """对话接口"""
    agent = Agent()
    response = await agent.process(request.message)
    return {"response": response}

@app.post("/api/v1/execute")
async def execute(request: ExecuteRequest):
    """执行代码"""
    sandbox = CodeSandbox()
    result = await sandbox.run(request.code)
    return result

@app.post("/api/v1/generate")
async def generate(request: GenerateRequest):
    """生成代码"""
    generator = CodeGenerator()
    code = await generator.generate(request.description)
    return {"code": code}

@app.get("/api/v1/skills")
async def list_skills():
    """技能列表"""
    registry = SkillRegistry()
    return {"skills": registry.list()}

@app.get("/api/v1/health")
async def health():
    """健康检查"""
    return {"status": "healthy"}
```

---

## 8. 数据库设计

### 8.1 任务表

```sql
CREATE TABLE tasks (
    id VARCHAR(32) PRIMARY KEY,
    user_id VARCHAR(32),
    type VARCHAR(50),
    input TEXT,
    output TEXT,
    status VARCHAR(20),
    created_at TIMESTAMP,
    completed_at TIMESTAMP
);
```

### 8.2 记忆表

```sql
CREATE TABLE memories (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR(32),
    type VARCHAR(20),
    content TEXT,
    embedding VECTOR(384),
    metadata JSONB,
    created_at TIMESTAMP
);
```

---

## 9. 测试策略

### 9.1 单元测试

- 每个 API 接口
- 每个技能
- 记忆系统
- MCP 协议

### 9.2 集成测试

- 端到端对话流程
- 代码执行流程
- 技能调用流程

### 9.3 性能测试

- 并发请求
- 响应时间
- 内存占用

---

## 10. 部署方案

### 10.1 Docker Compose

```yaml
version: '3.8'
services:
  ai-assistant:
    build: .
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://...
      - REDIS_URL=redis://redis:6379
    depends_on:
      - postgres
      - redis
  
  postgres:
    image: postgres:15
    volumes:
      - postgres_data:/var/lib/postgresql/data
  
  redis:
    image: redis:7-alpine
    volumes:
      - redis_data:/data
```
