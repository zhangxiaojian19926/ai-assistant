"""
健康检查与就绪检查辅助模块。
"""

from __future__ import annotations

import time
from typing import Any, Callable, Dict, Optional


HealthChecker = Callable[[], Any]


def init_health_state(app) -> None:
    """初始化健康检查相关状态。"""
    if getattr(app.state, "health_initialized", False):
        return

    app.state.started_at = getattr(app.state, "started_at", time.time())
    # 可由外部注入：
    # - app.state.database_checker -> bool | dict
    # - app.state.cache_checker -> bool | dict
    # - app.state.health_checkers -> {name: callable}
    app.state.health_initialized = True


def _normalize_probe_result(name: str, result: Any, required: bool = False) -> Dict[str, Any]:
    if isinstance(result, dict):
        status = str(result.get("status", "unknown"))
        return {
            "name": name,
            "status": status,
            "ok": bool(result.get("ok", status in {"healthy", "ready", "up", "not_configured"})),
            "required": required,
            **{k: v for k, v in result.items() if k not in {"name", "required"}},
        }

    ok = bool(result)
    return {
        "name": name,
        "status": "healthy" if ok else ("not_configured" if not required else "unhealthy"),
        "ok": ok if required else True if result is None else ok,
        "required": required,
    }


def _run_checker(name: str, checker: Optional[HealthChecker], required: bool = False) -> Dict[str, Any]:
    if checker is None:
        return {
            "name": name,
            "status": "not_configured",
            "ok": not required,
            "required": required,
        }
    try:
        result = checker()
        return _normalize_probe_result(name, result, required=required)
    except Exception as exc:  # pragma: no cover - 运行时依赖状态
        return {
            "name": name,
            "status": "unhealthy",
            "ok": False,
            "required": required,
            "error": str(exc),
        }


def collect_dependency_statuses(app) -> Dict[str, Dict[str, Any]]:
    """收集依赖状态（数据库/缓存/其他扩展依赖）。"""
    custom = getattr(app.state, "health_checkers", {}) or {}

    dependencies = {
        "database": _run_checker("database", getattr(app.state, "database_checker", None), required=False),
        "cache": _run_checker("cache", getattr(app.state, "cache_checker", None), required=False),
    }
    for name, checker in custom.items():
        if name in dependencies:
            continue
        dependencies[name] = _run_checker(name, checker, required=False)
    return dependencies


def build_health_report(
    app,
    *,
    version: str,
    components: Dict[str, Any],
    dependencies: Dict[str, Dict[str, Any]],
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    started_at = getattr(app.state, "started_at", None)
    uptime = max(0.0, time.time() - started_at) if started_at else None

    critical_ok = True
    for component in components.values():
        if isinstance(component, dict):
            if component.get("required") and not component.get("ok", False):
                critical_ok = False
        elif component is False:
            critical_ok = False

    health_status = "healthy" if critical_ok else "degraded"
    report = {
        "status": health_status,
        "version": version,
        "uptime_seconds": round(uptime, 3) if uptime is not None else None,
        "timestamp": int(time.time()),
        "components": components,
        "dependencies": dependencies,
    }
    if extra:
        report.update(extra)
    return report


def build_readiness_report(
    app,
    *,
    version: str,
    required_components: Dict[str, Dict[str, Any]],
    dependencies: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    required_component_ok = all(item.get("ok", False) for item in required_components.values())
    required_dependency_ok = all(dep.get("ok", True) for dep in dependencies.values() if dep.get("required"))
    ready = required_component_ok and required_dependency_ok

    return {
        "status": "ready" if ready else "not_ready",
        "ready": ready,
        "version": version,
        "timestamp": int(time.time()),
        "components": required_components,
        "dependencies": dependencies,
    }
