"""OpenTelemetry tracing integration (optional dependency)."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict


logger = logging.getLogger(__name__)

try:  # pragma: no cover - optional dependency
    from opentelemetry import trace
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
except Exception as exc:  # pragma: no cover - dependency may be missing in tests/runtime
    trace = None
    Resource = None
    TracerProvider = None
    BatchSpanProcessor = None
    OTLPSpanExporter = None
    FastAPIInstrumentor = None
    _otel_import_error = exc
else:
    _otel_import_error = None


def setup_tracing(app: Any) -> None:
    """Configure OpenTelemetry tracing when dependencies are installed."""
    app.state.tracing_enabled = False
    app.state.tracing_error = None
    app.state.tracing_exporter = None

    if os.getenv("OTEL_ENABLED", "1").lower() in {"0", "false", "no"}:
        app.state.tracing_error = "disabled_by_config"
        return

    if not all([trace, Resource, TracerProvider, BatchSpanProcessor, FastAPIInstrumentor]):
        app.state.tracing_error = str(_otel_import_error) if _otel_import_error else "otel_missing"
        logger.warning("OpenTelemetry import failed: %s", app.state.tracing_error)
        return

    service_name = os.getenv("OTEL_SERVICE_NAME", "ai-assistant")
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()

    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))

    if endpoint and OTLPSpanExporter is not None:
        exporter = OTLPSpanExporter(endpoint=endpoint)
        provider.add_span_processor(BatchSpanProcessor(exporter))
        app.state.tracing_exporter = "otlp_http"
    else:
        app.state.tracing_exporter = "none"

    trace.set_tracer_provider(provider)

    try:
        FastAPIInstrumentor.instrument_app(app, excluded_urls="/metrics,/health,/ready")
    except Exception as exc:  # pragma: no cover - runtime/library compatibility
        app.state.tracing_error = str(exc)
        logger.warning("OpenTelemetry instrumentation failed: %s", exc)
        return

    app.state.tracing_enabled = True


def tracing_status(app: Any) -> Dict[str, Any]:
    if app is None:
        return {"ok": False, "status": "unknown", "enabled": False}

    enabled = bool(getattr(app.state, "tracing_enabled", False))
    error = getattr(app.state, "tracing_error", None)
    exporter = getattr(app.state, "tracing_exporter", None)
    if enabled:
        return {"ok": True, "status": "healthy", "enabled": True, "exporter": exporter}
    return {
        "ok": False,
        "status": "degraded" if error else "disabled",
        "enabled": False,
        "error": error,
        "exporter": exporter,
    }

