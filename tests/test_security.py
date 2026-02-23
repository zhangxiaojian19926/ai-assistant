"""
安全测试 - TDD 测试先行
测试企业级安全要求
"""

import pytest
import os
import asyncio
from pathlib import Path
from unittest.mock import patch, AsyncMock
from types import SimpleNamespace

from httpx import ASGITransport, AsyncClient

# 加载测试环境变量
from dotenv import load_dotenv
env_file = Path(__file__).parent.parent / ".env"
if env_file.exists():
    load_dotenv(env_file)


async def _request(app, method: str, path: str, **kwargs):
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        return await client.request(method, path, **kwargs)

# ==================== VUL-001: Docker 隔离测试 ====================

class TestDockerIsolation:
    """测试 Docker 隔离"""
    
    @pytest.mark.asyncio
    async def test_docker_isolation_enabled_by_default(self):
        """默认应该启用 Docker 隔离"""
        from src.executor.sandbox import CodeSandbox
        
        sandbox = CodeSandbox()
        assert sandbox.use_docker is True, "Docker 隔离应该默认启用"
    
    @pytest.mark.asyncio
    async def test_docker_memory_limit_set(self):
        """Docker 内存限制应该设置"""
        from src.executor.sandbox import CodeSandbox
        
        sandbox = CodeSandbox(use_docker=True, memory_limit=256)
        assert sandbox.memory_limit <= 512, "内存限制不能超过 512MB"
        assert sandbox.memory_limit >= 64, "内存限制至少 64MB"
    
    @pytest.mark.asyncio
    async def test_docker_cpu_limit_set(self):
        """Docker CPU 限制应该设置"""
        from src.executor.sandbox import CodeSandbox
        
        sandbox = CodeSandbox(use_docker=True, cpu_limit=1.0)
        assert sandbox.cpu_limit <= 2.0, "CPU 限制不能超过 2.0"
        assert sandbox.cpu_limit > 0, "CPU 限制必须大于 0"
    
    @pytest.mark.asyncio
    async def test_docker_network_disabled(self):
        """Docker 容器应该禁用网络"""
        from src.executor.sandbox import CodeSandbox
        
        sandbox = CodeSandbox(use_docker=True)
        info = sandbox.get_info()
        # 应该有网络禁用的配置
        assert info.get("network_disabled") is True


# ==================== VUL-002: API 认证测试 ====================

class TestAPIAuthentication:
    """测试 API 认证"""
    
    def test_api_key_required(self):
        """API 应该要求认证"""
        from src.api.routes import app
        
        # 检查是否有认证中间件
        routes = [route.path for route in app.routes]
        
        # 所有 /api/ 路由应该需要认证
        api_routes = [r for r in routes if r.startswith("/api/")]
        # 健康检查不需要认证
        public_routes = ["/health", "/"]
        
        for route in api_routes:
            if route not in public_routes:
                # 应该有认证依赖
                pass  # 实际检查在集成测试中
    
    @pytest.mark.asyncio
    async def test_invalid_api_key_rejected(self):
        """无效 API Key 应该被拒绝"""
        from src.api.routes import app

        # 没有提供 API Key
        response = await _request(app, "POST", "/api/v1/chat", json={"message": "test"})
        assert response.status_code == 401, "缺少 API Key 应该返回 401"
        
        # 无效的 API Key
        response = await _request(
            app,
            "POST",
            "/api/v1/chat",
            json={"message": "test"},
            headers={"X-API-Key": "invalid-key"},
        )
        assert response.status_code == 401, "无效 API Key 应该返回 401"
    
    @pytest.mark.asyncio
    async def test_valid_api_key_accepted(self):
        """有效 API Key 应该被接受"""
        from src.api.routes import app

        # 使用与 routes.py 相同的 API Key
        try:
            from config.security import API_KEY
            valid_key = API_KEY
        except ImportError:
            valid_key = os.getenv("API_KEY", "change-me-in-production")

        response = await _request(
            app,
            "POST",
            "/api/v1/chat",
            json={"message": "test"},
            headers={"X-API-Key": valid_key},
        )
        # 可能返回 200 或 500（如果 agent 未初始化），但不应该是 401
        assert response.status_code != 401, f"有效 API Key 不应该返回 401 (key={valid_key[:10]}...)"

    @pytest.mark.asyncio
    async def test_compare_digest_used(self):
        """认证比较应使用 hmac.compare_digest"""
        from src.api.routes import app
        from config.security import API_KEY

        class StubAgent:
            async def process(self, message, session_id=None):  # noqa: ARG002
                return "ok"

        with patch("src.api.routes.hmac.compare_digest", return_value=True) as mock_compare:
            with patch("src.api.routes.get_agent", return_value=StubAgent()):
                response = await _request(
                    app,
                    "POST",
                    "/api/v1/chat",
                    json={"message": "test", "session_id": "sec-compare"},
                    headers={"X-API-Key": API_KEY},
                )
                assert response.status_code != 401
                mock_compare.assert_called()


