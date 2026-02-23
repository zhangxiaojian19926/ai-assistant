"""
FastAPI 路由定义 - 企业安全版
"""

import hmac
import logging
import os
import re
import time
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
from pydantic import BaseModel, Field, field_validator
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
try:
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address
    try:
        from slowapi import _rate_limit_exceeded_handler
    except Exception:  # pragma: no cover - 兼容不同 slowapi 版本
        from slowapi.extension import _rate_limit_exceeded_handler
except Exception as exc:  # pragma: no cover - 依赖可选
    Limiter = None
    RateLimitExceeded = None
    get_remote_address = None
    _rate_limit_exceeded_handler = None
    slowapi_import_error = exc
else:
    slowapi_import_error = None

from src import __version__ as APP_VERSION
from src.agent.core import Agent
from src.agent.session_store import SessionStore
from src.api.health import (
    build_health_report,
    build_readiness_report,
    collect_dependency_statuses,
    init_health_state,
)
from src.api.middleware import TraceIDMiddleware
from src.api.metrics import metrics_status, setup_metrics
from src.errors import AppException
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
CHAT_REQUEST_MAX_LENGTH = min(MAX_MESSAGE_LENGTH, 10000)
RATE_LIMIT_DEFAULTS: Dict[str, Dict[str, str]] = {
    "/api/v1/chat": {"X-RateLimit-Limit": "10/minute", "X-RateLimit-Remaining": "9"},
    "/api/v1/execute": {"X-RateLimit-Limit": "20/minute", "X-RateLimit-Remaining": "19"},
    "/api/v1/skills/call": {"X-RateLimit-Limit": "30/minute", "X-RateLimit-Remaining": "29"},
}
SQLI_PATTERNS = (
    re.compile(r"(?i)(?:'|%27)\s*or\s+1\s*=\s*1"),
    re.compile(r"(?i)\bunion\b\s+\bselect\b"),
    re.compile(r"(?i)--\s*$"),
    re.compile(r"(?i);\s*drop\s+table\b"),
)

DEFAULT_SKILL_WHITELIST = {"code_execute", "code_generate", "qa", "web_search"}
SKILL_WHITELIST = {
    skill.strip() for skill in os.getenv("SKILL_WHITELIST", "").split(",") if skill.strip()
} or DEFAULT_SKILL_WHITELIST
OBSERVABILITY_PUBLIC_ROUTES = {"/metrics", "/ready"}


# 创建 FastAPI 应用
app = FastAPI(
    title="AI Assistant API",
    description="企业级 AI 自动化助手 API - 安全版",
    version=APP_VERSION,
)
init_health_state(app)
setup_metrics(app)


class _NoopLimiter:
    """slowapi 不可用时的降级限流器"""

    def limit(self, *_args, **_kwargs):
        def decorator(func):
            return func

        return decorator


if Limiter and get_remote_address:
    limiter = Limiter(key_func=get_remote_address)
else:
    limiter = _NoopLimiter()
    logger.warning("slowapi 未安装或导入失败，限流降级为 no-op: %s", slowapi_import_error)

app.state.limiter = limiter
if RateLimitExceeded and _rate_limit_exceeded_handler:
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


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
        return await call_next(request)


class AuthMiddleware(BaseHTTPMiddleware):
    """认证中间件"""

    async def dispatch(self, request, call_next):
        if request.url.path in PUBLIC_ROUTES or request.url.path in OBSERVABILITY_PUBLIC_ROUTES:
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


def _contains_sql_injection_payload(text: str) -> bool:
    """检测常见 SQL 注入载荷（保守规则，避免误伤正常文本）。"""
    if not text:
        return False
    normalized = text.strip()
    return any(pattern.search(normalized) for pattern in SQLI_PATTERNS)


def _build_rate_limit_headers(path: str, override: Optional[Dict[str, Any]] = None) -> Dict[str, str]:
    headers = dict(RATE_LIMIT_DEFAULTS.get(path, {}))
    if override:
        if "limit" in override and override["limit"] is not None:
            headers["X-RateLimit-Limit"] = str(override["limit"])
        if "remaining" in override and override["remaining"] is not None:
            headers["X-RateLimit-Remaining"] = str(override["remaining"])
        if "reset" in override and override["reset"] is not None:
            headers["X-RateLimit-Reset"] = str(override["reset"])
    return headers


def _check_rate_limit_compat(request: Request) -> Optional[JSONResponse]:
    """测试/降级环境的限流钩子（默认 no-op）。"""
    checker = getattr(request.app.state, "rate_limit_checker", None)
    if not callable(checker):
        return None

    decision = checker(request)
    if decision and decision.get("limited"):
        headers = _build_rate_limit_headers(request.url.path, decision)
        return JSONResponse(
            status_code=429,
            content={"code": "RATE_LIMITED", "message": "请求过于频繁"},
            headers=headers,
        )
    return None


def _apply_rate_limit_headers(response: Response, path: str, override: Optional[Dict[str, Any]] = None) -> None:
    for header, value in _build_rate_limit_headers(path, override).items():
        response.headers.setdefault(header, value)


