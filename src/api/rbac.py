"""
RBAC 权限模型与授权中间件。
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, Optional, Set

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from src.api.audit import record_audit_event


class Role(str, Enum):
    READONLY = "readonly"
    OPERATOR = "operator"
    ADMIN = "admin"


class Permission(str, Enum):
    API_READ = "api:read"
    CODE_EXECUTE = "code:execute"
    SKILL_CALL = "skill:call"
    MCP_READ = "mcp:read"
    SYSTEM_WARMUP = "system:warmup"


ROLE_PERMISSIONS: Dict[Role, Set[Permission]] = {
    Role.READONLY: {Permission.API_READ, Permission.MCP_READ},
    Role.OPERATOR: {
        Permission.API_READ,
        Permission.MCP_READ,
        Permission.CODE_EXECUTE,
        Permission.SKILL_CALL,
        Permission.SYSTEM_WARMUP,
    },
    Role.ADMIN: set(Permission),
}


def _permission_for_request(path: str, method: str) -> Optional[Permission]:
    method = method.upper()

    if path.startswith("/api/v1/mcp/"):
        return Permission.MCP_READ
    if path == "/api/v1/skills" and method == "GET":
        return Permission.API_READ
    if path == "/api/v1/skills/call" and method == "POST":
        return Permission.SKILL_CALL
    if path == "/api/v1/execute" and method == "POST":
        return Permission.CODE_EXECUTE
    if path == "/api/v1/chat" and method == "POST":
        return Permission.API_READ
    if path == "/api/v1/warmup" and method == "POST":
        return Permission.SYSTEM_WARMUP
    return None


def _resolve_role(app, api_key: Optional[str]) -> Optional[Role]:
    if not api_key:
        return None
    role_map = getattr(app.state, "api_key_roles", None) or {}
    raw = role_map.get(api_key)
    if raw is None:
        return None
    try:
        return raw if isinstance(raw, Role) else Role(str(raw))
    except ValueError:
        return None


def _is_allowed(role: Optional[Role], permission: Optional[Permission]) -> bool:
    if permission is None:
        return True
    if role is None:
        # 未配置 RBAC 映射时保持向后兼容：放行
        return True
    return permission in ROLE_PERMISSIONS.get(role, set())


class RBACMiddleware(BaseHTTPMiddleware):
    """基于 API Key -> Role 映射执行 RBAC 授权。"""

    def __init__(self, app, api_key_header: str = "X-API-Key"):
        super().__init__(app)
        self.api_key_header = api_key_header

    async def dispatch(self, request, call_next):
        permission = _permission_for_request(request.url.path, request.method)
        api_key = request.headers.get(self.api_key_header)
        role = _resolve_role(request.app, api_key)

        if not _is_allowed(role, permission):
            record_audit_event(
                request.app,
                action="rbac.deny",
                result="forbidden",
                principal={
                    "api_key": api_key,
                    "role": role.value if isinstance(role, Role) else None,
                },
                trace_id=getattr(request.state, "trace_id", None),
                details={
                    "path": request.url.path,
                    "method": request.method,
                    "permission": permission.value if isinstance(permission, Permission) else None,
                },
            )
            return JSONResponse(
                status_code=403,
                content={"code": "FORBIDDEN", "message": "权限不足，禁止访问"},
            )

        request.state.rbac_role = role.value if isinstance(role, Role) else None
        request.state.rbac_permission = permission.value if isinstance(permission, Permission) else None
        return await call_next(request)


def rbac_status(app) -> dict:
    role_map = getattr(app.state, "api_key_roles", None) or {}
    enabled = bool(role_map)
    return {
        "status": "healthy" if enabled else "degraded",
        "enabled": enabled,
        "mapped_api_keys": len(role_map),
        "roles_supported": [r.value for r in Role],
    }
