"""
API 接口测试
"""

import pytest
from fastapi.testclient import TestClient
import os
from pathlib import Path

# 加载环境变量
from dotenv import load_dotenv
env_file = Path(__file__).parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file)

from src.api import app


@pytest.fixture
def client():
    """创建测试客户端（带认证）"""
    client = TestClient(app)
    
    # 获取API Key
    try:
        from config.security import API_KEY
        api_key = API_KEY
    except ImportError:
        api_key = os.getenv("API_KEY", "change-me-in-production")
    
    # 为客户端添加默认头部
    client.api_key = api_key
    client.headers = {"X-API-Key": api_key}
    
    return client


class TestRoot:
    """根路径测试"""
    
    def test_root(self, client):
        """测试根路径"""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "AI Assistant"
        assert "version" in data


class TestHealth:
    """健康检查测试"""
    
    def test_health(self, client):
        """测试健康检查"""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "components" in data


class TestChat:
    """对话接口测试"""
    
    def test_chat_simple(self, client):
        """测试简单对话"""
        response = client.post(
            "/api/v1/chat",
            json={"message": "你好", "session_id": "chat-simple-session"},
            headers=client.headers
        )
        assert response.status_code == 200
        data = response.json()
        assert "response" in data
        assert "session_id" in data
    
    def test_chat_with_session(self, client):
        """测试带 session 的对话"""
        response = client.post(
            "/api/v1/chat",
            json={"message": "测试", "session_id": "test-session-123"},
            headers=client.headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["session_id"] == "test-session-123"

    def test_chat_session_id_required(self, client):
        """session_id 必须显式传入"""
        response = client.post(
            "/api/v1/chat",
            json={"message": "测试"},
            headers=client.headers
        )
        assert response.status_code == 422


class TestExecute:
    """代码执行测试"""
    
    def test_execute_simple(self, client):
        """测试简单代码执行"""
        response = client.post(
            "/api/v1/execute",
            json={"code": "print('Hello, World!')"},
            headers=client.headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == True
        assert "Hello, World!" in data["output"]
    
    def test_execute_with_error(self, client):
        """测试错误代码执行"""
        response = client.post(
            "/api/v1/execute",
            json={"code": "1/0"},
            headers=client.headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == False
        assert data["error"] is not None
    
    def test_execute_with_timeout(self, client):
        """测试超时"""
        response = client.post(
            "/api/v1/execute",
            json={"code": "while True: pass", "timeout": 2},
            headers=client.headers
        )
        assert response.status_code == 200
        data = response.json()
        # 超时应该返回失败
        assert data["success"] == False or data["error"] is not None

    def test_execute_timeout_range_limit(self, client):
        """timeout 应限制在 1-60 秒"""
        response = client.post(
            "/api/v1/execute",
            json={"code": "print(1)", "timeout": 0},
            headers=client.headers
        )
        assert response.status_code == 422


class TestSkills:
    """技能接口测试"""
    
    def test_list_skills(self, client):
        """测试获取技能列表"""
        response = client.get("/api/v1/skills", headers=client.headers)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
    
    def test_call_skill_not_found(self, client):
        """测试调用不存在的技能"""
        response = client.post(
            "/api/v1/skills/call",
            json={"name": "nonexistent_skill"},
            headers=client.headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] == False

    def test_call_skill_whitelist_block(self, client):
        """白名单之外的技能被拒绝"""
        response = client.post(
            "/api/v1/skills/call",
            json={"name": "dangerous_skill"},
            headers=client.headers
        )
        assert response.status_code == 200
        data = response.json()
        assert data["code"] == "SKILL_FORBIDDEN"


class TestMCP:
    """MCP 接口测试"""
    
    def test_list_tools(self, client):
        """测试获取工具列表"""
        response = client.get("/api/v1/mcp/tools", headers=client.headers)
        assert response.status_code == 200
    
    def test_list_resources(self, client):
        """测试获取资源列表"""
        response = client.get("/api/v1/mcp/resources", headers=client.headers)
        assert response.status_code == 200
    
    def test_list_prompts(self, client):
        """测试获取 Prompt 列表"""
        response = client.get("/api/v1/mcp/prompts", headers=client.headers)
        assert response.status_code == 200
