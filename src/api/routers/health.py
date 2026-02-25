"""Health and readiness routes."""

from __future__ import annotations

from fastapi import APIRouter, Request
from starlette.responses import JSONResponse

from src import __version__ as APP_VERSION
from src.api.audit import audit_status
from src.api.health import build_health_report, build_readiness_report, collect_dependency_statuses
from src.api.metrics import metrics_status
from src.api.oidc import oidc_status
from src.api.rbac import rbac_status
from src.api.schemas import HealthResponse, ReadyResponse
from src.api.tracing import tracing_status
from src.deploy.rollout import rollout_status
from src.security.secrets import secrets_status
from config.security import get_security_info

router = APIRouter(tags=["System"])


@router.get("/health", response_model=HealthResponse)
async def health(request: Request) -> HealthResponse:
    from src.api import routes as routes_module

    dependencies = collect_dependency_statuses(request.app)
    components = {
        "agent": {"ok": True, "status": "healthy", "required": True},
        "skills_registry": {
            "ok": True,
            "status": "initialized" if routes_module._registry_cache is not None else "lazy",
            "required": True,
        },
        "mcp": {
            "ok": True,
            "status": "initialized" if routes_module._mcp_cache is not None else "lazy",
            "required": True,
        },
        "rate_limiter": {
            "ok": routes_module.Limiter is not None and routes_module.get_remote_address is not None,
            "status": (
                "healthy"
                if (routes_module.Limiter and routes_module.get_remote_address)
                else "degraded"
            ),
            "required": False,
        },
        "rbac": {**rbac_status(request.app), "required": False},
        "oidc": {**oidc_status(request.app), "required": False},
        "audit": {**audit_status(request.app), "required": False},
        "secrets": {**secrets_status(request.app), "required": False},
        "rollout": {**rollout_status(request.app), "required": False},
        "tracing": {**tracing_status(request.app), "required": False},
        "metrics": {**metrics_status(request.app), "required": False},
    }
    return HealthResponse(
        **build_health_report(
            request.app,
            version=APP_VERSION,
            components=components,
            dependencies=dependencies,
            extra={"security": get_security_info()},
        )
    )


@router.get("/ready", response_model=ReadyResponse)
async def ready(request: Request) -> ReadyResponse | JSONResponse:
    from src.api import routes as routes_module

    dependencies = collect_dependency_statuses(request.app)
    components = {
        "agent": {"ok": True, "status": "ready", "required": True},
        "skills_registry": {"ok": False, "status": "unknown", "required": True},
        "mcp": {"ok": False, "status": "unknown", "required": True},
    }

    try:
        routes_module.get_skill_registry()
        components["skills_registry"] = {"ok": True, "status": "ready", "required": True}
    except Exception as exc:  # pragma: no cover - runtime dependency failure
        components["skills_registry"] = {
            "ok": False,
            "status": "unhealthy",
            "required": True,
            "error": str(exc),
        }

    try:
        routes_module.get_mcp()
        components["mcp"] = {"ok": True, "status": "ready", "required": True}
    except Exception as exc:  # pragma: no cover
        components["mcp"] = {
            "ok": False,
            "status": "unhealthy",
            "required": True,
            "error": str(exc),
        }

    readiness = build_readiness_report(
        request.app,
        version=APP_VERSION,
        required_components=components,
        dependencies=dependencies,
    )
    if readiness["ready"]:
        return ReadyResponse(**readiness)
    return JSONResponse(status_code=503, content=readiness)
