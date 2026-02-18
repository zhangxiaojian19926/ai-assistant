"""
MCP 协议实现
Model Context Protocol
"""

from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class MCPTool:
    """MCP 工具定义"""
    name: str
    description: str
    input_schema: Dict[str, Any]
    handler: Optional[Callable] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "inputSchema": self.input_schema
        }


@dataclass
class MCPResource:
    """MCP 资源定义"""
    uri: str
    name: str
    description: str = ""
    mime_type: str = "text/plain"
    content: bytes = b""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "uri": self.uri,
            "name": self.name,
            "description": self.description,
            "mimeType": self.mime_type
        }


@dataclass
class MCPPrompt:
    """MCP Prompt 模板"""
    name: str
    description: str
    template: str
    arguments: List[Dict[str, Any]] = field(default_factory=list)
    
    def render(self, **kwargs) -> str:
        """渲染模板"""
        result = self.template
        for key, value in kwargs.items():
            result = result.replace(f"{{{key}}}", str(value))
        return result
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "arguments": self.arguments
        }


class MCPProtocol:
    """
    MCP 协议实现
    
    提供：
    - 工具注册和调用
    - 资源管理
    - Prompt 模板管理
    """
    
    def __init__(self):
        """初始化 MCP 协议"""
        self.tools: Dict[str, MCPTool] = {}
        self.resources: Dict[str, MCPResource] = {}
        self.prompts: Dict[str, MCPPrompt] = {}
        
        self._load_default_prompts()
        
        logger.info("MCP 协议初始化完成")
    
    # ==================== 工具管理 ====================
    
    def register_tool(self, tool: MCPTool) -> None:
        """注册工具"""
        self.tools[tool.name] = tool
        logger.info(f"MCP 工具注册: {tool.name}")
    
    def get_tool(self, name: str) -> Optional[MCPTool]:
        """获取工具"""
        return self.tools.get(name)
    
    def list_tools(self) -> List[Dict[str, Any]]:
        """列出所有工具"""
        return [tool.to_dict() for tool in self.tools.values()]
    
    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        调用工具
        
        Args:
            name: 工具名称
            arguments: 参数
        
        Returns:
            执行结果
        """
        tool = self.get_tool(name)
        
        if not tool:
            return {
                "content": [{"type": "text", "text": f"工具不存在: {name}"}],
                "isError": True
            }
        
        if tool.handler:
            try:
                result = await tool.handler(**arguments)
                return {
                    "content": [{"type": "text", "text": str(result)}],
                    "isError": False
                }
            except Exception as e:
                return {
                    "content": [{"type": "text", "text": str(e)}],
                    "isError": True
                }
        
        return {
            "content": [{"type": "text", "text": "工具未配置处理器"}],
            "isError": True
        }
    
    # ==================== 资源管理 ====================
    
    def register_resource(self, resource: MCPResource) -> None:
        """注册资源"""
        self.resources[resource.uri] = resource
        logger.info(f"MCP 资源注册: {resource.uri}")
    
    def get_resource(self, uri: str) -> Optional[MCPResource]:
        """获取资源"""
        return self.resources.get(uri)
    
    def list_resources(self) -> List[Dict[str, Any]]:
        """列出所有资源"""
        return [res.to_dict() for res in self.resources.values()]
    
    async def read_resource(self, uri: str) -> bytes:
        """读取资源"""
        resource = self.get_resource(uri)
        
        if not resource:
            raise ValueError(f"资源不存在: {uri}")
        
        return resource.content
    
    # ==================== Prompt 管理 ====================
    
    def register_prompt(self, prompt: MCPPrompt) -> None:
        """注册 Prompt"""
        self.prompts[prompt.name] = prompt
        logger.info(f"MCP Prompt 注册: {prompt.name}")
    
    def get_prompt(self, name: str) -> Optional[MCPPrompt]:
        """获取 Prompt"""
        return self.prompts.get(name)
    
    def list_prompts(self) -> List[Dict[str, Any]]:
        """列出所有 Prompt"""
        return [prompt.to_dict() for prompt in self.prompts.values()]
    
    def render_prompt(self, name: str, **kwargs) -> str:
        """渲染 Prompt"""
        prompt = self.get_prompt(name)
        
        if not prompt:
            raise ValueError(f"Prompt 不存在: {name}")
        
        return prompt.render(**kwargs)
    
    def _load_default_prompts(self) -> None:
        """加载默认 Prompt 模板"""
        # 代码生成 Prompt
        self.register_prompt(MCPPrompt(
            name="code_generate",
            description="生成代码",
            template="""请根据以下描述生成 {language} 代码：

