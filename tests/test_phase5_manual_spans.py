import asyncio
from unittest.mock import AsyncMock, patch

from src.agent.core import Agent
from src.executor.sandbox import CodeSandbox, ExecutionResult
from src.mcp.protocol import MCPProtocol, MCPResource, MCPTool
from src.skills.base import BaseSkill, SkillResult
from src.skills.registry import SkillRegistry


def _status_name(status):
    if status is None:
        return None
    code = getattr(status, "status_code", getattr(status, "code", None))
    if code is None:
        return str(status)
    return getattr(code, "name", str(code))


class FakeSpan:
    def __init__(self, name):
        self.name = name
        self.attributes = {}
        self.status = None
        self.exceptions = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def set_attribute(self, key, value):
        self.attributes[key] = value

    def set_status(self, status):
        self.status = status

    def record_exception(self, exc):
        self.exceptions.append(exc)


class FakeTracer:
    def __init__(self):
        self.spans = []

    def start_as_current_span(self, name, **_kwargs):
        span = FakeSpan(name)
        self.spans.append(span)
        return span


class HangingSkill(BaseSkill):
    name = "hanging"
    description = "hang"
    parameters = {"type": "object", "properties": {}}

    async def execute(self, **kwargs) -> SkillResult:
        await asyncio.sleep(10)
        return SkillResult(success=True, output="never")


def test_agent_process_creates_manual_span():
    tracer = FakeTracer()
    agent = Agent("phase5-agent")

    async def run():
        with patch("src.agent.core._TRACER", tracer):
            return await agent.process("你好", session_id="s-phase5")

    result = asyncio.run(run())
    assert "你好" in result
    assert tracer.spans
    span = tracer.spans[0]
    assert span.name == "agent.process"
    assert span.attributes["agent.id"] == "phase5-agent"
    assert span.attributes["session.id"] == "s-phase5"
    assert span.attributes["agent.success"] is True
    assert _status_name(span.status) == "OK"


def test_skill_registry_call_maps_timeout_to_error_span():
    tracer = FakeTracer()
    registry = SkillRegistry()
    registry.register(HangingSkill())

    async def fake_wait_for(*_args, **_kwargs):
        raise asyncio.TimeoutError()

    async def run():
        with patch("src.skills.registry._TRACER", tracer), patch(
            "src.skills.registry.asyncio.wait_for", new=AsyncMock(side_effect=fake_wait_for)
        ):
            return await registry.call("hanging")

    result = asyncio.run(run())
    assert result.success is False
    span = tracer.spans[0]
    assert span.name == "skill.call"
    assert span.attributes["skill.name"] == "hanging"
    assert span.attributes["skill.error_code"] == "SKILL_TIMEOUT"
    assert _status_name(span.status) == "ERROR"
    assert span.exceptions


def test_sandbox_run_creates_span_and_marks_failure():
    tracer = FakeTracer()
    sandbox = CodeSandbox(timeout=3, use_docker=True)
    failed = ExecutionResult(
        success=False,
        output="",
        error="boom",
        exit_code=1,
        duration=0.02,
    )

    async def run():
        with patch("src.executor.sandbox._TRACER", tracer), patch.object(
            sandbox, "execute", new=AsyncMock(return_value=failed)
        ):
            return await sandbox.run("print(1)", language="python")

    result = asyncio.run(run())
    assert result.success is False
    span = tracer.spans[0]
    assert span.name == "sandbox.run"
    assert span.attributes["sandbox.language"] == "python"
    assert span.attributes["sandbox.success"] is False
    assert _status_name(span.status) == "ERROR"


def test_mcp_protocol_methods_create_spans_and_map_errors():
    tracer = FakeTracer()
    mcp = MCPProtocol()
    mcp.register_resource(MCPResource(uri="file:///ok.txt", name="ok", content=b"ok"))

    async def tool_handler(x):
        return x + 1

    mcp.register_tool(MCPTool(name="inc", description="", input_schema={}, handler=tool_handler))

    with patch("src.mcp.protocol._TRACER", tracer):
        tool_result = asyncio.run(mcp.call_tool("inc", {"x": 1}))
        assert tool_result["isError"] is False

        req_result = mcp.handle_request({"method": "unknown", "params": {}})
        assert "error" in req_result

        with patch("src.mcp.protocol.MCPProtocol.get_prompt", return_value=None):
            try:
                mcp.render_prompt("missing")
            except ValueError:
                pass
            else:  # pragma: no cover
                raise AssertionError("expected ValueError")

        try:
            asyncio.run(mcp.read_resource("file:///missing.txt"))
        except ValueError:
            pass
        else:  # pragma: no cover
            raise AssertionError("expected ValueError")

    names = [s.name for s in tracer.spans]
    assert "mcp.call_tool" in names
    assert "mcp.handle_request" in names
    assert "mcp.render_prompt" in names
    assert "mcp.read_resource" in names

    span_by_name = {s.name: s for s in tracer.spans}
    assert _status_name(span_by_name["mcp.call_tool"].status) == "OK"
    assert _status_name(span_by_name["mcp.handle_request"].status) == "ERROR"
    assert _status_name(span_by_name["mcp.render_prompt"].status) == "ERROR"
    assert _status_name(span_by_name["mcp.read_resource"].status) == "ERROR"
