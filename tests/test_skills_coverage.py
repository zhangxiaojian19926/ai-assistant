"""技能注册表覆盖率测试"""

import pytest
from unittest.mock import Mock, patch, AsyncMock

from src.skills.base import BaseSkill, SkillResult
from src.skills.registry import SkillRegistry


class MockTestSkill(BaseSkill):
    """测试用模拟技能"""
    
    name = "mock_test"
    description = "模拟测试技能"
    parameters = {
        "type": "object",
        "properties": {
            "input": {"type": "string"},
        },
    }
    
    async def execute(self, **kwargs):
        return SkillResult(
            success=True,
            output=f"处理了: {kwargs.get('input', '')}",
        )


class TestSkillResultCoverage:
    """技能结果覆盖测试"""

    def test_skill_result_success(self):
        """测试成功结果"""
        result = SkillResult(
            success=True,
            output="执行成功",
        )
        assert result.success is True
        assert result.output == "执行成功"

    def test_skill_result_with_error(self):
        """测试带错误的结果"""
        result = SkillResult(
            success=False,
            error="执行失败",
        )
        assert result.success is False
        assert result.error == "执行失败"

    def test_skill_result_with_data(self):
        """测试带数据的结果"""
        result = SkillResult(
            success=True,
            output="完成",
            data={"key": "value"},
        )
        assert result.data == {"key": "value"}


class TestSkillRegistryCoverage:
    """技能注册表覆盖测试"""

    def test_registry_init(self):
        """测试注册表初始化"""
        registry = SkillRegistry()
        assert registry is not None
        assert hasattr(registry, 'skills')

    def test_register_skill(self):
        """测试注册技能"""
        registry = SkillRegistry()
        skill = MockTestSkill()
        registry.register(skill)
        assert "mock_test" in registry.skills

    def test_get_skill(self):
        """测试获取技能"""
        registry = SkillRegistry()
        skill = MockTestSkill()
        registry.register(skill)
        result = registry.get("mock_test")
        assert result == skill

    def test_get_nonexistent_skill(self):
        """测试获取不存在的技能"""
        registry = SkillRegistry()
        result = registry.get("nonexistent")
        assert result is None

    def test_list_skills(self):
        """测试列出技能"""
        registry = SkillRegistry()
        skill = MockTestSkill()
        registry.register(skill)
        skills = registry.list()
        assert any(item["name"] == "mock_test" for item in skills)

    def test_list_skills_empty(self):
        """测试列出空技能列表"""
        registry = SkillRegistry()
        skills = registry.list()
        assert isinstance(skills, list)

    @pytest.mark.asyncio
    async def test_call_skill(self):
        """测试调用技能"""
        registry = SkillRegistry()
        skill = MockTestSkill()
        registry.register(skill)
        result = await registry.call("mock_test", input="test")
        assert result.success is True

    @pytest.mark.asyncio
    async def test_call_nonexistent_skill(self):
        """测试调用不存在的技能"""
        registry = SkillRegistry()
        result = await registry.call("nonexistent")
        assert result.success is False
        assert "技能不存在" in (result.error or "")

    def test_unregister_and_has_boundary(self):
        """测试注销不存在技能边界"""
        registry = SkillRegistry()
        assert registry.has("mock_test") is False
        assert registry.unregister("mock_test") is False


class TestBaseSkillCoverage:
    """技能基类覆盖测试"""

    def test_skill_name(self):
        """测试技能名称"""
        skill = MockTestSkill()
        assert skill.name == "mock_test"

    def test_skill_description(self):
        """测试技能描述"""
        skill = MockTestSkill()
        assert skill.description == "模拟测试技能"

    def test_skill_parameters(self):
        """测试技能参数"""
        skill = MockTestSkill()
        assert "properties" in skill.parameters
        assert "input" in skill.parameters["properties"]

    def test_skill_to_dict(self):
        """测试技能序列化"""
        skill = MockTestSkill()
        if hasattr(skill, 'to_dict'):
            result = skill.to_dict()
            assert isinstance(result, dict)

    @pytest.mark.asyncio
    async def test_skill_execute(self):
        """测试技能执行"""
        skill = MockTestSkill()
        result = await skill.execute(input="hello")
        assert result.success is True
        assert "hello" in result.output
