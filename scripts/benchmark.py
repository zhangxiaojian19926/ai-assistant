#!/usr/bin/env python3
"""Lightweight micro-benchmark runner for core local modules."""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List


def _add_project_root_to_path() -> None:
    project_root = Path(__file__).resolve().parents[1]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))


def _run_case(name: str, func: Callable[[], None], iterations: int, warmup: int) -> Dict[str, Any]:
    for _ in range(max(0, warmup)):
        func()

    samples_ms: List[float] = []
    for _ in range(iterations):
        t0 = time.perf_counter()
        func()
        samples_ms.append((time.perf_counter() - t0) * 1000.0)

    total_ms = sum(samples_ms)
    mean_ms = statistics.mean(samples_ms)
    median_ms = statistics.median(samples_ms)
    stdev_ms = statistics.pstdev(samples_ms) if len(samples_ms) > 1 else 0.0
    return {
        "name": name,
        "iterations": iterations,
        "total_ms": round(total_ms, 4),
        "mean_ms": round(mean_ms, 4),
        "median_ms": round(median_ms, 4),
        "stdev_ms": round(stdev_ms, 4),
        "min_ms": round(min(samples_ms), 4),
        "max_ms": round(max(samples_ms), 4),
        "ops_per_sec": round(1000.0 / mean_ms, 2) if mean_ms else float("inf"),
    }


def _build_cases() -> List[tuple[str, Callable[[], None]]]:
    _add_project_root_to_path()
    from src.memory.manager import MemoryManager
    from src.mcp.protocol import MCPProtocol
    from src.skills.registry import SkillRegistry

    mem = MemoryManager(max_short_term=100, max_long_term=1000)
    for i in range(50):
        mem.add_to_short_term("bench-session", {"role": "user", "content": f"message {i}"})
    mem.store_batch_to_long_term(
        [{"content": f"python benchmark doc {i}", "metadata": {"i": i}} for i in range(200)]
    )

    registry = SkillRegistry()
    mcp = MCPProtocol()

    def memory_get_context() -> None:
        mem.get_context("bench-session", max_messages=20, query="python benchmark")

    def memory_search_long_term() -> None:
        mem.search_long_term("python benchmark", limit=5)

    def registry_list_skills() -> None:
        registry.list()

    def registry_stats() -> None:
        registry.get_stats()

    def mcp_list_ops() -> None:
        mcp.list_tools()
        mcp.list_resources()
        mcp.list_prompts()

    return [
        ("memory.get_context", memory_get_context),
        ("memory.search_long_term", memory_search_long_term),
        ("skills.registry.list", registry_list_skills),
        ("skills.registry.get_stats", registry_stats),
        ("mcp.list_all", mcp_list_ops),
    ]


def _print_table(results: List[Dict[str, Any]]) -> None:
    print("Benchmark Results")
    print("=" * 88)
    print(f"{'Case':32} {'mean(ms)':>10} {'p50(ms)':>10} {'min':>8} {'max':>8} {'ops/s':>10}")
    print("-" * 88)
    for r in results:
        print(
            f"{r['name'][:32]:32} "
            f"{r['mean_ms']:>10.4f} "
            f"{r['median_ms']:>10.4f} "
            f"{r['min_ms']:>8.4f} "
            f"{r['max_ms']:>8.4f} "
            f"{r['ops_per_sec']:>10.2f}"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="Run lightweight micro-benchmarks for local modules.")
    parser.add_argument("--iterations", type=int, default=1000, help="Iterations per benchmark case.")
    parser.add_argument("--warmup", type=int, default=50, help="Warmup iterations per case.")
    parser.add_argument("--json-output", type=str, default="", help="Write results JSON to this path.")
    args = parser.parse_args()

    if args.iterations <= 0:
        parser.error("--iterations must be > 0")
    if args.warmup < 0:
        parser.error("--warmup must be >= 0")

    started = time.time()
    results = [_run_case(name, fn, args.iterations, args.warmup) for name, fn in _build_cases()]
    duration = round(time.time() - started, 4)
    payload = {"generated_at": int(time.time()), "duration_s": duration, "results": results}

    _print_table(results)
    print(f"\nTotal duration: {duration:.3f}s")

    if args.json_output:
        output_path = Path(args.json_output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON report written to: {output_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
