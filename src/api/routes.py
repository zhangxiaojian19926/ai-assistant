"""
FastAPI 路由定义 - 企业安全版
"""

import hmac
import logging
import os
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, Request
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from src import __version__ as APP_VERSION
from src.agent.core import Agent
from src.agent.session_store import SessionStore
from src.executor.sandbox import CodeSandbox
from src.mcp.protocol import MCPProtocol
from src.skills.registry import SkillRegistry
from config.security import (
    API_KEY,
    API_KEY_HEADER,
    ENABLE_AUTH,
    PUBLIC_ROUTES,
    MAX_CODE_LENGTH,
    MAX_MESSAGE_LENGTH,
    FORCE_HTTPS,
    HIDE_ERROR_DETAILS,
    SECURITY_HEADERS,
    MAX_REQUEST_SIZE,
    get_security_info,
    validate_security_startup,
)

# 配置日志
logger = logging.getLogger(__name__)
validate_security_startup()

DEFAULT_SKILL_WHITELIST = {"code_execute", "code_generate", "qa", "web_search"}
SKILL_WHITELIST = {
    skill.strip() for skill in os.getenv("SKILL_WHITELIST", "").split(",") if skill.strip()
} or DEFAULT_SKILL_WHITELIST


class AppError(Exception):
    """业务异常"""

    def __init__(self, status_code: int, code: str, message: str):
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(message)


# 创建 FastAPI 应用
app = FastAPI(
    title="AI Assistant API",
    description="企业级 AI 自动化助手 API - 安全版",
    version=APP_VERSION,
)


# ==================== 安全中间件 ====================


class SecurityMiddleware(BaseHTTPMiddleware):
    """安全中间件 - 添加安全头"""

    async def dispatch(self, request, call_next):
        response = await call_next(request)

        for header, value in SECURITY_HEADERS.items():
            response.headers[header] = value

        return response


class RequestSizeLimitMiddleware(BaseHTTPMiddleware):
    """请求体大小限制中间件"""

    async def dispatch(self, request, call_next):
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > MAX_REQUEST_SIZE:
            return JSONResponse(
                status_code=413,
                content={"code": "REQUEST_TOO_LARGE", "message": "请求体过大"},
            )

        body = await request.body()
        if len(body) > MAX_REQUEST_SIZE:
            return JSONResponse(
                status_code=413,
                content={"code": "REQUEST_TOO_LARGE", "message": "请求体过大"},
            )

        request._body = body
        return await call_next(request)


class AuthMiddleware(BaseHTTPMiddleware):
    """认证中间件"""

    async def dispatch(self, request, call_next):
        if request.url.path in PUBLIC_ROUTES:
            return await call_next(request)

        if request.url.path.startswith(("/docs", "/redoc", "/openapi")):
            return await call_next(request)

        if ENABLE_AUTH:
            api_key = request.headers.get(API_KEY_HEADER)

            if not api_key:
                return JSONResponse(
                    status_code=401,
                    content={"code": "AUTH_MISSING", "message": "未授权访问"},
                )

            if not hmac.compare_digest(api_key, API_KEY):
                return JSONResponse(
                    status_code=401,
                    content={"code": "AUTH_INVALID", "message": "未授权访问"},
                )

        return await call_next(request)


