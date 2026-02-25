"""Audit logging helpers for compliance trails."""

from __future__ import annotations

import json
import os
import queue
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional


SENSITIVE_KEYS = {
    "api_key",
    "authorization",
    "token",
    "secret",
    "password",
    "passwd",
    "pwd",
    "credential",
    "private_key",
    "access_token",
    "refresh_token",
}
REDACTED = "***REDACTED***"


def _mask_secret_text(value: str) -> str:
    value = value.strip()
    if not value:
        return REDACTED

    # Preserve auth scheme while masking the token body.
    if " " in value:
        scheme, token = value.split(" ", 1)
        token = token.strip()
        if not token or len(token) <= 4:
            return REDACTED
        if token:
            return f"{scheme} {_mask_secret_text(token)}"
        return f"{scheme} {REDACTED}"

    if value.startswith("sk-") and len(value) > 7:
        return f"sk-****{value[-4:]}"

    if len(value) <= 6:
        return REDACTED

    if len(value) <= 8:
        return f"{value[:1]}***{value[-1:]}"

    return f"{value[:4]}****{value[-4:]}"


def _redact_sensitive_value(value: Any) -> Any:
    if isinstance(value, str):
        return _mask_secret_text(value)
    if isinstance(value, (dict, list, tuple)):
        return _redact_value(value)
    return REDACTED


def _redact_value(value: Any) -> Any:
    if isinstance(value, dict):
        return _redact_mapping(value)
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_redact_value(item) for item in value)
    return value


def _redact_mapping(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    if not isinstance(data, dict):
        return {}
    if not data:
        return {}
    redacted: Dict[str, Any] = {}
    sensitive_keys = SENSITIVE_KEYS
    for key, value in data.items():
        if str(key).lower() in sensitive_keys:
            redacted[key] = _redact_sensitive_value(value)
        else:
            redacted[key] = _redact_value(value)
    return redacted


class AuditLogger:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(
        self,
        *,
        action: str,
        result: str,
        principal: Optional[Dict[str, Any]] = None,
        trace_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        event = {
            "ts": int(time.time()),
            "action": action,
            "result": result,
            "principal": principal or {},
            "trace_id": trace_id,
            "details": _redact_mapping(details),
        }
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False) + "\n")


