"""第二阶段可观测性测试 - TDD 模式"""

import asyncio
import json

from starlette.requests import Request
from starlette.responses import JSONResponse

from src.api.middleware import TRACE_ID_HEADER, TraceIDMiddleware
from src.errors import AppException, ErrorCode


def test_trace_id_middleware():
    """测试 trace_id 生成和传递"""
    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    def make_request(headers=None):
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/ping",
            "raw_path": b"/ping",
            "query_string": b"",
            "headers": headers or [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
        }
        return Request(scope, receive)

    middleware = TraceIDMiddleware(app=lambda *_args, **_kwargs: None)

    async def call_next(req: Request):
        return JSONResponse({"trace_id": req.state.trace_id})

    # 未传入时应自动生成
    req1 = make_request()
    resp1 = asyncio.run(middleware.dispatch(req1, call_next))
    generated_trace_id = resp1.headers.get(TRACE_ID_HEADER)
    assert generated_trace_id
    assert json.loads(resp1.body)["trace_id"] == generated_trace_id

    # 传入时应透传
    incoming_trace_id = "trace-id-from-client"
    req2 = make_request(headers=[(TRACE_ID_HEADER.lower().encode(), incoming_trace_id.encode())])
    resp2 = asyncio.run(middleware.dispatch(req2, call_next))
    assert resp2.headers.get(TRACE_ID_HEADER) == incoming_trace_id
    assert json.loads(resp2.body)["trace_id"] == incoming_trace_id


def test_app_exception_to_dict():
    """测试统一错误模型"""
    exc = AppException(
        status_code=400,
        code=ErrorCode.TIMEOUT,
        message="请求超时",
        details={"retryable": True},
    )

    payload = exc.to_dict()
    assert payload == {"code": "TIMEOUT", "message": "请求超时"}

    payload_with_trace = exc.to_dict(trace_id="trace-123")
    assert payload_with_trace == {
        "code": "TIMEOUT",
        "message": "请求超时",
        "trace_id": "trace-123",
    }

    payload_with_details = exc.to_dict(trace_id="trace-123", include_details=True)
    assert payload_with_details == {
        "code": "TIMEOUT",
        "message": "请求超时",
        "trace_id": "trace-123",
        "details": {"retryable": True},
    }


def test_error_response_with_trace_id():
    """测试错误响应包含 trace_id"""
    async def app_error_handler(request: Request, exc: AppException):
        trace_id = getattr(request.state, "trace_id", None)
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_dict(trace_id=trace_id),
        )

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    request = Request(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/fail",
            "raw_path": b"/fail",
            "query_string": b"",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
            "state": {"trace_id": "trace-xyz"},
        },
        receive,
    )
    exc = AppException(status_code=400, code="INVALID_INPUT", message="参数错误")

    resp = asyncio.run(app_error_handler(request, exc))
    assert resp.status_code == 400
    assert json.loads(resp.body) == {
        "code": "INVALID_INPUT",
        "message": "参数错误",
        "trace_id": "trace-xyz",
    }