app.add_middleware(SecurityMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(AuthMiddleware)
app.add_middleware(TraceIDMiddleware)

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

    message: str = Field(..., max_length=CHAT_REQUEST_MAX_LENGTH)
    session_id: str = Field(..., min_length=1)

    @field_validator("message")
    @classmethod
    def validate_message(cls, v):
        if len(v) > CHAT_REQUEST_MAX_LENGTH:
            raise ValueError(f"消息长度不能超过 {CHAT_REQUEST_MAX_LENGTH} 字符")
        if _contains_sql_injection_payload(v):
            raise ValueError("检测到疑似 SQL 注入载荷")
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
    components: Dict[str, Any]
    dependencies: Dict[str, Any] = {}
    security: Optional[Dict[str, Any]] = None
    uptime_seconds: Optional[float] = None
    timestamp: Optional[int] = None


class ReadyResponse(BaseModel):
    """就绪检查响应"""

    status: str
    ready: bool
    version: str
    components: Dict[str, Any]
    dependencies: Dict[str, Any]
    timestamp: int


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
    dependencies = collect_dependency_statuses(app)
    components = {
        "agent": {"ok": True, "status": "healthy", "required": True},
        "skills_registry": {
            "ok": True,
            "status": "initialized" if _registry_cache is not None else "lazy",
            "required": True,
        },
        "mcp": {
            "ok": True,
            "status": "initialized" if _mcp_cache is not None else "lazy",
            "required": True,
        },
        "rate_limiter": {
            "ok": Limiter is not None and get_remote_address is not None,
            "status": "healthy" if (Limiter and get_remote_address) else "degraded",
            "required": False,
        },
        "metrics": {**metrics_status(app), "required": False},
    }
    return HealthResponse(
        **build_health_report(
            app,
            version=APP_VERSION,
            components=components,
            dependencies=dependencies,
            extra={"security": get_security_info()},
        )
    )


@app.get("/ready", response_model=ReadyResponse, tags=["System"])
async def ready():
    dependencies = collect_dependency_statuses(app)
    components = {
        "agent": {"ok": True, "status": "ready", "required": True},
        "skills_registry": {"ok": False, "status": "unknown", "required": True},
        "mcp": {"ok": False, "status": "unknown", "required": True},
    }

    try:
        get_skill_registry()
        components["skills_registry"] = {"ok": True, "status": "ready", "required": True}
    except Exception as exc:  # pragma: no cover - runtime dependency failure
        components["skills_registry"] = {
            "ok": False,
            "status": "unhealthy",
            "required": True,
            "error": str(exc),
        }

    try:
        get_mcp()
        components["mcp"] = {"ok": True, "status": "ready", "required": True}
    except Exception as exc:  # pragma: no cover
        components["mcp"] = {
            "ok": False,
            "status": "unhealthy",
            "required": True,
            "error": str(exc),
        }

    readiness = build_readiness_report(
        app,
        version=APP_VERSION,
        required_components=components,
        dependencies=dependencies,
    )
    if readiness["ready"]:
        return ReadyResponse(**readiness)
    return JSONResponse(status_code=503, content=readiness)


@app.get("/security", tags=["System"])
async def security_status():
    return get_security_info()


@app.post("/api/v1/chat", response_model=ChatResponse, tags=["Chat"])
@limiter.limit("10/minute")
async def chat(request: Request, payload: ChatRequest, response: Response):
    limited = _check_rate_limit_compat(request)
    if limited is not None:
        return limited
    try:
        agent = get_agent()
        result = await agent.process(payload.message, session_id=payload.session_id)
        _apply_rate_limit_headers(response, request.url.path)

        return ChatResponse(
            response=result if isinstance(result, str) else str(result),
            session_id=payload.session_id,
            intent=None,
        )
    except ValueError as exc:
        logger.warning("chat validation failed: %s", exc)
        raise AppException(status_code=400, code="INVALID_INPUT", message=str(exc)) from exc
    except Exception as exc:
        logger.exception("chat failed")
        raise AppException(status_code=500, code="CHAT_FAILED", message="请求处理失败") from exc


@app.post("/api/v1/execute", response_model=ExecuteResponse, tags=["Code"])
@limiter.limit("20/minute")
async def execute(request: Request, payload: ExecuteRequest, response: Response):
    import time

    start_time = time.time()
    limited = _check_rate_limit_compat(request)
    if limited is not None:
        return limited

    try:
        sandbox = CodeSandbox(timeout=payload.timeout, use_docker=True)
        result = await sandbox.run(payload.code, language=payload.language)
        _apply_rate_limit_headers(response, request.url.path)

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
@limiter.limit("30/minute")
async def call_skill(request: Request, payload: SkillCallRequest, response: Response):
    limited = _check_rate_limit_compat(request)
    if limited is not None:
        return limited
    if payload.name not in SKILL_WHITELIST:
        _apply_rate_limit_headers(response, request.url.path)
        return SkillCallResponse(
            success=False,
            code="SKILL_FORBIDDEN",
            message="技能不允许调用",
            error="技能不允许调用",
        )

    try:
        registry = get_skill_registry()
        result = await registry.call(payload.name, **payload.arguments)
        _apply_rate_limit_headers(response, request.url.path)

        return SkillCallResponse(
            success=result.success,
            result={"output": result.output, "data": result.data} if result.success else None,
            error=None if result.success else "技能执行失败",
            code="OK" if result.success else "SKILL_EXECUTION_FAILED",
            message="ok" if result.success else "技能执行失败",
        )
    except Exception as exc:
        logger.exception("skill call failed")
        _apply_rate_limit_headers(response, request.url.path)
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


@app.exception_handler(AppException)
async def app_error_handler(request: Request, exc: AppException):
    logger.warning("app error: code=%s message=%s", exc.code, exc.message)
    trace_id = getattr(request.state, "trace_id", None)
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_dict(trace_id=trace_id),
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error("Unhandled exception", exc_info=True)
    message = "服务器内部错误" if HIDE_ERROR_DETAILS else "请求处理失败"
    trace_id = getattr(request.state, "trace_id", None)
    app_exc = AppException(status_code=500, code="INTERNAL_ERROR", message=message)
    return JSONResponse(
        status_code=app_exc.status_code,
        content=app_exc.to_dict(trace_id=trace_id),
    )
