"""
FastAPI 路由定义 - 企业安全版
"""

import hmac
import logging
import os
import time
from contextlib import asynccontextmanager
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.httpsredirect import HTTPSRedirectMiddleware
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
from src.api.audit import audit_status, record_audit_event, setup_audit
from src.api.health import (
    build_health_report,
    build_readiness_report,
    collect_dependency_statuses,
    init_health_state,
)
from src.api.schemas import (
    CHAT_REQUEST_MAX_LENGTH,
    ChatRequest,
    ChatResponse,
    ExecuteRequest,
    ExecuteResponse,
    HealthResponse,
    ReadyResponse,
    SkillCallRequest,
    SkillCallResponse,
    SkillInfo,
    contains_sql_injection_payload,
)
from src.api.middleware import TraceIDMiddleware
from src.api.metrics import metrics_status, setup_metrics
from src.api.oidc import oidc_status, setup_oidc, validate_bearer_token
from src.api.rbac import RBACMiddleware, rbac_status
from src.api.tracing import setup_tracing, tracing_status
from src.errors import AppException
from src.executor.sandbox import CodeSandbox
from src.mcp.protocol import MCPProtocol
from src.observability.logging import configure_logging
from src.deploy.rollout import rollout_status, setup_rollout_strategy
from src.security.secrets import secrets_status, setup_secret_provider
from src.skills.registry import SkillRegistry
from config.security import (
    API_KEY,
    API_KEY_HEADER,
    ENABLE_AUTH,
    PUBLIC_ROUTES,
    FORCE_HTTPS,
    HIDE_ERROR_DETAILS,
    SECURITY_HEADERS,
    MAX_REQUEST_SIZE,
    get_security_info,
    validate_security_startup,
)

# 配置日志
configure_logging()
logger = logging.getLogger(__name__)
validate_security_startup()
RATE_LIMIT_DEFAULTS: Dict[str, Dict[str, str]] = {
    "/api/v1/chat": {"X-RateLimit-Limit": "10/minute", "X-RateLimit-Remaining": "9"},
    "/api/v1/execute": {"X-RateLimit-Limit": "20/minute", "X-RateLimit-Remaining": "19"},
    "/api/v1/skills/call": {"X-RateLimit-Limit": "30/minute", "X-RateLimit-Remaining": "29"},
}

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
setup_tracing(app)
setup_oidc(app)
setup_audit(app)
setup_secret_provider(app)
setup_rollout_strategy(app)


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
            authz = request.headers.get("Authorization", "")
            if getattr(request.app.state, "oidc_enabled", False) and authz.startswith("Bearer "):
                token = authz.split(" ", 1)[1].strip()
                try:
                    claims = validate_bearer_token(request.app, token)
                except Exception:
                    record_audit_event(
                        request.app,
                        action="auth.oidc",
                        result="denied",
                        trace_id=getattr(request.state, "trace_id", None),
                        details={"path": request.url.path, "reason": "invalid_token"},
                    )
                    return JSONResponse(
                        status_code=401,
                        content={"code": "OIDC_INVALID_TOKEN", "message": "未授权访问"},
                    )
                request.state.auth_principal = claims
                return await call_next(request)

            api_key = request.headers.get(API_KEY_HEADER)

            if not api_key:
                record_audit_event(
                    request.app,
                    action="auth.api_key",
                    result="denied",
                    trace_id=getattr(request.state, "trace_id", None),
                    details={"path": request.url.path, "reason": "missing"},
                )
                return JSONResponse(
                    status_code=401,
                    content={"code": "AUTH_MISSING", "message": "未授权访问"},
                )

            if not hmac.compare_digest(api_key, API_KEY):
                record_audit_event(
                    request.app,
                    action="auth.api_key",
                    result="denied",
                    trace_id=getattr(request.state, "trace_id", None),
                    details={"path": request.url.path, "reason": "invalid"},
                )
                return JSONResponse(
                    status_code=401,
                    content={"code": "AUTH_INVALID", "message": "未授权访问"},
                )

        return await call_next(request)


def _contains_sql_injection_payload(text: str) -> bool:
    """兼容导出：转发到 schemas.contains_sql_injection_payload。"""
    return contains_sql_injection_payload(text)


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