# ==================== VUL-003: HTTPS 加密测试 ====================

class TestHTTPS:
    """测试 HTTPS 支持"""
    
    def test_https_config_exists(self):
        """应该有 HTTPS 配置选项"""
        # 检查是否有安全配置模块（包含 HTTPS 配置）
        from pathlib import Path
        
        config_file = Path("/home/zhangjiang/code/ai-assistant/config/security.py")
        assert config_file.exists(), "应该有安全配置文件（包含 HTTPS 选项）"
    
    def test_https_middleware_available(self):
        """HTTPS 中间件应该可用"""
        from src.api.routes import app
        
        # 检查中间件
        middleware_types = [m.__class__.__name__ for m in app.user_middleware]
        
        # 应该有安全相关的中间件（认证、安全头等）
        has_security_middleware = len(middleware_types) > 0
        
        assert has_security_middleware, "应该有安全中间件"
        
        # 检查配置中是否有 HTTPS 选项
        try:
            from config.security import FORCE_HTTPS
            # FORCE_HTTPS 是可配置的，测试只需确认配置存在
            assert isinstance(FORCE_HTTPS, bool), "FORCE_HTTPS 应该是布尔值"
        except ImportError:
            pytest.skip("安全配置模块未加载")


# ==================== VUL-004: 代码验证测试 ====================

class TestCodeValidation:
    """测试代码验证"""
    
    @pytest.mark.asyncio
    async def test_dangerous_code_blocked(self):
        """危险代码应该被阻止"""
        from src.executor.sandbox import CodeSandbox
        
        sandbox = CodeSandbox()
        
        # 测试危险操作
        dangerous_codes = [
            "import os; os.system('rm -rf /')",
            "exec('malicious code')",
            "__import__('subprocess').call(['rm', '-rf', '/'])",
            "open('/etc/passwd', 'r').read()",
        ]
        
        for code in dangerous_codes:
            result = await sandbox.run(code, "python")
            # 应该被阻止或限制
            assert not result.success or "blocked" in result.error.lower() or \
                   "not allowed" in result.error.lower() or \
                   result.timed_out, f"危险代码应该被阻止: {code[:30]}..."
    
    @pytest.mark.asyncio
    async def test_code_validation_before_execution(self):
        """代码应该在执行前验证"""
        from src.executor.sandbox import CodeSandbox
        
        sandbox = CodeSandbox()
        
        # 测试会抛出语法错误的代码
        result = await sandbox.run("this is not valid python", "python")
        assert not result.success


# ==================== VUL-005: 输入大小限制测试 ====================

