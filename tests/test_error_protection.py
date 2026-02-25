import json

import pytest
from starlette.requests import Request

import src.api.routes as routes
from src.errors import AppException


def _build_request(path: str = "/api/v1/test") -> Request:
    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "headers": [],
        "client": ("127.0.0.1", 12345),
        "server": ("testserver", 80),
        "state": {},
        "app": routes.app,
    }
    request = Request(scope)
    request.state.trace_id = "trace-test"
    return request


@pytest.mark.asyncio
async def test_production_hides_stack_trace(monkeypatch):
    monkeypatch.setattr(routes, "HIDE_ERROR_DETAILS", True)
    request = _build_request()
    exc = RuntimeError("Traceback (most recent call last):\nsecret internals")

    response = await routes.global_exception_handler(request, exc)
    payload = json.loads(response.body)

    serialized = json.dumps(payload, ensure_ascii=False)
    assert "Traceback" not in serialized
    assert "secret internals" not in serialized


@pytest.mark.asyncio
async def test_production_hides_internal_paths(monkeypatch):
    monkeypatch.setattr(routes, "HIDE_ERROR_DETAILS", True)
    request = _build_request()
    exc = RuntimeError("boom at /srv/app/src/internal/service.py:42")

    response = await routes.global_exception_handler(request, exc)
    payload = json.loads(response.body)

    serialized = json.dumps(payload, ensure_ascii=False)
    assert "/srv/app" not in serialized
    assert "internal/service.py" not in serialized


@pytest.mark.asyncio
async def test_production_shows_generic_error(monkeypatch):
    monkeypatch.setattr(routes, "HIDE_ERROR_DETAILS", True)
    request = _build_request()
    exc = AppException(
        status_code=500,
        code="INTERNAL_ERROR",
        message="db failed at /srv/app/secret.py\nTraceback...",
    )

    response = await routes.app_error_handler(request, exc)
    payload = json.loads(response.body)

    assert payload["code"] == "INTERNAL_ERROR"
    assert payload["message"] == "服务器内部错误"
    assert "trace_id" in payload


@pytest.mark.asyncio
async def test_error_message_differs_between_dev_and_production(monkeypatch):
    request = _build_request()
    exc = RuntimeError("debug detail: /srv/app/service.py exploded")

    monkeypatch.setattr(routes, "HIDE_ERROR_DETAILS", False)
    dev_response = await routes.global_exception_handler(request, exc)
    dev_payload = json.loads(dev_response.body)

    monkeypatch.setattr(routes, "HIDE_ERROR_DETAILS", True)
    prod_response = await routes.global_exception_handler(request, exc)
    prod_payload = json.loads(prod_response.body)

    assert "debug detail" in dev_payload["message"]
    assert prod_payload["message"] == "服务器内部错误"
    assert prod_payload["message"] != dev_payload["message"]
