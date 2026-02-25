"""Metrics endpoint route."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from fastapi.responses import PlainTextResponse

try:  # pragma: no cover - optional dependency
    from prometheus_client import generate_latest
    try:  # pragma: no cover - compatibility across versions
        from prometheus_client.exposition import CONTENT_TYPE_LATEST
    except Exception:  # pragma: no cover
        CONTENT_TYPE_LATEST = "text/plain; version=0.0.4"
except Exception:  # pragma: no cover
    generate_latest = None
    CONTENT_TYPE_LATEST = "text/plain; version=0.0.4"

router = APIRouter()


@router.get("/metrics", include_in_schema=False, tags=["System"])
async def metrics_endpoint(request: Request) -> Response:
    metrics_info = getattr(request.app.state, "metrics_info", None) or {}
    if callable(generate_latest):
        try:
            payload = generate_latest()
            return Response(content=payload, media_type=CONTENT_TYPE_LATEST)
        except Exception:
            # Fall back to placeholder to avoid observability endpoint hard-failing requests.
            pass
    status_code = 503 if not metrics_info.get("enabled") else 200
    return PlainTextResponse(
        "# metrics unavailable\n",
        status_code=status_code,
        media_type="text/plain; version=0.0.4",
    )
