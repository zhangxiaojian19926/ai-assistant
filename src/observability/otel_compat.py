"""OpenTelemetry manual span helpers with graceful fallback."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Optional


logger = logging.getLogger(__name__)

try:  # pragma: no cover - optional dependency
    from opentelemetry import trace
    from opentelemetry.trace import Status, StatusCode
except Exception as exc:  # pragma: no cover - dependency may be missing
    trace = None
    Status = None
    StatusCode = None
    _otel_import_error = exc
else:
    _otel_import_error = None


class _NoopSpan:
    def __enter__(self) -> "_NoopSpan":
        return self

    def __exit__(self, exc_type, exc, tb) -> bool:
        return False

    def set_attribute(self, key: str, value: Any) -> None:
        return None

    def set_status(self, status: Any) -> None:
        return None

    def record_exception(self, exc: BaseException) -> None:
        return None


class _NoopTracer:
    def start_as_current_span(self, _name: str, **_kwargs) -> _NoopSpan:
        return _NoopSpan()


_NOOP_TRACER = _NoopTracer()


@dataclass
class FallbackSpanStatus:
    status_code: str
    description: Optional[str] = None


def get_tracer(name: str):
    """Return an OpenTelemetry tracer or a no-op fallback tracer."""
    if trace is None:
        return _NOOP_TRACER
    try:
        return trace.get_tracer(name)
    except Exception as exc:  # pragma: no cover - runtime/library edge case
        logger.debug(
            "OpenTelemetry get_tracer failed for %s, using no-op tracer: %s",
            name,
            exc,
        )
        return _NOOP_TRACER


def safe_set_attribute(span: Any, key: str, value: Any) -> None:
    """Best-effort attribute setter."""
    try:
        span.set_attribute(key, value)
    except Exception:  # pragma: no cover - defensive
        return None


def _build_status(ok: bool, description: Optional[str] = None) -> Any:
    if Status is not None and StatusCode is not None:
        code = StatusCode.OK if ok else StatusCode.ERROR
        return Status(code, description=description)
    return FallbackSpanStatus(status_code="OK" if ok else "ERROR", description=description)


def mark_span_ok(span: Any, description: Optional[str] = None) -> None:
    try:
        span.set_status(_build_status(ok=True, description=description))
    except Exception:  # pragma: no cover - defensive
        return None


def mark_span_error(span: Any, exc: Optional[BaseException] = None, description: Optional[str] = None) -> None:
    if exc is not None:
        try:
            span.record_exception(exc)
        except Exception:  # pragma: no cover - defensive
            pass
        if description is None:
            description = str(exc)
    try:
        span.set_status(_build_status(ok=False, description=description))
    except Exception:  # pragma: no cover - defensive
        return None

