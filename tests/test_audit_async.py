import json
import time

from src.api import audit as audit_module


def _wait_until(predicate, timeout=1.0, interval=0.01):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    return predicate()


def test_audit_queue_buffering(tmp_path):
    logger = audit_module.AsyncAuditLogger(
        tmp_path / "audit.jsonl",
        batch_size=100,
        flush_interval=10.0,
        autostart=False,
    )
    try:
        logger.record(action="chat", result="ok", details={"x": 1})

        stats = logger.stats()
        assert stats["pending_events"] == 1
        assert stats["written_events"] == 0
    finally:
        logger.close()


def test_audit_batch_flush(tmp_path, monkeypatch):
    batches = []
    original_write_batch = audit_module.AsyncAuditLogger._write_batch

    def _spy_write_batch(self, batch):
        batches.append(len(batch))
        return original_write_batch(self, batch)

    monkeypatch.setattr(audit_module.AsyncAuditLogger, "_write_batch", _spy_write_batch)

    path = tmp_path / "audit.jsonl"
    logger = audit_module.AsyncAuditLogger(path, batch_size=3, flush_interval=10.0)
    try:
        for i in range(3):
            logger.record(action=f"a{i}", result="ok", details={"i": i})

        assert _wait_until(lambda: path.exists() and path.stat().st_size > 0)
        assert _wait_until(lambda: len(batches) >= 1)

        lines = path.read_text(encoding="utf-8").strip().splitlines()
        assert len(lines) == 3
        assert batches[0] == 3
        assert all(json.loads(line)["result"] == "ok" for line in lines)
    finally:
        logger.close()


def test_audit_no_blocking(tmp_path, monkeypatch):
    original_write_batch = audit_module.AsyncAuditLogger._write_batch

    def _slow_write_batch(self, batch):
        time.sleep(0.2)
        return original_write_batch(self, batch)

    monkeypatch.setattr(
        audit_module.AsyncAuditLogger, "_write_batch", _slow_write_batch
    )

    logger = audit_module.AsyncAuditLogger(
        tmp_path / "audit.jsonl",
        batch_size=1,
        flush_interval=0.01,
        queue_maxsize=100,
    )
    try:
        start = time.perf_counter()
        for i in range(10):
            logger.record(action=f"a{i}", result="ok", details={"i": i})
        duration = time.perf_counter() - start

        assert duration < 0.1
    finally:
        logger.close()
