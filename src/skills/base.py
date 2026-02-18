"""
技能基类
所有技能的抽象基类
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field
import logging

logger = logging.getLogger(__name__)


class SkillResult(BaseModel):
    """技能执行结果"""
    success: bool = True
    output: str = ""
    error: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)


class BaseSkill(ABC):
    """
    技能基类
    
    所有技能必须继承此类并实现 execute 方法
    """
    
    name: str = "base"
    description: str = "基础技能"
    parameters: Dict[str, Any] = {}
    version: str = "1.0.0"
    
    def __init__(self):
        self.logger = logging.getLogger(f"skill.{self.name}")
    
    @abstractmethod
    async def execute(self, **kwargs) -> SkillResult:
        """
        执行技能
        
        Args:
            **kwargs: 参数
        
        Returns:
            执行结果
        """
        pass
    
    def validate(self, **kwargs) -> bool:
        """
        验证参数
        
        Args:
            **kwargs: 参数
        
        Returns:
            是否有效
        """
        if not self.parameters:
            return True
        
        # 检查必需参数
        required = self.parameters.get("required", [])
        properties = self.parameters.get("properties", {})
        
        for param in required:
            if param not in kwargs:
                self.logger.warning(f"缺少必需参数: {param}")
                return False
        
        # 检查参数类型
        for key, value in kwargs.items():
            if key in properties:
                expected_type = properties[key].get("type")
                if expected_type and not self._check_type(value, expected_type):
                    self.logger.warning(f"参数类型错误: {key}")
                    return False
        
        return True
    
    def _check_type(self, value: Any, expected_type: str) -> bool:
        """检查类型"""
        type_map = {
            "string": str,
            "integer": int,
            "number": (int, float),
            "boolean": bool,
            "array": list,
            "object": dict
        }
        
        expected = type_map.get(expected_type)
        if expected:
            return isinstance(value, expected)
        
        return True
    
    def get_info(self) -> Dict[str, Any]:
        """获取技能信息"""
        return {
            "name": self.name,
            "description": self.description,
            "parameters": self.parameters,
            "version": self.version
        }
    
    def __repr__(self) -> str:
        return f"<Skill: {self.name}>"
