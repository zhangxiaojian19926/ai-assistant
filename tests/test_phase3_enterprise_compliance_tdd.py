from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_audit_module_writes_jsonl_and_redacts_sensitive_fields(tmp_path: Path):
    from src.api import audit as audit_module

    log_path = tmp_path / "audit.log"
    logger = audit_module.AuditLogger(log_path)
    logger.record(
        action="code.execute",
        result="denied",
        principal={"sub": "user-1"},
        trace_id="trace-1",
        details={"api_key": "secret", "Authorization": "Bearer x", "safe": "ok"},
    )

    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["action"] == "code.execute"
    assert payload["trace_id"] == "trace-1"
    assert payload["details"]["safe"] == "ok"
    assert payload["details"]["api_key"] == "***REDACTED***"
    assert payload["details"]["Authorization"] == "***REDACTED***"


def test_secrets_module_supports_env_and_status(monkeypatch):
    from src.security import secrets as secrets_module

    monkeypatch.setenv("TEST_SECRET_TOKEN", "abc123")
    provider = secrets_module.EnvSecretProvider(prefix="")
    assert provider.get("TEST_SECRET_TOKEN") == "abc123"

    app = SimpleNamespace(state=SimpleNamespace(secret_provider=provider))
    status = secrets_module.secrets_status(app)
    assert status["status"] in {"healthy", "degraded"}
    assert "provider" in status


def test_rollout_module_evaluates_canary_thresholds_and_loads_strategy(tmp_path: Path):
    from src.deploy import rollout as rollout_module

    strategy_path = tmp_path / "rollout.yml"
    strategy_path.write_text(
        """
strategy: canary
canary:
  steps:
    - traffic_percent: 10
    - traffic_percent: 50
thresholds:
  max_error_rate: 0.05
  max_p95_ms: 500
""".strip(),
        encoding="utf-8",
    )

    loaded = rollout_module.load_rollout_strategy(strategy_path)
    assert loaded["strategy"] == "canary"
    report = rollout_module.evaluate_rollout_gate(
        metrics={"error_rate": 0.08, "p95_ms": 300},
        thresholds=loaded["thresholds"],
    )
    assert report["ok"] is False
    assert "error_rate" in report["failures"]


def test_repo_contains_deployment_strategy_config():
    strategy = PROJECT_ROOT / "ops/deploy/rollout-strategy.yaml"
    assert strategy.exists(), f"missing {strategy}"
    text = strategy.read_text(encoding="utf-8")
    assert "canary:" in text
    assert "blue_green:" in text


def test_health_reports_audit_secrets_and_rollout_components():
    from src.api.routes import app
    httpx = pytest.importorskip("httpx")

    async def _run():
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get("/health")

    resp = asyncio.run(_run())
    assert resp.status_code == 200
    payload = resp.json()
    comps = payload["components"]
    for key in ("audit", "secrets", "rollout"):
        assert key in comps
        assert {"ok", "status", "required"}.issubset(comps[key].keys())
