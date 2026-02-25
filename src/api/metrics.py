"""
API Prometheus 指标集成。
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Optional

from starlette.middleware.base import BaseHTTPMiddleware

try:  # pragma: no cover - 可选依赖
    from prometheus_client import Counter, Gauge, Histogram
except Exception as exc:  # pragma: no cover
    Counter = Gauge = Histogram = None
    _prometheus_client_import_error = exc
else:
    _prometheus_client_import_error = None

try:  # pragma: no cover - 可选依赖
    from prometheus_fastapi_instrumentator import Instrumentator
except Exception as exc:  # pragma: no cover
    Instrumentator = None
    _instrumentator_import_error = exc
else:
    _instrumentator_import_error = None


logger = logging.getLogger(__name__)

REQUEST_COUNTER = (
    Counter(
        "ai_assistant_http_requests_total",
        "Total HTTP requests handled by the API",
        ["method", "path", "status_code"],
    )
    if Counter
    else None
)
REQUEST_LATENCY = (
    Histogram(
        "ai_assistant_http_request_duration_seconds",
        "HTTP request latency in seconds",
        ["method", "path"],
        buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2, 5, 10),
    )
    if Histogram
    else None
)
ERROR_COUNTER = (
    Counter(
        "ai_assistant_http_errors_total",
        "Total HTTP error responses (status >= 500) and unhandled exceptions",
        ["method", "path", "kind"],
    )
    if Counter
    else None
)
ERROR_RATE_GAUGE = (
    Gauge(
        "ai_assistant_http_error_rate_ratio",
        "Cumulative HTTP error ratio (errors / total requests)",
    )
    if Gauge
    else None
)


class MetricsMiddleware(BaseHTTPMiddleware):
    """采集自定义请求指标（请求计数/延迟/错误率）。"""

    def __init__(self, app):
        super().__init__(app)
        self._lock = threading.Lock()
        self._total_requests = 0
        self._total_errors = 0

    def _normalize_path(self, request) -> str:
        route = request.scope.get("route")
        path = getattr(route, "path", None) or request.url.path
        # 避免指标标签无限增长；仅保留路径部分
        return path[:200]

    def _update_error_rate(self, is_error: bool) -> None:
        if ERROR_RATE_GAUGE is None:
            return
        with self._lock:
            self._total_requests += 1
            if is_error:
                self._total_errors += 1
            ratio = (self._total_errors / self._total_requests) if self._total_requests else 0.0
        ERROR_RATE_GAUGE.set(ratio)

    async def dispatch(self, request, call_next):
        started = time.perf_counter()
        method = request.method
        path = self._normalize_path(request)
        status_code = 500
        is_error = False

        try:
            response = await call_next(request)
            status_code = getattr(response, "status_code", 500)
            is_error = status_code >= 500
            return response
        except Exception:
            is_error = True
            if ERROR_COUNTER is not None:
                ERROR_COUNTER.labels(method=method, path=path, kind="exception").inc()
            raise
        finally:
            elapsed = max(0.0, time.perf_counter() - started)
            if REQUEST_COUNTER is not None:
                REQUEST_COUNTER.labels(method=method, path=path, status_code=str(status_code)).inc()
            if REQUEST_LATENCY is not None:
                REQUEST_LATENCY.labels(method=method, path=path).observe(elapsed)
            if is_error and ERROR_COUNTER is not None and status_code:
                ERROR_COUNTER.labels(method=method, path=path, kind="response").inc()
            self._update_error_rate(is_error=is_error)


def setup_metrics(app, *, register_endpoint: bool = True) -> None:
    """注册 Prometheus 指标中间件与指标暴露端点（依赖存在时）。"""
    if getattr(app.state, "metrics_initialized", False):
        return

    metrics_info = {
        "enabled": False,
        "instrumentator_enabled": False,
        "custom_metrics_enabled": False,
        "errors": [],
    }

    if Counter and Histogram and Gauge:
        app.add_middleware(MetricsMiddleware)
        metrics_info["custom_metrics_enabled"] = True
        metrics_info["enabled"] = True
    elif _prometheus_client_import_error is not None:
        msg = f"prometheus_client import failed: {_prometheus_client_import_error}"
        metrics_info["errors"].append(msg)
        logger.warning(msg)

    if Instrumentator is not None:
        instrumentator = Instrumentator().instrument(app)
        if register_endpoint:
            instrumentator.expose(app, endpoint="/metrics", include_in_schema=False)
        metrics_info["instrumentator_enabled"] = True
        metrics_info["enabled"] = True
    elif _instrumentator_import_error is not None:
        msg = f"prometheus-fastapi-instrumentator import failed: {_instrumentator_import_error}"
        metrics_info["errors"].append(msg)
        logger.warning(msg)

    # 依赖不存在时至少返回一个占位端点，避免 404（便于运维排障）
    if register_endpoint and not metrics_info["instrumentator_enabled"]:
        from fastapi import APIRouter
        from fastapi.responses import PlainTextResponse

        router = APIRouter()

        @router.get("/metrics", include_in_schema=False)
        async def metrics_unavailable():
            return PlainTextResponse(
                "# metrics unavailable\n",
                status_code=503,
                media_type="text/plain; version=0.0.4",
            )

        app.include_router(router)

    app.state.metrics_info = metrics_info
    app.state.metrics_initialized = True


def metrics_status(app) -> dict:
    """返回指标组件状态（用于健康检查）。"""
    info = getattr(app.state, "metrics_info", None) or {}
    enabled = bool(info.get("enabled"))
    return {
        "status": "healthy" if enabled else "degraded",
        "enabled": enabled,
        "instrumentator_enabled": bool(info.get("instrumentator_enabled")),
        "custom_metrics_enabled": bool(info.get("custom_metrics_enabled")),
        "errors": list(info.get("errors", [])),
    }