描述：{description}

要求：
1. 代码简洁清晰
2. 包含必要注释
3. 遵循 {language} 最佳实践

代码：
""",
            arguments=[
                {"name": "language", "description": "编程语言", "required": True},
                {"name": "description", "description": "功能描述", "required": True}
            ]
        ))
        
        # 问答 Prompt
        self.register_prompt(MCPPrompt(
            name="qa",
            description="回答问题",
            template="""请回答以下问题：

问题：{question}

上下文：
{context}

请给出准确、简洁的回答：
""",
            arguments=[
                {"name": "question", "description": "问题", "required": True},
                {"name": "context", "description": "上下文", "required": False}
            ]
        ))
        
        # 代码解释 Prompt
        self.register_prompt(MCPPrompt(
            name="code_explain",
            description="解释代码",
            template="""请解释以下 {language} 代码：

```{language}
{code}
```

请说明：
1. 代码功能
2. 关键逻辑
3. 潜在问题

解释：
""",
            arguments=[
                {"name": "language", "description": "编程语言", "required": True},
                {"name": "code", "description": "代码", "required": True}
            ]
        ))
    
    # ==================== 协议信息 ====================
    
    def get_info(self) -> Dict[str, Any]:
        """获取协议信息"""
        return {
            "name": "ai-assistant-mcp",
            "version": "1.0.0",
            "tools_count": len(self.tools),
            "resources_count": len(self.resources),
            "prompts_count": len(self.prompts)
        }
    
    def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        处理 MCP 请求
        
        Args:
            request: MCP 请求
        
        Returns:
            MCP 响应
        """
        method = request.get("method")
        params = request.get("params", {})
        
        handlers = {
            "tools/list": self._handle_tools_list,
            "tools/call": self._handle_tools_call,
            "resources/list": self._handle_resources_list,
            "resources/read": self._handle_resources_read,
            "prompts/list": self._handle_prompts_list,
            "prompts/get": self._handle_prompts_get,
        }
        
        handler = handlers.get(method)
        
        if handler:
            return handler(params)
        
        return {
            "error": {
                "code": -32601,
                "message": f"未知方法: {method}"
            }
        }
    
    def _handle_tools_list(self, params: dict) -> dict:
        """处理工具列表请求"""
        return {"tools": self.list_tools()}
    
    def _handle_tools_call(self, params: dict) -> dict:
        """处理工具调用请求"""
        name = params.get("name")
        arguments = params.get("arguments", {})
        
        # 这里需要异步处理，简化返回
        return {
            "content": [{"type": "text", "text": f"调用工具: {name}"}],
            "isError": False
        }
    
    def _handle_resources_list(self, params: dict) -> dict:
        """处理资源列表请求"""
        return {"resources": self.list_resources()}
    
    def _handle_resources_read(self, params: dict) -> dict:
        """处理资源读取请求"""
        uri = params.get("uri")
        resource = self.get_resource(uri)
        
        if resource:
            return {
                "contents": [{
                    "uri": uri,
                    "mimeType": resource.mime_type,
                    "text": resource.content.decode('utf-8', errors='replace')
                }]
            }
        
        return {"error": f"资源不存在: {uri}"}
    
    def _handle_prompts_list(self, params: dict) -> dict:
        """处理 Prompt 列表请求"""
        return {"prompts": self.list_prompts()}
    
    def _handle_prompts_get(self, params: dict) -> dict:
        """处理 Prompt 获取请求"""
        name = params.get("name")
        arguments = params.get("arguments", {})
        
        try:
            rendered = self.render_prompt(name, **arguments)
            return {
                "messages": [{
                    "role": "user",
                    "content": {"type": "text", "text": rendered}
                }]
            }
        except Exception as e:
            return {"error": str(e)}
