from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _load_script_module(name: str, relative_path: str):
    path = PROJECT_ROOT / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_health_reports_tracing_component():
    from src.api.routes import app

    transport_module = pytest.importorskip("httpx")
    httpx = transport_module

    async def _run():
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            resp = await client.get("/health")
            return resp

    import asyncio

    resp = asyncio.run(_run())
    assert resp.status_code == 200
    payload = resp.json()
    assert "components" in payload
    assert "tracing" in payload["components"]
    tracing = payload["components"]["tracing"]
    assert set(["ok", "status", "required"]).issubset(tracing.keys())


def test_tracing_module_exposes_setup_and_status():
    from src.api import tracing as tracing_module

    assert hasattr(tracing_module, "setup_tracing")
    assert hasattr(tracing_module, "tracing_status")
    status = tracing_module.tracing_status(None)
    assert isinstance(status, dict)
    assert "status" in status and "ok" in status


def test_grafana_dashboard_and_provisioning_configs_exist():
    dashboard = PROJECT_ROOT / "ops/grafana/dashboards/ai-assistant-overview.json"
    ds_cfg = PROJECT_ROOT / "ops/grafana/provisioning/datasources/prometheus.yml"
    db_cfg = PROJECT_ROOT / "ops/grafana/provisioning/dashboards/default.yml"

    assert dashboard.exists(), f"missing {dashboard}"
    assert ds_cfg.exists(), f"missing {ds_cfg}"
    assert db_cfg.exists(), f"missing {db_cfg}"

    payload = json.loads(dashboard.read_text(encoding="utf-8"))
    titles = [p.get("title", "") for p in payload.get("panels", [])]
    assert any("Latency" in title or "延迟" in title for title in titles)
    assert any("Errors" in title or "错误" in title for title in titles)


def test_benchmark_regression_threshold_helper_detects_regression():
    benchmark = _load_script_module("benchmark_script", "scripts/benchmark.py")
    assert hasattr(benchmark, "evaluate_regressions")

    baseline = {
        "results": [
            {"name": "case.a", "mean_ms": 1.0},
            {"name": "case.b", "mean_ms": 10.0},
        ]
    }
    current = {
        "results": [
            {"name": "case.a", "mean_ms": 1.3},
            {"name": "case.b", "mean_ms": 9.0},
        ]
    }
    report = benchmark.evaluate_regressions(current, baseline, max_regression_pct=20.0)
    assert report["ok"] is False
    assert report["failures"]
    assert report["failures"][0]["name"] == "case.a"


def test_stress_threshold_helper_detects_sla_failures():
    stress = _load_script_module("stress_script", "scripts/stress_test.py")
    assert hasattr(stress, "evaluate_thresholds")

    summary = {
        "success_rate": 92.0,
        "throughput_rps": 80.0,
        "latency_ms": {"p95": 250.0},
    }
    report = stress.evaluate_thresholds(
        summary,
        min_success_rate=99.0,
        min_throughput_rps=100.0,
        max_p95_ms=200.0,
    )
    assert report["ok"] is False
    assert set(report["failures"]) == {"success_rate", "throughput_rps", "p95_latency"}
