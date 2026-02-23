#!/usr/bin/env python3
"""Async HTTP stress test utility for external or in-process API targets."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import statistics
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a simple async stress test.")
    parser.add_argument("--mode", choices=["external", "inprocess"], default="external")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="Base URL for external mode.")
    parser.add_argument("--path", default="/health", help="Request path.")
    parser.add_argument("--method", choices=["GET", "POST"], default="GET")
    parser.add_argument("--requests", type=int, default=200, help="Total request count.")
    parser.add_argument("--concurrency", type=int, default=20, help="Concurrent workers.")
    parser.add_argument("--timeout", type=float, default=5.0, help="Per-request timeout seconds.")
    parser.add_argument("--api-key", default=os.getenv("API_KEY", ""), help="API key for X-API-Key header.")
    parser.add_argument("--payload", default="", help="Inline JSON payload for POST.")
    parser.add_argument("--payload-file", default="", help="Path to JSON payload file for POST.")
    parser.add_argument("--json-output", default="", help="Write JSON summary to this path.")
    parser.add_argument("--min-success-rate", type=float, default=-1.0, help="Fail if success rate is lower.")
    parser.add_argument("--min-throughput-rps", type=float, default=-1.0, help="Fail if throughput is lower.")
    parser.add_argument("--max-p95-ms", type=float, default=-1.0, help="Fail if p95 latency exceeds this.")
    return parser.parse_args()


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, int(round((pct / 100.0) * (len(ordered) - 1)))))
    return ordered[idx]


async def _build_client(args: argparse.Namespace):
    try:
        import httpx
    except Exception as exc:  # pragma: no cover
        raise SystemExit(f"httpx is required for stress tests: {exc}") from exc

    if args.mode == "external":
        return httpx.AsyncClient(base_url=args.base_url, timeout=args.timeout)

    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    os.environ.setdefault("API_KEY", args.api_key or "stress-test-key")
    from src.api import app

    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://testserver", timeout=args.timeout)


def _build_request_parts(args: argparse.Namespace) -> tuple[str, str, Dict[str, str], Optional[Any]]:
    path = args.path if args.path.startswith("/") else f"/{args.path}"
    headers: Dict[str, str] = {}
    if args.api_key:
        headers["X-API-Key"] = args.api_key

    payload_obj: Optional[Any] = None
    if args.method == "POST":
        if args.payload_file:
            payload_obj = json.loads(Path(args.payload_file).read_text(encoding="utf-8"))
        elif args.payload:
            payload_obj = json.loads(args.payload)
        else:
            payload_obj = {"message": "stress test", "session_id": "stress-session"}
    return args.method, path, headers, payload_obj


async def _run_stress(args: argparse.Namespace) -> Dict[str, Any]:
    method, path, headers, payload = _build_request_parts(args)
    client = await _build_client(args)
    latencies_ms: List[float] = []
    status_codes: Counter = Counter()
    errors: Counter = Counter()
    success_count = 0
    lock = asyncio.Lock()
    next_index = 0

    async def worker() -> None:
        nonlocal next_index, success_count
        while True:
            async with lock:
                if next_index >= args.requests:
                    return
                req_id = next_index
                next_index += 1

            started = time.perf_counter()
            try:
                if method == "GET":
                    resp = await client.get(path, headers=headers)
                else:
                    resp = await client.post(path, headers=headers, json=payload)
                elapsed_ms = (time.perf_counter() - started) * 1000.0
                latencies_ms.append(elapsed_ms)
                status_codes[str(resp.status_code)] += 1
                if 200 <= resp.status_code < 500:
                    success_count += 1
            except Exception as exc:  # pragma: no cover - runtime/network dependent
                elapsed_ms = (time.perf_counter() - started) * 1000.0
                latencies_ms.append(elapsed_ms)
                errors[type(exc).__name__] += 1
                status_codes["exception"] += 1

            if req_id and req_id % 1000 == 0:
                pass

    started = time.time()
    try:
        tasks = [asyncio.create_task(worker()) for _ in range(max(1, args.concurrency))]
        await asyncio.gather(*tasks)
    finally:
        await client.aclose()

    total_s = max(0.000001, time.time() - started)
    avg_ms = statistics.mean(latencies_ms) if latencies_ms else 0.0
    summary = {
        "mode": args.mode,
        "method": method,
        "path": path,
        "base_url": None if args.mode == "inprocess" else args.base_url,
        "requests": args.requests,
        "concurrency": args.concurrency,
        "duration_s": round(total_s, 4),
        "throughput_rps": round(args.requests / total_s, 2),
        "success_rate": round((success_count / args.requests) * 100.0, 2) if args.requests else 0.0,
        "latency_ms": {
            "avg": round(avg_ms, 3),
            "min": round(min(latencies_ms), 3) if latencies_ms else 0.0,
            "p50": round(_percentile(latencies_ms, 50), 3),
            "p90": round(_percentile(latencies_ms, 90), 3),
            "p95": round(_percentile(latencies_ms, 95), 3),
            "p99": round(_percentile(latencies_ms, 99), 3),
            "max": round(max(latencies_ms), 3) if latencies_ms else 0.0,
        },
        "status_codes": dict(status_codes),
        "errors": dict(errors),
    }
    return summary


def _print_summary(summary: Dict[str, Any]) -> None:
    print("Stress Test Summary")
    print("=" * 72)
    print(f"Target      : {summary['mode']} {summary['path']}")
    if summary.get("base_url"):
        print(f"Base URL    : {summary['base_url']}")
    print(f"Method      : {summary['method']}")
    print(f"Requests    : {summary['requests']}")
    print(f"Concurrency : {summary['concurrency']}")
    print(f"Duration(s) : {summary['duration_s']}")
    print(f"Throughput  : {summary['throughput_rps']} req/s")
    print(f"SuccessRate : {summary['success_rate']}%")
    lat = summary["latency_ms"]
    print(
        "Latency(ms) : "
        f"avg={lat['avg']} p50={lat['p50']} p90={lat['p90']} "
        f"p95={lat['p95']} p99={lat['p99']} max={lat['max']}"
    )
    print(f"StatusCodes : {summary['status_codes']}")
    if summary["errors"]:
        print(f"Errors      : {summary['errors']}")


def evaluate_thresholds(
    summary: Dict[str, Any],
    *,
    min_success_rate: float = -1.0,
    min_throughput_rps: float = -1.0,
    max_p95_ms: float = -1.0,
) -> Dict[str, Any]:
    failures: List[str] = []
    details: Dict[str, Dict[str, float]] = {}

    success_rate = float(summary.get("success_rate", 0.0))
    throughput = float(summary.get("throughput_rps", 0.0))
    p95 = float(summary.get("latency_ms", {}).get("p95", 0.0))

    if min_success_rate >= 0 and success_rate < min_success_rate:
        failures.append("success_rate")
        details["success_rate"] = {"actual": success_rate, "min": min_success_rate}
    if min_throughput_rps >= 0 and throughput < min_throughput_rps:
        failures.append("throughput_rps")
        details["throughput_rps"] = {"actual": throughput, "min": min_throughput_rps}
    if max_p95_ms >= 0 and p95 > max_p95_ms:
        failures.append("p95_latency")
        details["p95_latency"] = {"actual": p95, "max": max_p95_ms}

    return {"ok": not failures, "failures": failures, "details": details}


def main() -> int:
    args = _parse_args()
    if args.requests <= 0:
        raise SystemExit("--requests must be > 0")
    if args.concurrency <= 0:
        raise SystemExit("--concurrency must be > 0")

    summary = asyncio.run(_run_stress(args))
    _print_summary(summary)
    threshold_report = evaluate_thresholds(
        summary,
        min_success_rate=args.min_success_rate,
        min_throughput_rps=args.min_throughput_rps,
        max_p95_ms=args.max_p95_ms,
    )
    summary["threshold_check"] = threshold_report

    if args.json_output:
        output_path = Path(args.json_output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON report written to: {output_path}")

    if not threshold_report["ok"]:
        print(f"FAIL: threshold violations: {', '.join(threshold_report['failures'])}")
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