class AsyncAuditLogger:
    """异步审计日志记录器（内存队列 + 批量刷盘）"""

    def __init__(
        self,
        path: str | Path,
        *,
        batch_size: int = 50,
        flush_interval: float = 0.5,
        queue_maxsize: int = 1000,
        autostart: bool = True,
    ):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.batch_size = max(1, int(batch_size))
        self.flush_interval = max(0.01, float(flush_interval))
        self.queue_maxsize = max(1, int(queue_maxsize))
        self._queue: "queue.Queue[Dict[str, Any]]" = queue.Queue(maxsize=self.queue_maxsize)
        self._buffer: List[Dict[str, Any]] = []
        self._buffer_lock = threading.Lock()
        self._stats_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._worker: Optional[threading.Thread] = None
        self._written_events = 0
        self._dropped_events = 0

        if autostart:
            self.start()

    def start(self) -> None:
        if self._worker is not None and self._worker.is_alive():
            return
        self._stop_event.clear()
        self._worker = threading.Thread(
            target=self._run, name="async-audit-logger", daemon=True
        )
        self._worker.start()

    def _make_event(
        self,
        *,
        action: str,
        result: str,
        principal: Optional[Dict[str, Any]] = None,
        trace_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return {
            "ts": int(time.time()),
            "action": action,
            "result": result,
            "principal": principal or {},
            "trace_id": trace_id,
            "details": _redact_mapping(details),
        }

    def record(
        self,
        *,
        action: str,
        result: str,
        principal: Optional[Dict[str, Any]] = None,
        trace_id: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        event = self._make_event(
            action=action,
            result=result,
            principal=principal,
            trace_id=trace_id,
            details=details,
        )
        try:
            self._queue.put_nowait(event)
        except queue.Full:
            with self._stats_lock:
                self._dropped_events += 1

    def _drain_queue(self, timeout: float) -> None:
        try:
            first = self._queue.get(timeout=timeout)
        except queue.Empty:
            return

        items = [first]
        while len(items) < self.batch_size:
            try:
                items.append(self._queue.get_nowait())
            except queue.Empty:
                break
        with self._buffer_lock:
            self._buffer.extend(items)

    def _take_batch_for_flush(self, force: bool = False) -> List[Dict[str, Any]]:
        with self._buffer_lock:
            if not self._buffer:
                return []
            if not force and len(self._buffer) < self.batch_size:
                return []
            batch = self._buffer[: self.batch_size]
            del self._buffer[: self.batch_size]
            return batch

    def _write_batch(self, batch: List[Dict[str, Any]]) -> None:
        if not batch:
            return
        with self.path.open("a", encoding="utf-8") as f:
            for event in batch:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        with self._stats_lock:
            self._written_events += len(batch)

    def _flush_ready_batches(self, force: bool = False) -> None:
        while True:
            batch = self._take_batch_for_flush(force=force)
            if not batch:
                return
            self._write_batch(batch)
            if not force:
                return

    def _run(self) -> None:
        last_flush = time.time()
        while not self._stop_event.is_set():
            timeout = max(0.01, self.flush_interval - (time.time() - last_flush))
            self._drain_queue(timeout=timeout)

            if time.time() - last_flush >= self.flush_interval:
                self._flush_ready_batches(force=True)
                last_flush = time.time()
            else:
                self._flush_ready_batches(force=False)

        # 停止时清空队列与缓冲
        while True:
            try:
                item = self._queue.get_nowait()
            except queue.Empty:
                break
            with self._buffer_lock:
                self._buffer.append(item)
        self._flush_ready_batches(force=True)

    def close(self, timeout: float = 2.0) -> None:
        self._stop_event.set()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=timeout)
        if self._worker is None:
            # autostart=False 时直接刷掉缓冲和队列
            while True:
                try:
                    item = self._queue.get_nowait()
                except queue.Empty:
                    break
                with self._buffer_lock:
                    self._buffer.append(item)
            self._flush_ready_batches(force=True)

    def stats(self) -> Dict[str, Any]:
        with self._buffer_lock:
            buffered = len(self._buffer)
        with self._stats_lock:
            written = self._written_events
            dropped = self._dropped_events
        return {
            "pending_events": self._queue.qsize() + buffered,
            "written_events": written,
            "dropped_events": dropped,
            "queue_maxsize": self.queue_maxsize,
            "batch_size": self.batch_size,
            "flush_interval": self.flush_interval,
        }


def setup_audit(app: Any) -> None:
    path = os.getenv("AUDIT_LOG_PATH", "").strip()
    enabled = os.getenv("AUDIT_LOG_ENABLED", "1").lower() in {"1", "true", "yes"}
    async_enabled = os.getenv("AUDIT_LOG_ASYNC", "0").lower() in {"1", "true", "yes"}
    app.state.audit_enabled = enabled
    app.state.audit_log_path = path or None
    if enabled and path:
        if async_enabled:
            app.state.audit_logger = AsyncAuditLogger(
                path,
                batch_size=int(os.getenv("AUDIT_LOG_BATCH_SIZE", "50")),
                flush_interval=float(os.getenv("AUDIT_LOG_FLUSH_INTERVAL", "0.5")),
                queue_maxsize=int(os.getenv("AUDIT_LOG_QUEUE_MAXSIZE", "1000")),
            )
        else:
            app.state.audit_logger = AuditLogger(path)
    elif not hasattr(app.state, "audit_logger"):
        app.state.audit_logger = None


def record_audit_event(app: Any, **kwargs: Any) -> None:
    logger = getattr(app.state, "audit_logger", None)
    if logger is None:
        return
    logger.record(**kwargs)


def audit_status(app: Any) -> Dict[str, Any]:
    if app is None:
        return {"ok": False, "status": "unknown", "enabled": False}
    enabled = bool(getattr(app.state, "audit_enabled", False))
    log_path = getattr(app.state, "audit_log_path", None)
    return {
        "ok": enabled,
        "status": "healthy" if enabled else "disabled",
        "enabled": enabled,
        "sink": "jsonl_file" if log_path else "none",
        "path": log_path,
    }
