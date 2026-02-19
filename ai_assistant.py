"""
AI Assistant Python SDK

企业级 AI 自动化助手 Python 客户端

使用示例:
    from ai_assistant import AIAssistantClient
    
    client = AIAssistantClient(
        base_url="http://localhost:8000",
        api_key="your-api-key"
    )
    
    # 对话
    result = client.chat("你好")
    print(result["response"])
    
    # 执行代码
    result = client.execute("print(1 + 1)")
    print(result["output"])
"""

import requests
import os
from typing import Optional, Dict, Any, List


class AIAssistantError(Exception):
    """AI Assistant 错误基类"""
    pass


class AuthenticationError(AIAssistantError):
    """认证错误"""
    pass


class ExecutionError(AIAssistantError):
    """执行错误"""
    pass


class AIAssistantClient:
    """
    AI Assistant 客户端
    
    Args:
        base_url: API 基础 URL，默认 http://localhost:8000
        api_key: API 认证密钥，如果不提供则从环境变量 API_KEY 读取
        timeout: 请求超时时间（秒），默认 30
    
    Example:
        >>> client = AIAssistantClient(api_key="your-key")
        >>> result = client.chat("你好")
        >>> print(result["response"])
    """
    
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        api_key: Optional[str] = None,
        timeout: int = 30
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key or os.getenv("API_KEY")
        self.timeout = timeout
        
        if not self.api_key:
            raise ValueError(
                "API Key 未设置。请通过 api_key 参数或环境变量 API_KEY 设置"
            )
        
        self.headers = {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json"
        }
        
        self._session = requests.Session()
        self._session.headers.update(self.headers)
    
    def _request(
        self,
        method: str,
        endpoint: str,
        **kwargs
    ) -> Dict[str, Any]:
        """发送请求"""
        url = f"{self.base_url}{endpoint}"
        
        try:
            response = self._session.request(
                method,
                url,
                timeout=self.timeout,
                **kwargs
            )
            
            # 检查认证错误
            if response.status_code == 401:
                raise AuthenticationError(
                    f"认证失败: {response.json().get('detail', 'Unknown error')}"
                )
            
            # 检查其他错误
            response.raise_for_status()
            
            return response.json()
        
        except requests.exceptions.RequestException as e:
            raise AIAssistantError(f"请求失败: {e}")
    
    def health(self) -> Dict[str, Any]:
        """
        健康检查（无需认证）
        
        Returns:
            {
                "status": "healthy",
                "version": "0.3.0",
                "components": {"agent": false, "skills": false, "mcp": false}
            }
        """
        return self._request("GET", "/health")
    
    def security_status(self) -> Dict[str, Any]:
        """
        获取安全状态（无需认证）
        
        Returns:
            {
                "auth_enabled": true,
                "docker_enabled": true,
                "https_enabled": false,
                "memory_limit_mb": 256,
                ...
            }
        """
        return self._request("GET", "/security")
    
    def chat(
        self,
        message: str,
        session_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        对话接口
        
        Args:
            message: 用户消息
            session_id: 会话 ID（可选）
        
        Returns:
            {
                "response": "回复内容",
                "session_id": "会话ID",
                "intent": null
            }
        
        Example:
            >>> result = client.chat("你好", session_id="session-001")
            >>> print(result["response"])
        """
        data = {"message": message}
        if session_id:
            data["session_id"] = session_id
        
        return self._request("POST", "/api/v1/chat", json=data)
    
    def execute(
        self,
        code: str,
        language: str = "python",
        timeout: int = 30
    ) -> Dict[str, Any]:
        """
        执行代码
        
        Args:
            code: 要执行的代码
            language: 编程语言，默认 python
            timeout: 执行超时（秒），默认 30
        
        Returns:
            {
                "success": true,
                "output": "输出内容",
                "error": "",
                "execution_time": 0.123
            }
        
        Example:
            >>> result = client.execute("print(sum(range(1, 101)))")
            >>> print(result["output"])  # 5050
        
        Raises:
            ExecutionError: 代码执行失败
        """
        data = {
            "code": code,
            "language": language,
            "timeout": timeout
        }
        
        result = self._request("POST", "/api/v1/execute", json=data)
        
        if not result.get("success"):
            raise ExecutionError(
                f"代码执行失败: {result.get('error', 'Unknown error')}"
            )
        
        return result
    
    def list_skills(self) -> List[Dict[str, Any]]:
        """
        获取技能列表
        
        Returns:
            [
                {"name": "code_execute", "description": "执行代码", "parameters": {}},
                {"name": "code_generate", "description": "生成代码", "parameters": {}}
            ]
        """
        return self._request("GET", "/api/v1/skills")
    
    def call_skill(
        self,
        name: str,
        arguments: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        调用技能
        
        Args:
            name: 技能名称
            arguments: 技能参数
        
        Returns:
            {
                "success": true,
                "result": {"output": "...", "data": {}},
                "error": null
            }
        
        Example:
            >>> result = client.call_skill(
            ...     "code_execute",
            ...     {"code": "print(1 + 1)", "language": "python"}
            ... )
        """
        data = {
            "name": name,
            "arguments": arguments or {}
        }
        
        return self._request("POST", "/api/v1/skills/call", json=data)
    
    def list_mcp_tools(self) -> List[Dict[str, Any]]:
        """列出 MCP 工具"""
        return self._request("GET", "/api/v1/mcp/tools")
    
    def list_mcp_resources(self) -> List[Dict[str, Any]]:
        """列出 MCP 资源"""
        return self._request("GET", "/api/v1/mcp/resources")
    
    def list_mcp_prompts(self) -> List[Dict[str, Any]]:
        """列出 MCP Prompt 模板"""
        return self._request("GET", "/api/v1/mcp/prompts")
    
    def warmup(self) -> Dict[str, Any]:
        """
        预热 API（加载所有模块）
        
        Returns:
            {"status": "warmed up", "duration": 1.23}
        """
        return self._request("POST", "/api/v1/warmup")
    
    def close(self):
        """关闭客户端"""
        self._session.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# 便捷函数
def create_client(
    base_url: str = "http://localhost:8000",
    api_key: Optional[str] = None
) -> AIAssistantClient:
    """
    创建 AI Assistant 客户端
    
    Args:
        base_url: API 基础 URL
        api_key: API 认证密钥
    
    Returns:
        AIAssistantClient 实例
    
    Example:
        >>> client = create_client(api_key="your-key")
        >>> result = client.chat("你好")
    """
    return AIAssistantClient(base_url=base_url, api_key=api_key)


# 使用示例
if __name__ == "__main__":
    # 从环境变量读取 API Key
    import os
    
    api_key = os.getenv("API_KEY", "your-api-key")
    
    # 创建客户端
    with AIAssistantClient(api_key=api_key) as client:
        # 健康检查
        print("Health:", client.health())
        
        # 安全状态
        print("Security:", client.security_status())
        
        # 对话
        result = client.chat("你好，请介绍一下你自己")
        print("Response:", result["response"])
        
        # 执行代码
        result = client.execute("print(sum(range(1, 101)))")
        print("Output:", result["output"])
        print("Execution Time:", result["execution_time"])
        
        # 获取技能列表
        skills = client.list_skills()
        print("Skills:", [s["name"] for s in skills])
        
        # 调用技能
        result = client.call_skill(
            "code_execute",
            {"code": "print('Hello from skill!')", "language": "python"}
        )
        print("Skill Result:", result)
