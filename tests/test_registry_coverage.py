import asyncio
from pathlib import Path

import pytest

import src.skills.registry as registry_mod
from src.skills.base import BaseSkill, SkillResult


class EchoSkill(BaseSkill):
    name = "echo_cov"
    parameters = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}

    async def execute(self, **kwargs) -> SkillResult:
        return SkillResult(success=True, output=kwargs["text"])


class ErrorSkill(BaseSkill):
    name = "err_cov"

    async def execute(self, **kwargs) -> SkillResult:
        raise RuntimeError("execute failed")


def _registry_without_builtins(monkeypatch):
    monkeypatch.setattr(registry_mod.SkillRegistry, "_load_builtin_skills", lambda self: None)
    return registry_mod.SkillRegistry()


@pytest.mark.asyncio
async def test_registry_call_validation_failure(monkeypatch):
    registry = _registry_without_builtins(monkeypatch)
    registry.register(EchoSkill())

    result = await registry.call("echo_cov")
    assert result.success is False
    assert "参数验证失败" in result.error


@pytest.mark.asyncio
async def test_registry_call_timeout(monkeypatch):
    registry = _registry_without_builtins(monkeypatch)
    registry.register(EchoSkill())

    async def fake_wait_for(awaitable, timeout):
        raise asyncio.TimeoutError()

    monkeypatch.setattr(registry_mod.asyncio, "wait_for", fake_wait_for)

    result = await registry.call("echo_cov", text="x")
    assert result.success is False
    assert "超时" in result.error
    assert result.data["error_code"] == registry_mod.ErrorCode.SKILL_TIMEOUT.value


@pytest.mark.asyncio
async def test_registry_call_execute_exception(monkeypatch):
    registry = _registry_without_builtins(monkeypatch)
    registry.register(ErrorSkill())

    result = await registry.call("err_cov")
    assert result.success is False
    assert "execute failed" in result.error


def test_load_from_directory_missing_and_disabled(monkeypatch, tmp_path):
    registry = _registry_without_builtins(monkeypatch)

    monkeypatch.setattr(registry_mod, "ALLOWED_SKILL_MODULES", set())
    assert registry.load_from_directory(str(tmp_path)) == 0

    assert registry.load_from_directory(str(tmp_path / "not_exists")) == 0


def test_load_from_directory_whitelist_and_error(monkeypatch, tmp_path):
    registry = _registry_without_builtins(monkeypatch)

    ok_file = tmp_path / "demo_skill.py"
    ok_file.write_text(
        "from src.skills.base import BaseSkill, SkillResult\n"
        "class DemoSkill(BaseSkill):\n"
        "    name='demo_skill_name'\n"
        "    async def execute(self, **kwargs):\n"
        "        return SkillResult(success=True, output='ok')\n",
        encoding="utf-8",
    )
    bad_file = tmp_path / "bad_mod.py"
    bad_file.write_text("this is not valid python", encoding="utf-8")
    (tmp_path / "_ignored.py").write_text("x=1", encoding="utf-8")

    monkeypatch.setattr(registry_mod, "ALLOWED_SKILL_MODULES", {"demo_skill", "bad_mod"})
    loaded = registry.load_from_directory(str(tmp_path))

    assert loaded == 1
    assert registry.has("demo_skill_name")


def test_registry_unregister_missing_and_stats(monkeypatch):
    registry = _registry_without_builtins(monkeypatch)
    assert registry.unregister("missing") is False

    registry.register(EchoSkill())
    stats = registry.get_stats()
    assert stats["total_skills"] == 1
    assert "echo_cov" in stats["skill_names"]