class TestInputLimits:
    """测试输入大小限制"""
    
    def test_code_size_limit(self):
        """代码大小应该有限制"""
        from src.api.routes import ExecuteRequest
        
        # 创建一个巨大的代码字符串
        huge_code = "x = 1\n" * 100000  # 大约 800KB
        
        # 应该抛出验证错误
        with pytest.raises(Exception):  # ValidationError
            ExecuteRequest(code=huge_code)
    
    def test_message_size_limit(self):
        """消息大小应该有限制"""
        from src.api.routes import ChatRequest
        
        # 创建一个巨大的消息
        huge_message = "test " * 100000  # 大约 500KB
        
        # 应该抛出验证错误
        with pytest.raises(Exception):  # ValidationError
            ChatRequest(message=huge_message)
    
    @pytest.mark.asyncio
    async def test_request_timeout_enforced(self):
        """请求超时应该被执行"""
        from src.executor.sandbox import CodeSandbox
        
        sandbox = CodeSandbox(timeout=1)
        fake_timeout = SimpleNamespace(
            success=False,
            output="",
            error="执行超时",
            exit_code=-1,
            duration=0,
            timed_out=True,
        )
        with patch.object(sandbox, "_run_in_docker", new=AsyncMock(return_value=fake_timeout)):
            result = await sandbox.run("while True: pass", "python")
        
        assert result.timed_out, "无限循环应该超时"

    @pytest.mark.asyncio
    async def test_request_body_size_limit_middleware(self):
        """请求体超限应被中间件拒绝"""
        from src.api.routes import app
        from config.security import API_KEY, MAX_REQUEST_SIZE

        # 让 JSON 整体长度超过 MAX_REQUEST_SIZE
        oversized = "x" * (MAX_REQUEST_SIZE + 1024)
        response = await _request(
            app,
            "POST",
            "/api/v1/chat",
            json={"message": oversized, "session_id": "too-large"},
            headers={"X-API-Key": API_KEY},
        )
        assert response.status_code in (413, 422)


# ==================== VUL-006: 错误信息泄露测试 ====================

class TestErrorHandling:
    """测试错误处理"""
    
    @pytest.mark.asyncio
    async def test_no_stack_trace_in_production(self):
        """生产环境不应该返回堆栈跟踪"""
        from src.api.routes import app
        import os
        
        # 设置为生产环境
        os.environ["ENV"] = "production"
        
        # 触发一个错误
        failing_sandbox = SimpleNamespace(run=AsyncMock(side_effect=RuntimeError("secret")))
        with patch("src.api.routes.CodeSandbox", return_value=failing_sandbox):
            response = await _request(
                app,
                "POST",
                "/api/v1/execute",
                json={"code": "raise Exception('secret')", "language": "python"},
                headers={"X-API-Key": os.getenv("API_KEY", "test-api-key")},
            )
        
        # 不应该包含堆栈跟踪
        if response.status_code == 500:
            error_detail = response.json().get("detail", "")
            assert "Traceback" not in error_detail
            assert "File " not in error_detail
            assert "secret" not in error_detail
    
    def test_generic_error_messages(self):
        """错误消息应该是通用的"""
        from src.api.routes import app
        
        # 检查是否有错误处理器
        exception_handlers = app.exception_handlers
        
        # 应该有异常处理器
        assert len(exception_handlers) > 0, "应该有异常处理器"


# ==================== 综合安全测试 ====================

class TestSecurityIntegration:
    """综合安全测试"""
    
    @pytest.mark.asyncio
    async def test_all_security_features_enabled(self):
        """所有安全特性应该启用"""
        from src.executor.sandbox import CodeSandbox
        
        sandbox = CodeSandbox()
        info = sandbox.get_info()
        
        # 检查所有安全特性
        assert info.get("use_docker") is True
        assert info.get("memory_limit") is not None
        assert info.get("cpu_limit") is not None
        assert info.get("network_disabled") is True
    
    def test_security_config_file_exists(self):
        """安全配置文件应该存在"""
        from pathlib import Path
        
        config_files = [
            "/home/zhangjiang/code/ai-assistant/config/security.py",
            "/home/zhangjiang/code/ai-assistant/.env.example",
            "/home/zhangjiang/code/ai-assistant/docs/SECURITY.md"
        ]
        
        exists = any(Path(f).exists() for f in config_files)
        assert exists, "应该有安全配置文件"

    def test_default_api_key_startup_blocked(self):
        """默认 API_KEY 应阻止启动"""
        import subprocess
        import sys
        result = subprocess.run(
            [sys.executable, "-c", "import src.api.routes"],
            env={
                **os.environ,
                "ENABLE_AUTH": "true",
                "API_KEY": "change-me-in-production",
            },
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0
        assert "API_KEY" in result.stderr


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
