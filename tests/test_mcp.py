#!/usr/bin/env python3
"""
MCP 协议测试
"""

import unittest
import sys
import asyncio
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.mcp.protocol import (
    MCPProtocol, MCPTool, MCPResource, MCPPrompt
)


class TestMCPTool(unittest.TestCase):
    """MCP 工具测试"""
    
    def test_tool_creation(self):
        """创建工具"""
        tool = MCPTool(
            name="test",
            description="测试工具",
            input_schema={"type": "object"}
        )
        
        self.assertEqual(tool.name, "test")
        self.assertEqual(tool.description, "测试工具")
    
    def test_tool_to_dict(self):
        """工具转字典"""
        tool = MCPTool(
            name="test",
            description="测试",
            input_schema={"type": "object"}
        )
        
        data = tool.to_dict()
        
        self.assertIn("name", data)
        self.assertIn("description", data)
        self.assertIn("inputSchema", data)


class TestMCPResource(unittest.TestCase):
    """MCP 资源测试"""
    
    def test_resource_creation(self):
        """创建资源"""
        resource = MCPResource(
            uri="file:///test.txt",
            name="测试文件",
            content=b"hello"
        )
        
        self.assertEqual(resource.uri, "file:///test.txt")
        self.assertEqual(resource.name, "测试文件")
    
    def test_resource_to_dict(self):
        """资源转字典"""
        resource = MCPResource(
            uri="file:///test.txt",
            name="测试"
        )
        
        data = resource.to_dict()
        
        self.assertIn("uri", data)
        self.assertIn("name", data)


class TestMCPPrompt(unittest.TestCase):
    """MCP Prompt 测试"""
    
    def test_prompt_creation(self):
        """创建 Prompt"""
        prompt = MCPPrompt(
            name="test",
            description="测试",
            template="Hello {name}!"
        )
        
        self.assertEqual(prompt.name, "test")
    
    def test_prompt_render(self):
        """渲染 Prompt"""
        prompt = MCPPrompt(
            name="test",
            description="测试",
            template="Hello {name}!"
        )
        
        result = prompt.render(name="World")
        
        self.assertEqual(result, "Hello World!")
    
    def test_prompt_to_dict(self):
        """Prompt 转字典"""
        prompt = MCPPrompt(
            name="test",
            description="测试",
            template="test"
        )
        
        data = prompt.to_dict()
        
        self.assertIn("name", data)
        self.assertIn("description", data)


class TestMCPProtocol(unittest.TestCase):
    """MCP 协议测试"""
    
    def setUp(self):
        """测试前准备"""
        self.mcp = MCPProtocol()
    
    def test_init(self):
        """初始化"""
        self.assertIsNotNone(self.mcp)
        info = self.mcp.get_info()
        
        self.assertEqual(info["name"], "ai-assistant-mcp")
    
    # ========== 工具测试 ==========
    
    def test_register_tool(self):
        """注册工具"""
        tool = MCPTool(
            name="test_tool",
            description="测试",
            input_schema={}
        )
        
        self.mcp.register_tool(tool)
        
        self.assertIsNotNone(self.mcp.get_tool("test_tool"))
    
    def test_list_tools(self):
        """列出工具"""
        tool = MCPTool(name="t1", description="", input_schema={})
        self.mcp.register_tool(tool)
        
        tools = self.mcp.list_tools()
        
        self.assertGreater(len(tools), 0)
    
    def test_call_tool(self):
        """调用工具"""
        async def handler(x):
            return x * 2
        
        tool = MCPTool(
            name="double",
            description="加倍",
            input_schema={},
            handler=handler
        )
        
        self.mcp.register_tool(tool)
        
        result = asyncio.run(self.mcp.call_tool("double", {"x": 5}))
        
        self.assertFalse(result["isError"])
    
    def test_call_tool_not_found(self):
        """调用不存在的工具"""
        result = asyncio.run(self.mcp.call_tool("not_exist", {}))
        
        self.assertTrue(result["isError"])
    
    # ========== 资源测试 ==========
    
    def test_register_resource(self):
        """注册资源"""
        resource = MCPResource(
            uri="file:///test.txt",
            name="测试",
            content=b"hello"
        )
        
        self.mcp.register_resource(resource)
        
        self.assertIsNotNone(self.mcp.get_resource("file:///test.txt"))
    
    def test_read_resource(self):
        """读取资源"""
        resource = MCPResource(
            uri="file:///test.txt",
            name="测试",
            content=b"hello world"
        )
        
        self.mcp.register_resource(resource)
        
        content = asyncio.run(self.mcp.read_resource("file:///test.txt"))
        
        self.assertEqual(content, b"hello world")
    
    def test_list_resources(self):
        """列出资源"""
        resource = MCPResource(uri="file:///t.txt", name="t")
        self.mcp.register_resource(resource)
        
        resources = self.mcp.list_resources()
        
        self.assertGreater(len(resources), 0)
    
    # ========== Prompt 测试 ==========
    
    def test_register_prompt(self):
        """注册 Prompt"""
        prompt = MCPPrompt(
            name="custom",
            description="自定义",
            template="test"
        )
        
        self.mcp.register_prompt(prompt)
        
        self.assertIsNotNone(self.mcp.get_prompt("custom"))
    
    def test_render_prompt(self):
        """渲染 Prompt"""
        # 使用默认 Prompt
        result = self.mcp.render_prompt(
            "code_generate",
            language="python",
            description="计算器"
        )
        
        self.assertIn("python", result)
        self.assertIn("计算器", result)
    
    def test_list_prompts(self):
        """列出 Prompt"""
        prompts = self.mcp.list_prompts()
        
        # 有默认 Prompt
        self.assertGreater(len(prompts), 0)
    
    def test_default_prompts(self):
        """默认 Prompt"""
        self.assertIsNotNone(self.mcp.get_prompt("code_generate"))
        self.assertIsNotNone(self.mcp.get_prompt("qa"))
        self.assertIsNotNone(self.mcp.get_prompt("code_explain"))
    
    # ========== 请求处理测试 ==========
    
    def test_handle_tools_list(self):
        """处理工具列表请求"""
        request = {"method": "tools/list", "params": {}}
        
        response = self.mcp.handle_request(request)
        
        self.assertIn("tools", response)
    
    def test_handle_resources_list(self):
        """处理资源列表请求"""
        request = {"method": "resources/list", "params": {}}
        
        response = self.mcp.handle_request(request)
        
        self.assertIn("resources", response)
    
    def test_handle_prompts_list(self):
        """处理 Prompt 列表请求"""
        request = {"method": "prompts/list", "params": {}}
        
        response = self.mcp.handle_request(request)
        
        self.assertIn("prompts", response)
    
    def test_handle_unknown_method(self):
        """处理未知方法"""
        request = {"method": "unknown", "params": {}}
        
        response = self.mcp.handle_request(request)
        
        self.assertIn("error", response)


if __name__ == "__main__":
    unittest.main(verbosity=2)