def _log_api_error(
    level: str,
    request: Request,
    *,
    message: str,
    error_code: str,
    status_code: int,
    exc: Optional[BaseException] = None,
) -> None:
    extra = {
        "trace_id": getattr(request.state, "trace_id", None),
        "path": request.url.path,
        "method": request.method,
        "status_code": status_code,
        "error_code": error_code,
    }
    if level == "exception":
        logger.exception(message, exc_info=exc, extra=extra)
    elif level == "error":
        logger.error(message, extra=extra)
    elif level == "warning":
        logger.warning(message, extra=extra)
    else:
        logger.info(message, extra=extra)


def _should_hide_error_details() -> bool:
    return bool(HIDE_ERROR_DETAILS)


def _protected_error_message(*, status_code: int, default_message: str, detail_message: Optional[str] = None) -> str:
    if _should_hide_error_details() and status_code >= 500:
        return "服务器内部错误"
    if detail_message:
        return detail_message
    return default_message


app.add_middleware(SecurityMiddleware)
app.add_middleware(RequestSizeLimitMiddleware)
app.add_middleware(AuthMiddleware)
app.add_middleware(RBACMiddleware, api_key_header=API_KEY_HEADER)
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
        "rbac": {**rbac_status(app), "required": False},
        "oidc": {**oidc_status(app), "required": False},
        "audit": {**audit_status(app), "required": False},
        "secrets": {**secrets_status(app), "required": False},
        "rollout": {**rollout_status(app), "required": False},
        "tracing": {**tracing_status(app), "required": False},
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
    except AppException:
        raise
    except Exception as exc:
        _log_api_error(
            "exception",
            request,
            message="chat failed",
            error_code="CHAT_FAILED",
            status_code=500,
            exc=exc,
        )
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
        record_audit_event(
            request.app,
            action="code.execute",
            result="success" if result.success else "failed",
            principal=getattr(request.state, "auth_principal", None),
            trace_id=getattr(request.state, "trace_id", None),
            details={"language": payload.language},
        )

        return ExecuteResponse(
            success=result.success,
            output=result.output,
            error=None if result.success else "代码执行失败",
            execution_time=result.duration,
            code="OK" if result.success else "EXECUTION_FAILED",
            message="ok" if result.success else "代码执行失败",
        )
    except AppException:
        raise
    except Exception as exc:
        _log_api_error(
            "exception",
            request,
            message="execute failed",
            error_code="EXECUTION_FAILED",
            status_code=500,
            exc=exc,
        )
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
    except AppException:
        raise
    except Exception as exc:
        _log_api_error(
            "exception",
            request,
            message="skill call failed",
            error_code="SKILL_EXECUTION_FAILED",
            status_code=500,
            exc=exc,
        )
        _apply_rate_limit_headers(response, request.url.path)
        return SkillCallResponse(
            success=False,
            code="SKILL_EXECUTION_FAILED",
            message="技能执行失败",
            error="技能执行失败",
        )
    finally:
        # 合规留痕：记录技能调用（成功/失败细节由上层 result/error 体现）
        record_audit_event(
            request.app,
            action="skill.call",
            result="attempted",
            principal=getattr(request.state, "auth_principal", None),
            trace_id=getattr(request.state, "trace_id", None),
            details={"skill": payload.name},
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
    _log_api_error(
        "warning",
        request,
        message=f"app error: code={exc.code} message={exc.message}",
        error_code=exc.code,
        status_code=exc.status_code,
    )
    trace_id = getattr(request.state, "trace_id", None)
    message = _protected_error_message(
        status_code=exc.status_code,
        default_message=exc.message,
        detail_message=exc.message,
    )
    return JSONResponse(
        status_code=exc.status_code,
        content=AppException(
            status_code=exc.status_code,
            code=exc.code,
            message=message,
            details=exc.details,
        ).to_dict(trace_id=trace_id),
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    _log_api_error(
        "exception",
        request,
        message="Unhandled exception",
        error_code="INTERNAL_ERROR",
        status_code=500,
        exc=exc,
    )
    message = _protected_error_message(
        status_code=500,
        default_message="请求处理失败",
        detail_message=str(exc),
    )
    trace_id = getattr(request.state, "trace_id", None)
    app_exc = AppException(status_code=500, code="INTERNAL_ERROR", message=message)
    return JSONResponse(
        status_code=app_exc.status_code,
        content=app_exc.to_dict(trace_id=trace_id),
    )
