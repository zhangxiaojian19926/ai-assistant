"""Audit logging helpers for compliance trails."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional


SENSITIVE_KEYS = {"api_key", "authorization", "token", "secret", "password"}


def _redact_mapping(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    redacted: Dict[str, Any] = {}
    for key, value in data.items():
        if str(key).lower() in SENSITIVE_KEYS:
            redacted[key] = "***REDACTED***"
        elif isinstance(value, dict):
            redacted[key] = _redact_mapping(value)
        else:
            redacted[key] = value
    return redacted


class AuditLogger:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        *,
        action: str,
        result: str,
        principal: Optional[Dict[str, Any]] = None,
        trace_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        event = {
            "ts": int(time.time()),
            "action": action,
            "result": result,
            "principal": principal or {},
            "trace_id": trace_id,
            "details": _redact_mapping(details),
        }
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")


def setup_audit(app: Any) -> None:
    path = os.getenv("AUDIT_LOG_PATH", "").strip()
    enabled = os.getenv("AUDIT_LOG_ENABLED", "1").lower() in {"1", "true", "yes"}
    app.state.audit_enabled = enabled
    app.state.audit_log_path = path or None
    if enabled and path:
        app.state.audit_logger = AuditLogger(path)
    elif not hasattr(app.state, "audit_logger"):
        app.state.audit_logger = None


def record_audit_event(app: Any, **kwargs: Any) -> None:
    logger = getattr(app.state, "audit_logger", None)
    if logger is None:
        return
    logger.record(**kwargs)


def audit_status(app: Any) -> Dict[str, Any]:
    if app is None:
        return {"ok": False, "status": "unknown", "enabled": False}
    enabled = bool(getattr(app.state, "audit_enabled", False))
    log_path = getattr(app.state, "audit_log_path", None)
    return {
        "ok": enabled,
        "status": "healthy" if enabled else "disabled",
        "enabled": enabled,
        "sink": "jsonl_file" if log_path else "none",
        "path": log_path,
    }

