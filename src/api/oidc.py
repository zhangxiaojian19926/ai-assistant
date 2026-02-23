"""OAuth2/OIDC integration helpers (minimal, testable baseline)."""

from __future__ import annotations

import logging
import os
from typing import Any, Callable, Dict, Optional


logger = logging.getLogger(__name__)


def setup_oidc(app: Any) -> None:
    """Initialize optional OIDC state on app.state."""
    enabled = os.getenv("OIDC_ENABLED", "0").lower() in {"1", "true", "yes"}
    app.state.oidc_enabled = enabled
    if not hasattr(app.state, "oidc_validator"):
        app.state.oidc_validator = None
    if not hasattr(app.state, "oidc_config"):
        app.state.oidc_config = {
            "issuer": os.getenv("OIDC_ISSUER", ""),
            "audience": os.getenv("OIDC_AUDIENCE", ""),
        }


def validate_bearer_token(app: Any, token: str) -> Dict[str, Any]:
    """Validate bearer token using injected validator on app.state."""
    validator: Optional[Callable[[str], Dict[str, Any]]] = getattr(app.state, "oidc_validator", None)
    if not callable(validator):
        raise ValueError("oidc validator not configured")
    claims = validator(token)
    if not isinstance(claims, dict):
        raise ValueError("oidc validator must return claims dict")
    return claims


def oidc_status(app: Any) -> Dict[str, Any]:
    if app is None:
        return {"ok": False, "status": "unknown", "enabled": False}

    enabled = bool(getattr(app.state, "oidc_enabled", False))
    validator = getattr(app.state, "oidc_validator", None)
    config = getattr(app.state, "oidc_config", {}) or {}
    configured = bool(config.get("issuer") or callable(validator))

    if enabled and callable(validator):
        return {"ok": True, "status": "healthy", "enabled": True, "configured": True}
    if enabled:
        return {"ok": False, "status": "degraded", "enabled": True, "configured": configured}
    return {"ok": False, "status": "disabled", "enabled": False, "configured": configured}

