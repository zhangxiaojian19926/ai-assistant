"""Blue/green and canary rollout policy helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import yaml


DEFAULT_STRATEGY_PATH = Path("ops/deploy/rollout-strategy.yaml")


def load_rollout_strategy(path: str | Path) -> Dict[str, Any]:
    payload = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    if not isinstance(payload, dict):
        raise ValueError("rollout strategy must be a mapping")
    return payload


def evaluate_rollout_gate(*, metrics: Dict[str, float], thresholds: Dict[str, float]) -> Dict[str, Any]:
    failures: Dict[str, Dict[str, float]] = {}
    error_rate = float(metrics.get("error_rate", 0.0))
    p95_ms = float(metrics.get("p95_ms", 0.0))
    max_error_rate = thresholds.get("max_error_rate")
    max_p95_ms = thresholds.get("max_p95_ms")

    if max_error_rate is not None and error_rate > float(max_error_rate):
        failures["error_rate"] = {"actual": error_rate, "max": float(max_error_rate)}
    if max_p95_ms is not None and p95_ms > float(max_p95_ms):
        failures["p95_ms"] = {"actual": p95_ms, "max": float(max_p95_ms)}

    return {"ok": not failures, "failures": failures}


def setup_rollout_strategy(app: Any, path: str | Path = DEFAULT_STRATEGY_PATH) -> None:
    try:
        strategy = load_rollout_strategy(path)
    except Exception as exc:  # pragma: no cover - filesystem/runtime dependent
        app.state.rollout_strategy = None
        app.state.rollout_error = str(exc)
    else:
        app.state.rollout_strategy = strategy
        app.state.rollout_error = None


def rollout_status(app: Any) -> Dict[str, Any]:
    if app is None:
        return {"ok": False, "status": "unknown"}
    strategy = getattr(app.state, "rollout_strategy", None)
    error = getattr(app.state, "rollout_error", None)
    if strategy:
        return {
            "ok": True,
            "status": "healthy",
            "strategy": strategy.get("strategy", "unknown"),
            "has_canary": "canary" in strategy,
            "has_blue_green": "blue_green" in strategy,
        }
    return {"ok": False, "status": "degraded", "error": error}

