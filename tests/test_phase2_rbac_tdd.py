"""第二阶段（RBAC）TDD 测试：先写失败测试（Red）。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from config.security import API_KEY
from src.api import app
import src.api.routes as routes


pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def stub_dependencies(monkeypatch):
    class StubAgent:
        async def process(self, message, session_id=None):  # noqa: ARG002
            return "ok"

    class StubSandbox:
        def __init__(self, *args, **kwargs):  # noqa: ANN002, ANN003
            pass

        async def run(self, code, language="python"):  # noqa: ARG002
            return SimpleNamespace(success=True, output="ok", duration=0.01)

    class StubRegistry:
        async def call(self, name, **kwargs):  # noqa: ARG002
            return SimpleNamespace(success=True, output="ok", data={})

        def list(self):
            return [{"name": "qa", "description": "qa", "parameters": {}}]

    monkeypatch.setattr(routes, "get_agent", lambda: StubAgent())
    monkeypatch.setattr(routes, "CodeSandbox", StubSandbox)
    monkeypatch.setattr(routes, "get_skill_registry", lambda: StubRegistry())


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


def _set_role_map(role: str) -> None:
    # 未来 RBAC 实现预期读取 app.state.api_key_roles
    app.state.api_key_roles = {API_KEY: role}


class TestRBACRed:
    async def test_execute_forbidden_for_readonly_role(self, client):
        _set_role_map("readonly")
        resp = await client.post(
            "/api/v1/execute",
            json={"code": "print(1)"},
            headers={"X-API-Key": API_KEY},
        )
        assert resp.status_code == 403
        data = resp.json()
        assert data["code"] == "FORBIDDEN"
        assert "权限" in data["message"]

    async def test_execute_allowed_for_operator_role(self, client):
        _set_role_map("operator")
        resp = await client.post(
            "/api/v1/execute",
            json={"code": "print(1)"},
            headers={"X-API-Key": API_KEY},
        )
        assert resp.status_code == 200

    async def test_skill_call_forbidden_for_readonly_role(self, client):
        _set_role_map("readonly")
        resp = await client.post(
            "/api/v1/skills/call",
            json={"name": "qa", "arguments": {"question": "x"}},
            headers={"X-API-Key": API_KEY},
        )
        assert resp.status_code == 403
        data = resp.json()
        assert data["code"] == "FORBIDDEN"

    async def test_mcp_tools_allowed_for_readonly_role(self, client):
        _set_role_map("readonly")
        resp = await client.get("/api/v1/mcp/tools", headers={"X-API-Key": API_KEY})
        assert resp.status_code == 200
