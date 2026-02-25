import importlib
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from types import SimpleNamespace


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_production_compose_no_docker_socket_mount():
    compose_file = PROJECT_ROOT / "docker-compose.yml"
    content = compose_file.read_text(encoding="utf-8")

    assert "/var/run/docker.sock:/var/run/docker.sock" not in content


@pytest.mark.asyncio
async def test_docker_sandbox_no_host_socket_fallback():
    from src.executor.sandbox import CodeSandbox

    sandbox = CodeSandbox(use_docker=True)
    fake_proc = SimpleNamespace(
        returncode=1,
        communicate=AsyncMock(
            return_value=(
                b"",
                b"permission denied while trying to connect to the docker API at unix:///var/run/docker.sock\\n",
            )
        ),
    )

    with patch.object(sandbox, "_run_in_subprocess", new=AsyncMock()) as subproc_mock, patch(
        "src.executor.sandbox.asyncio.create_subprocess_exec",
        new=AsyncMock(return_value=fake_proc),
    ):
        result = await sandbox._run_in_docker("print('ok')", "python")

    assert result.success is False
    assert "Docker" in result.error
    subproc_mock.assert_not_called()


def test_security_config_disallows_host_docker(monkeypatch):
    monkeypatch.setenv("ENABLE_AUTH", "false")
    monkeypatch.setenv("ENV", "production")
    monkeypatch.setenv("ALLOW_HOST_DOCKER_SOCKET", "true")

    import config.security as security

    security = importlib.reload(security)

    assert hasattr(security, "ALLOW_HOST_DOCKER_SOCKET")
    assert security.ALLOW_HOST_DOCKER_SOCKET is True

    with pytest.raises(RuntimeError, match="host docker|Docker|socket"):
        security.validate_security_startup()

    monkeypatch.setenv("ALLOW_HOST_DOCKER_SOCKET", "false")
    security = importlib.reload(security)
    assert security.ALLOW_HOST_DOCKER_SOCKET is False
