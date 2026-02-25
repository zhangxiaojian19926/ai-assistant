# 性能门禁说明

本文档说明如何在本地和 CI 中运行 `benchmark` 与 `stress_test`，并将结果作为性能回归门禁。

## 1. 工具说明

- `scripts/benchmark.py`
  - 用途：核心模块微基准测试（`memory` / `skills` / `mcp`）
  - 支持：JSON 输出、baseline 对比、回归阈值失败退出
- `scripts/stress_test.py`
  - 用途：接口压测（`external` 或 `inprocess`）
  - 支持：吞吐、成功率、延迟（p50/p95/p99）统计与 SLA 阈值失败退出

## 2. 本地运行 benchmark

### 2.1 基础运行

```bash
python scripts/benchmark.py --iterations 200 --json-output artifacts/benchmark.json
```

### 2.2 基准回归门禁（对比 baseline）

```bash
python scripts/benchmark.py \
  --iterations 200 \
  --baseline-json ops/perf/baselines/benchmark_smoke_baseline.json \
  --max-regression-pct 400 \
  --json-output artifacts/benchmark_gate.json
```

说明：

- 当任一 case 的 `mean_ms` 相比 baseline 回归超过 `--max-regression-pct` 时，脚本返回非 0（当前实现为 `2`）
- 若未显式指定 `--max-regression-pct`，脚本在 baseline 模式下默认阈值为 `20%`

## 3. 本地运行 stress_test

### 3.1 in-process 压测（推荐 CI smoke）

```bash
API_KEY=test-key python scripts/stress_test.py \
  --mode inprocess \
  --path /health \
  --requests 100 \
  --concurrency 20 \
  --json-output artifacts/stress_inprocess.json
```

### 3.2 SLA 阈值门禁

```bash
API_KEY=test-key python scripts/stress_test.py \
  --mode inprocess \
  --path /health \
  --requests 100 \
  --concurrency 20 \
  --min-success-rate 99 \
  --min-throughput-rps 20 \
  --max-p95-ms 1000 \
  --json-output artifacts/stress_gate.json
```

说明：

- `--min-success-rate`：最低成功率（百分比）
- `--min-throughput-rps`：最低吞吐（req/s）
- `--max-p95-ms`：最大允许 p95 延迟
- 任一阈值不满足时脚本返回非 0（当前实现为 `2`）

### 3.3 external 模式（对已启动服务）

```bash
API_KEY=test-key python scripts/stress_test.py \
  --mode external \
  --base-url http://127.0.0.1:8000 \
  --path /health \
  --requests 500 \
  --concurrency 50
```

## 4. 建议的门禁策略

- PR / push（快速门禁）
  - `benchmark.py` 小样本（如 `--iterations 100~200`）
  - `stress_test.py --mode inprocess` 对 `/health` 或关键轻量接口做 smoke
- nightly（趋势监控）
  - 较高样本 benchmark（减少抖动）
  - 更高并发 stress 测试
  - 上传 JSON 报告为 artifacts，便于回溯

## 5. GitHub Actions nightly 示例

以下为示例配置（可放入 `.github/workflows/nightly-perf.yml`）：

```yaml
name: nightly-perf

on:
  schedule:
    - cron: "0 2 * * *" # UTC 02:00 daily
  workflow_dispatch:

jobs:
  perf-gates:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install deps
        run: |
          python -m pip install --upgrade pip
          pip install -r requirements.txt
          pip install -r test-requirements.txt

      - name: Run benchmark gate
        run: |
          python scripts/benchmark.py \
            --iterations 500 \
            --baseline-json ops/perf/baselines/benchmark_smoke_baseline.json \
            --max-regression-pct 400 \
            --json-output artifacts/benchmark_nightly.json

      - name: Run in-process stress gate
        env:
          API_KEY: test-key
        run: |
          python scripts/stress_test.py \
            --mode inprocess \
            --path /health \
            --requests 300 \
            --concurrency 30 \
            --min-success-rate 99 \
            --min-throughput-rps 20 \
            --max-p95-ms 1000 \
            --json-output artifacts/stress_nightly.json

      - name: Upload perf artifacts
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: perf-reports
          path: artifacts/*.json
```

## 6. 故障排查

- `stress_test.py` 报认证失败：确认已设置 `API_KEY`，或使用 `--api-key`
- benchmark 波动较大：提高 `--iterations`，在固定负载机器执行
- SLA 门禁频繁波动：先分离 smoke 阈值与 nightly 阈值，避免同一阈值覆盖所有环境
