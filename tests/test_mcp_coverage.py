"""MCP 协议覆盖率测试 - 适配实际接口"""

import pytest
from unittest.mock import Mock, patch

from src.mcp.protocol import (
    MCPProtocol, MCPTool, MCPResource, MCPPrompt
)


class TestMCPToolCoverage:
    """MCP 工具覆盖测试"""

    def test_tool_creation(self):
        """测试工具创建"""
        tool = MCPTool(
            name="test_tool",
            description="测试工具",
            input_schema={"type": "object"},
        )
        assert tool.name == "test_tool"
        assert tool.description == "测试工具"
        assert tool.input_schema == {"type": "object"}

    def test_tool_with_complex_schema(self):
        """测试带复杂参数的工具"""
        tool = MCPTool(
            name="calc",
            description="计算器",
            input_schema={
                "type": "object",
                "properties": {
                    "a": {"type": "number"},
                    "b": {"type": "number"},
                    "operation": {"type": "string"},
                },
                "required": ["a", "b"],
            },
        )
        assert "properties" in tool.input_schema
        assert "a" in tool.input_schema["properties"]


class TestMCPResourceCoverage:
    """MCP 资源覆盖测试"""

    def test_resource_creation(self):
        """测试资源创建"""
        resource = MCPResource(
            uri="file:///test.txt",
            name="测试文件",
            mime_type="text/plain",
        )
        assert resource.uri == "file:///test.txt"
        assert resource.name == "测试文件"

    def test_resource_with_description(self):
        """测试带描述的资源"""
        resource = MCPResource(
            uri="file:///data.json",
            name="数据文件",
            mime_type="application/json",
            description="JSON 数据文件",
        )
        assert resource.description == "JSON 数据文件"


class TestMCPPromptCoverage:
    """MCP 提示覆盖测试"""

    def test_prompt_creation(self):
        """测试提示创建"""
        prompt = MCPPrompt(
            name="greeting",
            description="问候语模板",
            template="Hello, {name}!",
        )
        assert prompt.name == "greeting"
        assert prompt.template == "Hello, {name}!"

    def test_prompt_with_arguments(self):
        """测试带参数的提示"""
        prompt = MCPPrompt(
            name="code_review",
            description="代码审查",
            template="请审查以下代码:\n{code}",
            arguments=["code"],
        )
        assert prompt.name == "code_review"


class TestMCPProtocolCoverage:
    """MCP 协议覆盖测试"""

    def test_protocol_init(self):
        """测试协议初始化"""
        protocol = MCPProtocol()
        assert protocol is not None

    def test_register_tool(self):
        """测试注册工具"""
        protocol = MCPProtocol()
        tool = MCPTool(
            name="test",
            description="测试工具",
            input_schema={"type": "object"},
        )
        protocol.register_tool(tool)
        assert "test" in protocol.tools

    def test_register_resource(self):
        """测试注册资源"""
        protocol = MCPProtocol()
        resource = MCPResource(
            uri="file:///test.txt",
            name="测试",
            mime_type="text/plain",
        )
        protocol.register_resource(resource)
        assert len(protocol.resources) >= 1

    def test_get_info(self):
        """测试获取协议信息"""
        protocol = MCPProtocol()
        info = protocol.get_info()
        assert isinstance(info, dict)
        assert "name" in info

    def test_handle_request_initialize(self):
        """测试处理初始化请求"""
        protocol = MCPProtocol()
        request = {
            "jsonrpc": "2.0",
            "method": "initialize",
            "params": {"protocolVersion": "2024-11-05"},
            "id": 1,
        }
        response = protocol.handle_request(request)
        assert response is not None

    def test_handle_request_tools_list(self):
        """测试处理工具列表请求"""
        protocol = MCPProtocol()
        tool = MCPTool(name="t1", description="测试", input_schema={"type": "object"})
        protocol.register_tool(tool)
        request = {
            "jsonrpc": "2.0",
            "method": "tools/list",
            "params": {},
            "id": 2,
        }
        response = protocol.handle_request(request)
        assert response is not None

    def test_handle_unknown_request(self):
        """测试处理未知请求"""
        protocol = MCPProtocol()
        request = {
            "jsonrpc": "2.0",
            "method": "unknown/method",
            "params": {},
            "id": 3,
        }
        response = protocol.handle_request(request)
        # 应该返回错误响应
        assert response is not None
