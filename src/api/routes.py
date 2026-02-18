"""
FastAPI 路由定义 - 优化版
- 懒加载模块
- 单例缓存
- 内存优化
- 响应预热
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import asyncio
import logging

# 配置日志
logger = logging.getLogger(__name__)

# 创建 FastAPI 应用
app = FastAPI(
    title="AI Assistant API",
    description="企业级 AI 自动化助手 API - 优化版",
    version="0.2.0"
)

# ==================== 懒加载缓存 ====================

class LazyLoader:
    """懒加载器 - 延迟加载模块"""
    
    def __init__(self, import_func):
        self._import_func = import_func
        self._instance = None
    
    def get(self):
        if self._instance is None:
            self._instance = self._import_func()
        return self._instance

# 懒加载模块（不立即导入，使用时才加载）
_agent_loader = LazyLoader(lambda: __import__('src.agent.core', fromlist=['Agent']).Agent)
_registry_loader = LazyLoader(lambda: __import__('src.skills.registry', fromlist=['SkillRegistry']).SkillRegistry)
_mcp_loader = LazyLoader(lambda: __import__('src.mcp.protocol', fromlist=['MCPProtocol']).MCPProtocol)
_sandbox_loader = LazyLoader(lambda: __import__('src.executor.sandbox', fromlist=['CodeSandbox']).CodeSandbox)

# 全局缓存实例（单例模式）
_agent_cache = None
_registry_cache = None
_mcp_cache = None


def get_agent():
    """获取 Agent 实例（单例）"""
    global _agent_cache
    if _agent_cache is None:
        Agent = _agent_loader.get()
        _agent_cache = Agent()
        logger.debug("Agent 初始化完成")
    return _agent_cache


def get_skill_registry():
    """获取技能注册表（单例）"""
    global _registry_cache
    if _registry_cache is None:
        SkillRegistry = _registry_loader.get()
        _registry_cache = SkillRegistry()
        logger.debug("SkillRegistry 初始化完成")
    return _registry_cache


def get_mcp():
    """获取 MCP 协议实例（单例）"""
    global _mcp_cache
    if _mcp_cache is None:
        MCPProtocol = _mcp_loader.get()
        _mcp_cache = MCPProtocol()
        logger.debug("MCPProtocol 初始化完成")
    return _mcp_cache


# ==================== 请求/响应模型 ====================

class ChatRequest(BaseModel):
    """对话请求"""
    message: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    """对话响应"""
    response: str
    session_id: str
    intent: Optional[str] = None


class ExecuteRequest(BaseModel):
    """代码执行请求"""
    code: str
    language: str = "python"
    timeout: int = 30


class ExecuteResponse(BaseModel):
    """代码执行响应"""
    success: bool
    output: Optional[str] = None
    error: Optional[str] = None
    execution_time: float


class SkillCallRequest(BaseModel):
    """技能调用请求"""
    name: str
    arguments: Dict[str, Any] = {}


class SkillCallResponse(BaseModel):
    """技能调用响应"""
    success: bool
    result: Optional[Any] = None
    error: Optional[str] = None


class SkillInfo(BaseModel):
    """技能信息"""
    name: str
    description: str
    parameters: Dict[str, Any]


class HealthResponse(BaseModel):
    """健康检查响应"""
    status: str
    version: str
    components: Dict[str, bool]


# ==================== API 路由 ====================

@app.get("/", tags=["Root"])
async def root():
    """根路径"""
    return {
        "name": "AI Assistant",
        "version": "0.2.0",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health():
    """健康检查（不加载模块）"""
    return HealthResponse(
        status="healthy",
        version="0.2.0",
        components={
            "agent": _agent_cache is not None,
            "skills": _registry_cache is not None,
            "mcp": _mcp_cache is not None
        }
    )


@app.post("/api/v1/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(request: ChatRequest):
    """对话接口"""
    try:
        agent = get_agent()
        result = await agent.process(request.message)
        
        return ChatResponse(
            response=result if isinstance(result, str) else str(result),
            session_id=request.session_id or agent.session_id,
            intent=None
        )
    except Exception as e:
        logger.error(f"对话错误: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/execute", response_model=ExecuteResponse, tags=["Code"])
async def execute(request: ExecuteRequest):
    """代码执行接口"""
    import time
    start_time = time.time()
    
    try:
        CodeSandbox = _sandbox_loader.get()
        sandbox = CodeSandbox(timeout=request.timeout)
        result = await sandbox.run(request.code, language=request.language)
        
        return ExecuteResponse(
            success=result.success,
            output=result.output,
            error=result.error,
            execution_time=result.duration
        )
    except Exception as e:
        return ExecuteResponse(
            success=False,
            error=str(e),
            execution_time=time.time() - start_time
        )


@app.get("/api/v1/skills", response_model=List[SkillInfo], tags=["Skills"])
async def list_skills():
    """获取技能列表"""
    registry = get_skill_registry()
    skills = registry.list()
    
    return [
        SkillInfo(
            name=s["name"],
            description=s["description"],
            parameters=s.get("parameters", {})
        )
        for s in skills
    ]


@app.post("/api/v1/skills/call", response_model=SkillCallResponse, tags=["Skills"])
async def call_skill(request: SkillCallRequest):
    """调用技能"""
    try:
        registry = get_skill_registry()
        result = await registry.call(request.name, **request.arguments)
        
        return SkillCallResponse(
            success=result.success,
            result={"output": result.output, "data": result.data} if result.success else None,
            error=result.error
        )
    except Exception as e:
        return SkillCallResponse(
            success=False,
            error=str(e)
        )


@app.get("/api/v1/mcp/tools", tags=["MCP"])
async def list_mcp_tools():
    """列出 MCP 工具"""
    mcp = get_mcp()
    return mcp.list_tools()


@app.get("/api/v1/mcp/resources", tags=["MCP"])
async def list_mcp_resources():
    """列出 MCP 资源"""
    mcp = get_mcp()
    return mcp.list_resources()


@app.get("/api/v1/mcp/prompts", tags=["MCP"])
async def list_mcp_prompts():
    """列出 MCP Prompt 模板"""
    mcp = get_mcp()
    return mcp.list_prompts()


# ==================== 性能优化接口 ====================

@app.post("/api/v1/warmup", tags=["System"])
async def warmup():
    """预热接口 - 预加载所有模块"""
    import time
    start = time.time()
    
    get_agent()
    get_skill_registry()
    get_mcp()
    
    return {
        "status": "warmed up",
        "duration": time.time() - start
    }


# ==================== 启动事件（使用新的 lifespan 方式）====================

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app):
    """应用生命周期管理"""
    # 启动时不预加载（懒加载）
    logger.info("AI Assistant API started (lazy mode)")
    yield
    # 关闭时清理
    logger.info("AI Assistant API stopped")

# 设置 lifespan
app.router.lifespan_context = lifespan
