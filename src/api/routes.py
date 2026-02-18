"""
FastAPI 路由定义
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
import asyncio

from ..agent.core import Agent
from ..executor.sandbox import CodeSandbox
from ..skills.registry import SkillRegistry
from ..mcp.protocol import MCPProtocol

# 创建 FastAPI 应用
app = FastAPI(
    title="AI Assistant API",
    description="企业级 AI 自动化助手 API",
    version="0.1.0"
)

# 全局实例
_agent: Optional[Agent] = None
_skill_registry: Optional[SkillRegistry] = None
_mcp: Optional[MCPProtocol] = None


def get_agent() -> Agent:
    """获取 Agent 实例"""
    global _agent
    if _agent is None:
        _agent = Agent()
    return _agent


def get_skill_registry() -> SkillRegistry:
    """获取技能注册表"""
    global _skill_registry
    if _skill_registry is None:
        _skill_registry = SkillRegistry()
    return _skill_registry


def get_mcp() -> MCPProtocol:
    """获取 MCP 协议实例"""
    global _mcp
    if _mcp is None:
        _mcp = MCPProtocol()
    return _mcp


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
        "version": "0.1.0",
        "docs": "/docs"
    }


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health():
    """健康检查"""
    return HealthResponse(
        status="healthy",
        version="0.1.0",
        components={
            "agent": _agent is not None,
            "skills": _skill_registry is not None,
            "mcp": _mcp is not None
        }
    )


@app.post("/api/v1/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(request: ChatRequest):
    """
    对话接口
    
    处理用户消息并返回 Agent 响应
    """
    try:
        agent = get_agent()
        result = await agent.process(request.message)
        
        # Agent.process 返回字符串
        return ChatResponse(
            response=result if isinstance(result, str) else str(result),
            session_id=request.session_id or agent.session_id,
            intent=None
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/v1/execute", response_model=ExecuteResponse, tags=["Code"])
async def execute(request: ExecuteRequest):
    """
    代码执行接口
    
    在沙箱中执行代码（支持 Python、JavaScript、Bash）
    """
    import time
    
    start_time = time.time()
    
    try:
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
    """
    获取技能列表
    
    返回所有可用技能及其描述
    """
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
    """
    调用技能
    
    执行指定技能并返回结果
    """
    try:
        registry = get_skill_registry()
        result = await registry.call(request.name, **request.arguments)
        
        # SkillResult 是 Pydantic 模型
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


# ==================== 启动事件 ====================

@app.on_event("startup")
async def startup():
    """应用启动时初始化组件"""
    # 预初始化组件
    get_agent()
    get_skill_registry()
    get_mcp()
    print("AI Assistant API started")


@app.on_event("shutdown")
async def shutdown():
    """应用关闭时清理资源"""
    print("AI Assistant API stopped")
