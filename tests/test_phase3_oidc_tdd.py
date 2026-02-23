"""第三阶段（OAuth2/OIDC）TDD 测试：先写失败测试（Red）。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from src.api import app
import src.api.routes as routes


@pytest.fixture(autouse=True)
def stub_mcp(monkeypatch):
    class StubMCP:
        def list_tools(self):
            return [{"name": "tool.a"}]

        def list_resources(self):
            return []

        def list_prompts(self):
            return []

    monkeypatch.setattr(routes, "get_mcp", lambda: StubMCP())


@pytest.fixture(autouse=True)
def clear_oidc_state():
    # 为未来 OIDC 集成预留 app.state 挂点
    for attr in ["oidc_validator", "oidc_enabled", "oidc_config", "auth_principal"]:
        if hasattr(app.state, attr):
            delattr(app.state, attr)
    yield
    for attr in ["oidc_validator", "oidc_enabled", "oidc_config", "auth_principal"]:
        if hasattr(app.state, attr):
            delattr(app.state, attr)


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


class TestOIDCRed:
    def test_oidc_module_exists_and_exports_api(self):
        from src.api import oidc as oidc_module  # noqa: PLC0415

        assert hasattr(oidc_module, "setup_oidc")
        assert hasattr(oidc_module, "oidc_status")
        assert hasattr(oidc_module, "validate_bearer_token")

    @pytest.mark.asyncio
    async def test_valid_bearer_token_allows_protected_api(self, client):
        app.state.oidc_enabled = True

        def validator(token: str):
            assert token == "good-token"
            return {"sub": "user-1", "roles": ["operator"]}

        app.state.oidc_validator = validator

        resp = await client.get(
            "/api/v1/mcp/tools",
            headers={"Authorization": "Bearer good-token"},
        )
        assert resp.status_code == 200
        assert resp.json() == [{"name": "tool.a"}]

    @pytest.mark.asyncio
    async def test_invalid_bearer_token_rejected(self, client):
        app.state.oidc_enabled = True

        def validator(_token: str):
            raise ValueError("invalid token")

        app.state.oidc_validator = validator

        resp = await client.get(
            "/api/v1/mcp/tools",
            headers={"Authorization": "Bearer bad-token"},
        )
        assert resp.status_code == 401
        assert resp.json()["code"] in {"AUTH_INVALID", "OIDC_INVALID_TOKEN"}

    @pytest.mark.asyncio
    async def test_health_reports_oidc_component(self, client):
        resp = await client.get("/health")
        assert resp.status_code == 200
        payload = resp.json()
        assert "components" in payload
        assert "oidc" in payload["components"]
        assert {"ok", "status", "required"}.issubset(payload["components"]["oidc"].keys())
