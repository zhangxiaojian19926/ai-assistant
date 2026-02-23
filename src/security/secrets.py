"""Minimal secret provider abstraction with Env/Vault-KMS placeholders."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional


class EnvSecretProvider:
    def __init__(self, prefix: str = "APP_"):
        self.prefix = prefix

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        env_key = f"{self.prefix}{key}" if self.prefix else key
        return os.getenv(env_key, default)


class VaultKMSSecretProvider:
    """Placeholder provider for Vault/KMS integrations (testable contract)."""

    def __init__(self, store: Optional[Dict[str, str]] = None, provider_name: str = "vault_kms"):
        self._store = store or {}
        self.provider_name = provider_name

    def get(self, key: str, default: Optional[str] = None) -> Optional[str]:
        return self._store.get(key, default)


def setup_secret_provider(app: Any) -> None:
    provider_name = os.getenv("SECRET_PROVIDER", "env").strip().lower() or "env"
    if getattr(app.state, "secret_provider", None) is not None:
        # respect injected provider in tests/runtime
        app.state.secret_provider_name = provider_name
        return

    if provider_name in {"vault", "kms", "vault_kms"}:
        app.state.secret_provider = VaultKMSSecretProvider(provider_name=provider_name)
        app.state.secret_provider_name = provider_name
        return

    prefix = os.getenv("SECRET_ENV_PREFIX", "APP_")
    app.state.secret_provider = EnvSecretProvider(prefix=prefix)
    app.state.secret_provider_name = "env"


def get_secret(app: Any, key: str, default: Optional[str] = None) -> Optional[str]:
    provider = getattr(app.state, "secret_provider", None)
    if provider is None or not hasattr(provider, "get"):
        return default
    return provider.get(key, default)


def secrets_status(app: Any) -> Dict[str, Any]:
    if app is None:
        return {"ok": False, "status": "unknown", "provider": None}
    provider = getattr(app.state, "secret_provider", None)
    provider_name = getattr(app.state, "secret_provider_name", provider.__class__.__name__ if provider else None)
    ok = provider is not None
    return {
        "ok": ok,
        "status": "healthy" if ok else "degraded",
        "provider": provider_name,
    }