app.add_middleware(SecurityMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(AuthMiddleware)

if FORCE_HTTPS:
    app.add_middleware(HTTPSRedirectMiddleware)

# ==================== 模块实例 ====================

_registry_cache: Optional[SkillRegistry] = None
_mcp_cache: Optional[MCPProtocol] = None
_session_store = SessionStore()


def get_agent() -> Agent:
    """获取无状态 Agent（每次新建）"""
    return Agent(memory=_session_store.memory)


def get_skill_registry() -> SkillRegistry:
    """获取技能注册表（缓存）"""
    global _registry_cache
    if _registry_cache is None:
        _registry_cache = SkillRegistry()
        logger.debug("SkillRegistry 初始化完成")
    return _registry_cache


def get_mcp() -> MCPProtocol:
    """获取 MCP 协议实例（缓存）"""
    global _mcp_cache
    if _mcp_cache is None:
        _mcp_cache = MCPProtocol()
        logger.debug("MCPProtocol 初始化完成")
    return _mcp_cache


# ==================== 请求/响应模型 ====================


class ChatRequest(BaseModel):
    """对话请求"""

    message: str = Field(..., max_length=MAX_MESSAGE_LENGTH)
    session_id: str = Field(..., min_length=1)

    @field_validator("message")
    @classmethod
    def validate_message(cls, v):
        if len(v) > MAX_MESSAGE_LENGTH:
            raise ValueError(f"消息长度不能超过 {MAX_MESSAGE_LENGTH} 字符")
        return v


class ChatResponse(BaseModel):
    """对话响应"""

    response: str
    session_id: str
    intent: Optional[str] = None


class ExecuteRequest(BaseModel):
    """代码执行请求"""

    code: str = Field(..., max_length=MAX_CODE_LENGTH)
    language: str = "python"
    timeout: int = Field(default=30, ge=1, le=60)

    @field_validator("code")
    @classmethod
    def validate_code(cls, v):
        if len(v) > MAX_CODE_LENGTH:
            raise ValueError(f"代码长度不能超过 {MAX_CODE_LENGTH} 字符")
        return v


class ExecuteResponse(BaseModel):
    """代码执行响应"""

    success: bool
    output: Optional[str] = None
    error: Optional[str] = None
    execution_time: float
    code: str = "OK"
    message: str = "ok"


class SkillCallRequest(BaseModel):
    """技能调用请求"""

    name: str
    arguments: Dict[str, Any] = {}


class SkillCallResponse(BaseModel):
    """技能调用响应"""

    success: bool
    result: Optional[Any] = None
    error: Optional[str] = None
    code: str = "OK"
    message: str = "ok"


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
    return {
        "name": "AI Assistant",
        "version": APP_VERSION,
        "docs": "/docs",
    }


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health():
    return HealthResponse(
        status="healthy",
        version=APP_VERSION,
        components={
            "agent": True,
            "skills": _registry_cache is not None,
            "mcp": _mcp_cache is not None,
        },
    )


@app.get("/security", tags=["System"])
async def security_status():
    return get_security_info()


@app.post("/api/v1/chat", response_model=ChatResponse, tags=["Chat"])
async def chat(request: ChatRequest):
    try:
        agent = get_agent()
        result = await agent.process(request.message, session_id=request.session_id)

        return ChatResponse(
            response=result if isinstance(result, str) else str(result),
            session_id=request.session_id,
            intent=None,
        )
    except Exception as exc:
        logger.exception("chat failed")
        raise AppError(status_code=500, code="CHAT_FAILED", message="请求处理失败") from exc


@app.post("/api/v1/execute", response_model=ExecuteResponse, tags=["Code"])
async def execute(request: ExecuteRequest):
    import time

    start_time = time.time()

    try:
        sandbox = CodeSandbox(timeout=request.timeout, use_docker=True)
        result = await sandbox.run(request.code, language=request.language)

        return ExecuteResponse(
            success=result.success,
            output=result.output,
            error=None if result.success else "代码执行失败",
            execution_time=result.duration,
            code="OK" if result.success else "EXECUTION_FAILED",
            message="ok" if result.success else "代码执行失败",
        )
    except Exception as exc:
        logger.exception("execute failed")
        return ExecuteResponse(
            success=False,
            error="代码执行失败",
            execution_time=time.time() - start_time,
            code="EXECUTION_FAILED",
            message="代码执行失败",
        )


@app.get("/api/v1/skills", response_model=List[SkillInfo], tags=["Skills"])
async def list_skills():
    registry = get_skill_registry()
    skills = registry.list()

    return [
        SkillInfo(
            name=s["name"],
            description=s["description"],
            parameters=s.get("parameters", {}),
        )
        for s in skills
    ]


@app.post("/api/v1/skills/call", response_model=SkillCallResponse, tags=["Skills"])
async def call_skill(request: SkillCallRequest):
    if request.name not in SKILL_WHITELIST:
        return SkillCallResponse(
            success=False,
            code="SKILL_FORBIDDEN",
            message="技能不允许调用",
            error="技能不允许调用",
        )

    try:
        registry = get_skill_registry()
        result = await registry.call(request.name, **request.arguments)

        return SkillCallResponse(
            success=result.success,
            result={"output": result.output, "data": result.data} if result.success else None,
            error=None if result.success else "技能执行失败",
            code="OK" if result.success else "SKILL_EXECUTION_FAILED",
            message="ok" if result.success else "技能执行失败",
        )
    except Exception as exc:
        logger.exception("skill call failed")
        return SkillCallResponse(
            success=False,
            code="SKILL_EXECUTION_FAILED",
            message="技能执行失败",
            error="技能执行失败",
        )


@app.get("/api/v1/mcp/tools", tags=["MCP"])
async def list_mcp_tools():
    mcp = get_mcp()
    return mcp.list_tools()


@app.get("/api/v1/mcp/resources", tags=["MCP"])
async def list_mcp_resources():
    mcp = get_mcp()
    return mcp.list_resources()


@app.get("/api/v1/mcp/prompts", tags=["MCP"])
async def list_mcp_prompts():
    mcp = get_mcp()
    return mcp.list_prompts()


@app.post("/api/v1/warmup", tags=["System"])
async def warmup():
    import time

    start = time.time()

    get_agent()
    get_skill_registry()
    get_mcp()

    return {
        "status": "warmed up",
        "duration": time.time() - start,
    }


# ==================== 启动事件 ====================


@asynccontextmanager
async def lifespan(app):
    logger.info("AI Assistant API started (secure mode)")
    yield
    logger.info("AI Assistant API stopped")


app.router.lifespan_context = lifespan


# ==================== 异常处理器 ====================


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    logger.warning("app error: code=%s message=%s", exc.code, exc.message)
    return JSONResponse(
        status_code=exc.status_code,
        content={"code": exc.code, "message": exc.message},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception", exc_info=True)
    message = "服务器内部错误" if HIDE_ERROR_DETAILS else "请求处理失败"
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR", "message": message},
    )
