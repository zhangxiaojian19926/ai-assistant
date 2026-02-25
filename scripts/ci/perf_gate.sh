#!/usr/bin/env bash
set -uo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ARTIFACT_DIR="${ARTIFACT_DIR:-$ROOT_DIR/artifacts/perf}"
BENCHMARK_JSON="${BENCHMARK_JSON:-$ARTIFACT_DIR/benchmark_nightly.json}"
STRESS_JSON="${STRESS_JSON:-$ARTIFACT_DIR/stress_nightly.json}"
BENCHMARK_ITERATIONS="${BENCHMARK_ITERATIONS:-500}"
BENCHMARK_WARMUP="${BENCHMARK_WARMUP:-50}"
BENCHMARK_BASELINE="${BENCHMARK_BASELINE:-$ROOT_DIR/ops/perf/baselines/benchmark_smoke_baseline.json}"
BENCHMARK_MAX_REGRESSION_PCT="${BENCHMARK_MAX_REGRESSION_PCT:-400}"
STRESS_MODE="${STRESS_MODE:-inprocess}"
STRESS_PATH="${STRESS_PATH:-/health}"
STRESS_REQUESTS="${STRESS_REQUESTS:-300}"
STRESS_CONCURRENCY="${STRESS_CONCURRENCY:-30}"
STRESS_MIN_SUCCESS_RATE="${STRESS_MIN_SUCCESS_RATE:-99}"
STRESS_MIN_THROUGHPUT_RPS="${STRESS_MIN_THROUGHPUT_RPS:-20}"
STRESS_MAX_P95_MS="${STRESS_MAX_P95_MS:-1000}"
API_KEY_VALUE="${API_KEY:-ci-perf-gate-key}"

mkdir -p "$ARTIFACT_DIR"

benchmark_status=0
stress_status=0

printf '[perf-gate] artifact dir: %s\n' "$ARTIFACT_DIR"
printf '[perf-gate] running benchmark (iterations=%s, warmup=%s)\n' "$BENCHMARK_ITERATIONS" "$BENCHMARK_WARMUP"
python "$ROOT_DIR/scripts/benchmark.py" \
  --iterations "$BENCHMARK_ITERATIONS" \
  --warmup "$BENCHMARK_WARMUP" \
  --json-output "$BENCHMARK_JSON" \
  --baseline-json "$BENCHMARK_BASELINE" \
  --max-regression-pct "$BENCHMARK_MAX_REGRESSION_PCT"
benchmark_status=$?

printf '[perf-gate] benchmark exit code: %s\n' "$benchmark_status"
printf '[perf-gate] running stress_test (mode=%s, path=%s, requests=%s, concurrency=%s)\n' \
  "$STRESS_MODE" "$STRESS_PATH" "$STRESS_REQUESTS" "$STRESS_CONCURRENCY"
API_KEY="$API_KEY_VALUE" python "$ROOT_DIR/scripts/stress_test.py" \
  --mode "$STRESS_MODE" \
  --path "$STRESS_PATH" \
  --requests "$STRESS_REQUESTS" \
  --concurrency "$STRESS_CONCURRENCY" \
  --json-output "$STRESS_JSON" \
  --min-success-rate "$STRESS_MIN_SUCCESS_RATE" \
  --min-throughput-rps "$STRESS_MIN_THROUGHPUT_RPS" \
  --max-p95-ms "$STRESS_MAX_P95_MS"
stress_status=$?

printf '[perf-gate] stress_test exit code: %s\n' "$stress_status"

summary_file="$ARTIFACT_DIR/summary.txt"
{
  printf 'benchmark_status=%s\n' "$benchmark_status"
  printf 'stress_status=%s\n' "$stress_status"
  printf 'benchmark_json=%s\n' "$BENCHMARK_JSON"
  printf 'stress_json=%s\n' "$STRESS_JSON"
} > "$summary_file"
printf '[perf-gate] summary written to %s\n' "$summary_file"

if [[ "$benchmark_status" -ne 0 || "$stress_status" -ne 0 ]]; then
  printf '[perf-gate] FAIL: one or more checks failed (benchmark=%s, stress=%s)\n' "$benchmark_status" "$stress_status" >&2
  exit 1
fi

printf '[perf-gate] PASS\n'
exit 0
