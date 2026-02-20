"""
攻击用例测试
"""

import pytest
from fastapi.testclient import TestClient

from src.api import app
from src.executor.sandbox import CodeSandbox
from config.security import API_KEY


class TestAttackCases:
    """常见攻击路径验证"""

    @pytest.fixture
    def client(self):
        client = TestClient(app)
        client.headers = {"X-API-Key": API_KEY}
        return client

    @pytest.mark.asyncio
    async def test_attack_dangerous_code_blocked(self):
        sandbox = CodeSandbox(timeout=5, use_docker=False)
        result = await sandbox.run("import os\nos.system('id')", language="python")
        assert result.success is False
        assert "不允许" in result.error

    def test_attack_skill_call_forbidden(self, client):
        response = client.post(
            "/api/v1/skills/call",
            json={"name": "__proto__"},
            headers=client.headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == "SKILL_FORBIDDEN"

    def test_attack_timeout_out_of_range(self, client):
        response = client.post(
            "/api/v1/execute",
            json={"code": "print(1)", "timeout": 999},
            headers=client.headers,
        )
        assert response.status_code == 422
