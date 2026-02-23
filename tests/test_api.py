"""
API 接口测试
"""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from dotenv import load_dotenv
from httpx import ASGITransport, AsyncClient

# 加载环境变量
env_file = Path(__file__).parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file)

from src.api import app
import src.api.routes as routes


pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def stub_api_dependencies(monkeypatch):
    class StubAgent:
        async def process(self, message, session_id=None):  # noqa: ARG002
            return f"echo:{message}"

    class StubSandbox:
        def __init__(self, *args, **kwargs):  # noqa: D401, ANN002, ANN003
            pass

        async def run(self, code, language="python"):  # noqa: ARG002
            if "while True" in code:
                return SimpleNamespace(success=False, output="", duration=0.01)
            if "1/0" in code:
                return SimpleNamespace(success=False, output="", duration=0.01)
            return SimpleNamespace(success=True, output="Hello, World!\n", duration=0.01)

    class StubRegistry:
        def list(self):
            return [
                {"name": "qa", "description": "qa", "parameters": {}},
                {"name": "web_search", "description": "ws", "parameters": {}},
            ]

        async def call(self, name, **kwargs):  # noqa: ARG002
            return SimpleNamespace(success=True, output="ok", data={"k": 1})

    class StubMCP:
        def list_tools(self):
            return []

        def list_resources(self):
            return []

        def list_prompts(self):
            return []

    monkeypatch.setattr(routes, "get_agent", lambda: StubAgent())
    monkeypatch.setattr(routes, "CodeSandbox", StubSandbox)
    monkeypatch.setattr(routes, "get_skill_registry", lambda: StubRegistry())
    monkeypatch.setattr(routes, "get_mcp", lambda: StubMCP())


@pytest_asyncio.fixture
async def client():
    """创建测试客户端（带认证）"""
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        try:
            from config.security import API_KEY

            api_key = API_KEY
        except ImportError:
            api_key = os.getenv("API_KEY", "change-me-in-production")
        c.api_key = api_key
        c.headers = {"X-API-Key": api_key}
        yield c


class TestRoot:
    """根路径测试"""

    async def test_root(self, client):
        response = await client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "AI Assistant"
        assert "version" in data


class TestHealth:
    """健康检查测试"""

    async def test_health(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "components" in data
        assert "dependencies" in data
        assert "security" in data
        assert "metrics" in data["components"]

    async def test_ready(self, client):
        response = await client.get("/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["ready"] is True
        assert data["status"] == "ready"
        assert "components" in data

    async def test_metrics_endpoint_exposed(self, client):
        response = await client.get("/metrics")
        assert response.status_code in (200, 503)
        assert "text/plain" in response.headers.get("content-type", "")


class TestChat:
    """对话接口测试"""

    async def test_chat_simple(self, client):
        response = await client.post(
            "/api/v1/chat",
            json={"message": "你好", "session_id": "chat-simple-session"},
            headers=client.headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "session_id" in data

    async def test_chat_with_session(self, client):
        response = await client.post(
            "/api/v1/chat",
            json={"message": "测试", "session_id": "test-session-123"},
            headers=client.headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "test-session-123"

    async def test_chat_session_id_required(self, client):
        response = await client.post(
            "/api/v1/chat",
            json={"message": "测试"},
            headers=client.headers,
        )
        assert response.status_code == 422


class TestExecute:
    """代码执行测试"""

    async def test_execute_simple(self, client):
        response = await client.post(
            "/api/v1/execute",
            json={"code": "print('Hello, World!')"},
            headers=client.headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert "Hello, World!" in data["output"]

    async def test_execute_with_error(self, client):
        response = await client.post(
            "/api/v1/execute",
            json={"code": "1/0"},
            headers=client.headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert data["error"] is not None

    async def test_execute_with_timeout(self, client):
        response = await client.post(
            "/api/v1/execute",
            json={"code": "while True: pass", "timeout": 2},
            headers=client.headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False or data["error"] is not None

    async def test_execute_timeout_range_limit(self, client):
        response = await client.post(
            "/api/v1/execute",
            json={"code": "print(1)", "timeout": 0},
            headers=client.headers,
        )
        assert response.status_code == 422


class TestSkills:
    """技能接口测试"""

    async def test_list_skills(self, client):
        response = await client.get("/api/v1/skills", headers=client.headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    async def test_call_skill_not_found(self, client):
        response = await client.post(
            "/api/v1/skills/call",
            json={"name": "nonexistent_skill"},
            headers=client.headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False

    async def test_call_skill_whitelist_block(self, client):
        response = await client.post(
            "/api/v1/skills/call",
            json={"name": "dangerous_skill"},
            headers=client.headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == "SKILL_FORBIDDEN"


class TestMCP:
    """MCP 接口测试"""

    async def test_list_tools(self, client):
        response = await client.get("/api/v1/mcp/tools", headers=client.headers)
        assert response.status_code == 200

    async def test_list_resources(self, client):
        response = await client.get("/api/v1/mcp/resources", headers=client.headers)
        assert response.status_code == 200

    async def test_list_prompts(self, client):
        response = await client.get("/api/v1/mcp/prompts", headers=client.headers)
        assert response.status_code == 200
