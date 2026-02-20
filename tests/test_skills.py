#!/usr/bin/env python3
"""
技能系统测试
"""

import unittest
import asyncio
from unittest.mock import AsyncMock, patch

from src.skills.base import BaseSkill, SkillResult
from src.skills.registry import SkillRegistry


class MockSkill(BaseSkill):
    """测试用模拟技能"""
    
    name = "mock"
    description = "模拟技能"
    parameters = {
        "type": "object",
        "properties": {
            "input": {"type": "string"}
        },
        "required": ["input"]
    }
    
    async def execute(self, **kwargs) -> SkillResult:
        return SkillResult(
            success=True,
            output=f"处理: {kwargs.get('input', '')}"
        )


class TestBaseSkill(unittest.TestCase):
    """技能基类测试"""
    
    def test_skill_info(self):
        """技能信息"""
        skill = MockSkill()
        info = skill.get_info()
        
        self.assertEqual(info["name"], "mock")
        self.assertEqual(info["description"], "模拟技能")
    
    def test_validate_success(self):
        """参数验证成功"""
        skill = MockSkill()
        result = skill.validate(input="test")
        
        self.assertTrue(result)
    
    def test_validate_fail(self):
        """参数验证失败"""
        skill = MockSkill()
        result = skill.validate()  # 缺少必需参数
        
        self.assertFalse(result)
    
    def test_skill_repr(self):
        """技能字符串表示"""
        skill = MockSkill()
        
        self.assertIn("mock", repr(skill))


class TestSkillRegistry(unittest.TestCase):
    """技能注册表测试"""
    
    def setUp(self):
        """测试前准备"""
        self.registry = SkillRegistry()
    
    def test_init(self):
        """初始化"""
        self.assertIsNotNone(self.registry)
    
    def test_register(self):
        """注册技能"""
        skill = MockSkill()
        self.registry.register(skill)
        
        self.assertTrue(self.registry.has("mock"))
    
    def test_unregister(self):
        """注销技能"""
        skill = MockSkill()
        self.registry.register(skill)
        
        result = self.registry.unregister("mock")
        
        self.assertTrue(result)
        self.assertFalse(self.registry.has("mock"))
    
    def test_get(self):
        """获取技能"""
        skill = MockSkill()
        self.registry.register(skill)
        
        found = self.registry.get("mock")
        
        self.assertEqual(found.name, "mock")
    
    def test_list(self):
        """列出技能"""
        skills = self.registry.list()
        
        self.assertIsInstance(skills, list)
    
    def test_call(self):
        """调用技能"""
        async def run():
            skill = MockSkill()
            self.registry.register(skill)
            return await self.registry.call("mock", input="test")
        
        result = asyncio.run(run())
        
        self.assertTrue(result.success)
        self.assertIn("test", result.output)
    
    def test_call_not_found(self):
        """调用不存在的技能"""
        async def run():
            return await self.registry.call("not_exist")
        
        result = asyncio.run(run())
        
        self.assertFalse(result.success)
        self.assertIn("不存在", result.error)


class TestBuiltinSkills(unittest.TestCase):
    """内置技能测试"""
    
    def setUp(self):
        """测试前准备"""
        self.registry = SkillRegistry()
    
    def test_code_generate(self):
        """代码生成技能"""
        skill = self.registry.get("code_generate")
        
        self.assertIsNotNone(skill)
        self.assertEqual(skill.name, "code_generate")
    
    def test_code_generate_execute(self):
        """执行代码生成"""
        async def run():
            return await self.registry.call(
                "code_generate",
                description="计算器",
                language="python"
            )
        
        result = asyncio.run(run())
        
        self.assertTrue(result.success)
        self.assertIn("计算器", result.output)
    
    def test_qa_skill(self):
        """问答技能"""
        skill = self.registry.get("qa")
        
        self.assertIsNotNone(skill)
    
    def test_qa_execute(self):
        """执行问答"""
        async def run():
            return await self.registry.call(
                "qa",
                question="什么是 Python？"
            )
        
        result = asyncio.run(run())
        
        self.assertTrue(result.success)
        self.assertIn("Python", result.output)
    
    def test_web_search(self):
        """网页搜索技能"""
        skill = self.registry.get("web_search")
        
        self.assertIsNotNone(skill)
    
    def test_web_search_execute(self):
        """执行搜索"""
        async def run():
            return await self.registry.call(
                "web_search",
                query="Python 教程"
            )
        
        result = asyncio.run(run())
        
        self.assertTrue(result.success)
        self.assertIn("Python", result.output)

    def test_code_execute_uses_sandbox(self):
        """code_execute 必须通过 CodeSandbox 执行"""
        async def run():
            with patch("src.skills.builtin.code_execute.CodeSandbox") as mock_sandbox_cls:
                mock_sandbox = mock_sandbox_cls.return_value
                mock_sandbox.run = AsyncMock(return_value=type("R", (), {
                    "success": True,
                    "output": "2",
                    "error": "",
                    "exit_code": 0,
                    "duration": 0.01
                })())

                result = await self.registry.call("code_execute", code="print(1+1)")
                return result, mock_sandbox_cls

        result, mock_sandbox_cls = asyncio.run(run())
        self.assertTrue(result.success)
        mock_sandbox_cls.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
