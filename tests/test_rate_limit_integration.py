"""slowapi 真实限流集成测试（独立应用，避免 TestClient/项目应用 429 路径卡住）"""

import asyncio

import pytest
from fastapi import FastAPI, Request
from starlette.responses import JSONResponse
from httpx import ASGITransport, AsyncClient

try:
    from slowapi import Limiter
    from slowapi.errors import RateLimitExceeded
    from slowapi.util import get_remote_address
    try:
        from slowapi import _rate_limit_exceeded_handler
    except Exception:  # pragma: no cover - 兼容不同 slowapi 版本
        from slowapi.extension import _rate_limit_exceeded_handler
except Exception as exc:  # pragma: no cover - 环境未安装时跳过
    Limiter = None
    RateLimitExceeded = None
    get_remote_address = None
    _rate_limit_exceeded_handler = None
    _slowapi_import_error = exc
else:
    _slowapi_import_error = None


pytestmark = pytest.mark.asyncio


class TestRateLimitIntegration:
    """使用 httpx.AsyncClient + ASGITransport 验证真实 slowapi 限流"""

    @pytest.mark.parametrize("headers_enabled", [False, True])
    async def test_slowapi_rate_limit_with_asgi_transport(self, headers_enabled: bool):
        if _slowapi_import_error is not None or not (Limiter and get_remote_address):
            pytest.skip(f"slowapi 不可用: {_slowapi_import_error}")

        limiter = Limiter(key_func=get_remote_address, headers_enabled=headers_enabled)
        test_app = FastAPI()
        test_app.state.limiter = limiter
        if RateLimitExceeded:
            # slowapi 自带 handler 为同步函数；在部分 anyio/python 组合下会触发线程池卡住。
            async def _async_rate_limit_handler(request: Request, exc: Exception):
                response = JSONResponse({"error": f"Rate limit exceeded: {exc}"}, status_code=429)
                view_limit = getattr(request.state, "view_rate_limit", None)
                return request.app.state.limiter._inject_headers(response, view_limit)

            test_app.add_exception_handler(RateLimitExceeded, _async_rate_limit_handler)

        @test_app.get("/limited")
        @limiter.limit("2/second")
        async def limited(request: Request):  # noqa: ARG001 - slowapi 需要 request 参数
            return JSONResponse({"ok": True})

        async def run_requests():
            transport = ASGITransport(
                app=test_app,
                client=("127.0.0.88", 12345),
                raise_app_exceptions=False,
            )
            async with AsyncClient(transport=transport, base_url="http://testserver", timeout=2.0) as client:
                r1 = await client.get("/limited")
                r2 = await client.get("/limited")
                r3 = await client.get("/limited")
                return r1, r2, r3

        # 显式超时保护：即使 pytest-timeout 未安装也不会卡住。
        r1, r2, r3 = await asyncio.wait_for(run_requests(), timeout=5)

        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 429
        has_limit_header = "x-ratelimit-limit" in r1.headers or "X-RateLimit-Limit" in r1.headers
        if headers_enabled:
            assert has_limit_header
        else:
            assert not has_limit_header
