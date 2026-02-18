"""
代码生成器测试
"""

import pytest
from src.generator.ai_generator import CodeGenerator, GeneratedCode


class TestGeneratedCode:
    """生成代码结果测试"""
    
    def test_create_success(self):
        """测试成功结果"""
        result = GeneratedCode(
            code="print('hello')",
            language="python",
            description="测试",
            success=True
        )
        assert result.success == True
        assert result.code == "print('hello')"
    
    def test_create_failure(self):
        """测试失败结果"""
        result = GeneratedCode(
            code="",
            language="python",
            description="测试",
            success=False,
            error="生成失败"
        )
        assert result.success == False
        assert result.error == "生成失败"


class TestCodeGenerator:
    """代码生成器测试"""
    
    @pytest.fixture
    def generator(self):
        """创建生成器实例"""
        return CodeGenerator()
    
    def test_init(self, generator):
        """测试初始化"""
        assert generator.model == "default"
        assert generator.SUPPORTED_LANGUAGES
    
    def test_supported_languages(self, generator):
        """测试支持的语言"""
        languages = generator.get_supported_languages()
        assert "python" in languages
        assert "javascript" in languages
        assert "go" in languages
        assert isinstance(languages, list)
    
    @pytest.mark.asyncio
    async def test_generate_python(self, generator):
        """测试生成 Python 代码"""
        result = await generator.generate(
            description="打印 Hello World",
            language="python"
        )
        
        assert result.success == True
        assert result.language == "python"
        assert len(result.code) > 0
    
    @pytest.mark.asyncio
    async def test_generate_javascript(self, generator):
        """测试生成 JavaScript 代码"""
        result = await generator.generate(
            description="打印 Hello World",
            language="javascript"
        )
        
        assert result.success == True
        assert result.language == "javascript"
        assert len(result.code) > 0
    
    @pytest.mark.asyncio
    async def test_generate_unsupported_language(self, generator):
        """测试不支持的语言"""
        result = await generator.generate(
            description="测试",
            language="unsupported_lang"
        )
        
        assert result.success == False
        assert "不支持的语言" in result.error
    
    @pytest.mark.asyncio
    async def test_generate_function(self, generator):
        """测试生成函数"""
        result = await generator.generate_function(
            name="add",
            description="两个数相加",
            parameters=[
                {"name": "a", "type": "int", "desc": "第一个数"},
                {"name": "b", "type": "int", "desc": "第二个数"}
            ],
            return_type="int",
            language="python"
        )
        
        assert result.success == True
        assert result.language == "python"
    
    @pytest.mark.asyncio
    async def test_generate_class(self, generator):
        """测试生成类"""
        result = await generator.generate_class(
            name="Person",
            description="人员类",
            attributes=[
                {"name": "name", "type": "str"},
                {"name": "age", "type": "int"}
            ],
            methods=["greet", "get_info"],
            language="python"
        )
        
        assert result.success == True
        assert result.language == "python"
    
    @pytest.mark.asyncio
    async def test_refactor(self, generator):
        """测试重构代码"""
        original_code = "def add(a, b): return a + b"
        result = await generator.refactor(
            code=original_code,
            instructions="添加类型注解和文档字符串",
            language="python"
        )
        
        assert result.success == True
    
    def test_build_prompt(self, generator):
        """测试构建 prompt"""
        prompt = generator._build_prompt(
            description="测试功能",
            language="python",
            context="这是一个测试",
            style="clean",
            include_docs=True
        )
        
        assert "python" in prompt
        assert "测试功能" in prompt
        assert "这是一个测试" in prompt
    
    def test_template_generate_python(self, generator):
        """测试模板生成 Python"""
        code = generator._template_generate("测试功能", "python")
        
        assert "def main" in code
        assert "测试功能" in code
    
    def test_template_generate_javascript(self, generator):
        """测试模板生成 JavaScript"""
        code = generator._template_generate("测试功能", "javascript")
        
        assert "function main" in code
    
    def test_parse_result_with_markdown(self, generator):
        """测试解析 markdown 代码块"""
        result_text = '''这是一些说明

```python
def hello():
    print("hello")
```

这是结尾'''
        
        parsed = generator._parse_result(result_text, "python", "测试")
        
        assert parsed.success == True
        assert "def hello" in parsed.code
    
    def test_parse_result_plain(self, generator):
        """测试解析普通文本"""
        code = "print('hello')"
        parsed = generator._parse_result(code, "python", "测试")
        
        assert parsed.success == True
        assert parsed.code == code
