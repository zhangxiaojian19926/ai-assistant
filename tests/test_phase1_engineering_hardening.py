"""第一阶段（基础加固）TDD 测试：类型检查、结构化日志、API 分层、异常处理清理。"""

from __future__ import annotations

import gc
import json
import logging
from io import StringIO
from types import SimpleNamespace
import warnings
from pathlib import Path

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


def test_ci_workflow_contains_mypy_job():
    content = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "mypy" in content
    assert "typecheck" in content or "type-check" in content


def test_mypy_config_exists_and_targets_src():
    config_candidates = [Path("mypy.ini"), Path(".mypy.ini"), Path("pyproject.toml")]
    existing = [p for p in config_candidates if p.exists()]
    assert existing, "应提供 mypy 配置文件"
    content = "\n".join(p.read_text(encoding="utf-8") for p in existing)
    assert "src" in content


def test_json_formatter_outputs_structured_log():
    from src.observability.logging import JsonFormatter

    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="test.logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=42,
        msg="hello",
        args=(),
        exc_info=None,
    )
    record.trace_id = "abc123"
    record.path = "/health"
    record.status_code = 200

    payload = json.loads(formatter.format(record))
    assert payload["message"] == "hello"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "test.logger"
    assert payload["trace_id"] == "abc123"
    assert payload["path"] == "/health"
    assert payload["status_code"] == 200
    assert "timestamp" in payload


def test_api_schema_and_dependencies_modules_exist():
    from src.api import schemas, dependencies

    assert hasattr(schemas, "ChatRequest")
    assert hasattr(schemas, "ReadyResponse")
    assert hasattr(dependencies, "get_agent")
    assert hasattr(dependencies, "get_skill_registry")
    assert hasattr(dependencies, "get_mcp")


def test_api_schema_classes_are_defined_in_schemas_module():
    import src.api.schemas as schemas
    import src.api.routes as routes

    assert schemas.ChatRequest.__module__ == "src.api.schemas"
    assert routes.ChatRequest is schemas.ChatRequest
    assert routes.ExecuteRequest is schemas.ExecuteRequest
    assert routes.HealthResponse is schemas.HealthResponse


@pytest.mark.asyncio
async def test_chat_route_propagates_appexception_without_wrapping(monkeypatch):
    from src.errors import AppException
    from src.api import app
    import src.api.routes as routes
    from config.security import API_KEY

    class FailingAgent:
        async def process(self, message, session_id=None):  # noqa: ARG002
            raise AppException(status_code=418, code="UPSTREAM_FAIL", message="upstream failed")

    monkeypatch.setattr(routes, "get_agent", lambda: FailingAgent())
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        resp = await client.post(
            "/api/v1/chat",
            json={"message": "hi", "session_id": "tdd-phase1"},
            headers={"X-API-Key": API_KEY},
        )
    assert resp.status_code == 418
    payload = resp.json()
    assert payload["code"] == "UPSTREAM_FAIL"


def test_app_error_handler_emits_structured_log_fields():
    import asyncio

    from starlette.requests import Request

    import src.api.routes as routes
    from src.errors import AppException
    from src.observability.logging import JsonFormatter

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    request = Request(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/api/v1/chat",
            "raw_path": b"/api/v1/chat",
            "query_string": b"",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
            "state": {"trace_id": "trace-err-1"},
        },
        receive,
    )
    exc = AppException(status_code=400, code="INVALID_INPUT", message="bad payload")

    stream = StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    logger = routes.logger
    old_handlers = list(logger.handlers)
    old_propagate = logger.propagate
    logger.handlers = [handler]
    logger.propagate = False
    try:
        asyncio.run(routes.app_error_handler(request, exc))
    finally:
        logger.handlers = old_handlers
        logger.propagate = old_propagate

    log_line = stream.getvalue().strip().splitlines()[-1]
    payload = json.loads(log_line)
    assert payload["trace_id"] == "trace-err-1"
    assert payload["path"] == "/api/v1/chat"
    assert payload["status_code"] == 400
    assert payload["error_code"] == "INVALID_INPUT"


@pytest.mark.asyncio
async def test_registry_call_timeout_does_not_emit_coroutine_warning(monkeypatch):
    import asyncio
    import src.skills.registry as registry_mod
    from src.skills.base import BaseSkill, SkillResult

    class EchoSkill(BaseSkill):
        name = "echo_no_warn"
        parameters = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}

        async def execute(self, **kwargs) -> SkillResult:
            return SkillResult(success=True, output=kwargs["text"])

    monkeypatch.setattr(registry_mod.SkillRegistry, "_load_builtin_skills", lambda self: None)
    registry = registry_mod.SkillRegistry()
    registry.register(EchoSkill())

    async def fake_wait_for(awaitable, timeout):  # noqa: ARG001
        raise asyncio.TimeoutError()

    monkeypatch.setattr(registry_mod.asyncio, "wait_for", fake_wait_for)

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        result = await registry.call("echo_no_warn", text="x")
        del result
        gc.collect()

    runtime_warnings = [w for w in caught if "was never awaited" in str(w.message)]
    assert not runtime_warnings
