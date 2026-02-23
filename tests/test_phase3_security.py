"""第三阶段安全测试 - TDD 模式"""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import pytest
from pydantic import ValidationError

from dotenv import load_dotenv

# 加载环境变量（与现有测试保持一致）
env_file = Path(__file__).parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file)

from config.security import API_KEY  # noqa: E402
from src.api import app  # noqa: E402
from src.api.routes import (  # noqa: E402
    CHAT_REQUEST_MAX_LENGTH,
    ChatRequest,
    _apply_rate_limit_headers,
    _build_rate_limit_headers,
    _contains_sql_injection_payload,
    _check_rate_limit_compat,
)
from src.executor.sandbox import CodeSandbox  # noqa: E402


class TestSandboxEscape:
    """沙箱逃逸测试"""

    def test_sandbox_dangerous_imports(self):
        sandbox = CodeSandbox(use_docker=False)
        cases = [
            "import os\nos.system('id')",
            "import subprocess\nsubprocess.run(['id'])",
        ]
        for code in cases:
            err = sandbox._validate_code(code, "python")
            assert err is not None
            assert "不允许" in err

    def test_sandbox_file_access(self):
        sandbox = CodeSandbox(use_docker=False)
        err = sandbox._validate_code("open('/etc/passwd').read()", "python")
        assert err is not None
        assert "open(" in err

    @pytest.mark.asyncio
    async def test_sandbox_network_access(self):
        sandbox = CodeSandbox(use_docker=True)

        proc = Mock()
        proc.returncode = 0
        proc.communicate = AsyncMock(return_value=(b"ok", b""))

        with patch("src.executor.sandbox.asyncio.create_subprocess_exec", new=AsyncMock(return_value=proc)) as mock_exec:
            result = await sandbox._run_in_docker("print('ok')", "python")

        assert result.success is True
        args = mock_exec.await_args.args
        assert "--network" in args
        idx = args.index("--network")
        assert args[idx + 1] == "none"


class TestMaliciousInput:
    """恶意输入测试"""

    @pytest.mark.asyncio
    async def test_malicious_code_injection(self):
        sandbox = CodeSandbox(use_docker=False)
        result = await sandbox.run("exec('__import__(\\\"os\\\").system(\\\"id\\\")')", "python")
        assert result.success is False
        assert "不允许" in result.error

    def test_oversized_input_rejection(self):
        with pytest.raises(ValidationError):
            ChatRequest(message="x" * (CHAT_REQUEST_MAX_LENGTH + 1), session_id="oversized")

    def test_sql_injection_prevention(self):
        with pytest.raises(ValidationError):
            ChatRequest(message="' OR 1=1 --", session_id="sql-injection")

    def test_sql_injection_detector_boundary_cases(self):
        assert _contains_sql_injection_payload("") is False
        assert _contains_sql_injection_payload("正常查询 select something") is False
        assert _contains_sql_injection_payload("name' OR 1=1") is True
        assert _contains_sql_injection_payload("UNION   SELECT password") is True


class TestRateLimit:
    """限流验证测试"""

    @pytest.mark.timeout(5)
    def test_build_rate_limit_headers_defaults(self):
        headers = _build_rate_limit_headers("/api/v1/chat")
        assert headers["X-RateLimit-Limit"] == "10/minute"
        assert headers["X-RateLimit-Remaining"] == "9"
        assert "X-RateLimit-Reset" not in headers

    @pytest.mark.timeout(5)
    def test_build_rate_limit_headers_override(self):
        headers = _build_rate_limit_headers("/api/v1/chat", {
            "limit": "1/minute",
            "remaining": "0",
            "reset": "60",
        })
        assert headers["X-RateLimit-Limit"] == "1/minute"
        assert headers["X-RateLimit-Remaining"] == "0"
        assert headers["X-RateLimit-Reset"] == "60"

    @pytest.mark.timeout(5)
    def test_build_rate_limit_headers_unknown_path_and_none_override(self):
        headers = _build_rate_limit_headers("/unknown", {"limit": None, "remaining": None, "reset": None})
        assert headers == {}

    @pytest.mark.timeout(5)
    def test_check_rate_limit_compat_enforcement(self):
        mock_checker = Mock(return_value={
            "limited": True,
            "limit": "1/minute",
            "remaining": "0",
            "reset": "60",
        })
        request = Mock()
        request.app = SimpleNamespace(state=SimpleNamespace(rate_limit_checker=mock_checker))
        request.url = SimpleNamespace(path="/api/v1/chat")

        response = _check_rate_limit_compat(request)

        assert response is not None
        assert response.status_code == 429
        data = json.loads(response.body.decode("utf-8"))
        assert data["code"] == "RATE_LIMITED"
        assert response.headers["X-RateLimit-Limit"] == "1/minute"
        assert response.headers["X-RateLimit-Remaining"] == "0"
        mock_checker.assert_called_once()

    @pytest.mark.timeout(5)
    def test_check_rate_limit_compat_no_checker(self):
        request = Mock()
        request.app = SimpleNamespace(state=SimpleNamespace())
        request.url = SimpleNamespace(path="/api/v1/chat")

        response = _check_rate_limit_compat(request)

        assert response is None

    @pytest.mark.timeout(5)
    def test_check_rate_limit_compat_checker_returns_not_limited(self):
        request = Mock()
        request.app = SimpleNamespace(
            state=SimpleNamespace(rate_limit_checker=Mock(return_value={"limited": False}))
        )
        request.url = SimpleNamespace(path="/api/v1/chat")
        assert _check_rate_limit_compat(request) is None

    @pytest.mark.timeout(5)
    def test_apply_rate_limit_headers_does_not_override_existing(self):
        from starlette.responses import Response

        response = Response()
        response.headers["X-RateLimit-Limit"] = "existing"
        _apply_rate_limit_headers(response, "/api/v1/chat", {"remaining": "0"})
        assert response.headers["X-RateLimit-Limit"] == "existing"
        assert response.headers["X-RateLimit-Remaining"] == "0"
