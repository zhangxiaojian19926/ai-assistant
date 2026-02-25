"""
AI 驱动的代码生成器
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass
import logging
import os
import asyncio

from src.errors import ErrorCode

logger = logging.getLogger(__name__)


@dataclass
class GeneratedCode:
    """生成的代码结果"""
    code: str
    language: str
    description: str
    explanation: Optional[str] = None
    imports: Optional[List[str]] = None
    functions: Optional[List[str]] = None
    success: bool = True
    error: Optional[str] = None


class CodeGenerator:
    """
    代码生成器
    
    职责：
    - 根据自然语言描述生成代码
    - 支持多种编程语言
    - 生成代码解释
    """
    
    SUPPORTED_LANGUAGES = ["python", "javascript", "typescript", "go", "rust", "java"]
    
    def __init__(self, model: str = "default"):
        """
        初始化代码生成器
        
        Args:
            model: 使用的 AI 模型
        """
        self.model = model
        self.api_key = os.getenv("OPENAI_API_KEY")
        self.api_base = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
        logger.info(f"代码生成器初始化: model={model}")
    
    async def generate(
        self,
        description: str,
        language: str = "python",
        context: Optional[str] = None,
        style: str = "clean",
        include_tests: bool = False,
        include_docs: bool = True
    ) -> GeneratedCode:
        """
        生成代码
        
        Args:
            description: 功能描述
            language: 编程语言
            context: 上下文
            style: 代码风格 (clean, verbose, minimal)
            include_tests: 是否包含测试
            include_docs: 是否包含文档
        
        Returns:
            生成的代码
        """
        if language not in self.SUPPORTED_LANGUAGES:
            return GeneratedCode(
                code="",
                language=language,
                description=description,
                success=False,
                error=f"不支持的语言: {language}"
            )
        
        try:
            # 构建 prompt
            prompt = self._build_prompt(description, language, context, style, include_docs)
            
            # 调用 AI 生成
            if self.api_key:
                code = await self._call_ai(prompt)
            else:
                # 没有 API key 时使用模板生成
                code = self._template_generate(description, language)
            
            # 解析结果
            result = self._parse_result(code, language, description)
            
            logger.info(f"代码生成成功: language={language}")
            return result
        
        except Exception as e:
            logger.error(f"代码生成失败: {e}")
            return GeneratedCode(
                code="",
                language=language,
                description=description,
                success=False,
                error=str(e)
            )
    
    async def generate_function(
        self,
        name: str,
        description: str,
        parameters: List[Dict[str, str]],
        return_type: str,
        language: str = "python"
    ) -> GeneratedCode:
        """
        生成函数
        
        Args:
            name: 函数名
            description: 功能描述
            parameters: 参数列表 [{"name": "x", "type": "int", "desc": "..."}]
            return_type: 返回类型
            language: 编程语言
        
        Returns:
            生成的代码
        """
        # 构建详细的函数描述
        params_desc = ", ".join([
            f"{p['name']}: {p['type']}" + (f" - {p['desc']}" if 'desc' in p else "")
            for p in parameters
        ])
        
        full_desc = f"函数名: {name}\n参数: {params_desc}\n返回类型: {return_type}\n功能: {description}"
        
        return await self.generate(full_desc, language)
    
    async def generate_class(
        self,
        name: str,
        description: str,
        attributes: List[Dict[str, str]],
        methods: List[str],
        language: str = "python"
    ) -> GeneratedCode:
        """
        生成类
        
        Args:
            name: 类名
            description: 功能描述
            attributes: 属性列表
            methods: 方法名列表
            language: 编程语言
        
        Returns:
            生成的代码
        """
        attrs_desc = "\n".join([
            f"- {a['name']}: {a['type']}" for a in attributes
        ])
        methods_desc = ", ".join(methods)
        
        full_desc = f"""类名: {name}
功能: {description}
属性:
{attrs_desc}
方法: {methods_desc}"""
        
        return await self.generate(full_desc, language)
    
    async def refactor(
        self,
        code: str,
        instructions: str,
        language: str = "python"
    ) -> GeneratedCode:
        """
        重构代码
        
        Args:
            code: 原始代码
            instructions: 重构指令
            language: 编程语言
        
        Returns:
            重构后的代码
        """
        description = f"""重构以下代码:
```{language}
{code}
```

重构要求: {instructions}"""
        
        return await self.generate(description, language)
    
    def _build_prompt(
        self,
        description: str,
        language: str,
        context: Optional[str],
        style: str,
        include_docs: bool
    ) -> str:
        """构建生成 prompt"""
        style_instructions = {
            "clean": "编写简洁、清晰的代码，遵循最佳实践",
            "verbose": "编写详细的代码，包含完整的错误处理和日志",
            "minimal": "编写最简代码，只实现核心功能"
        }
        
        prompt = f"""请用 {language} 编写代码实现以下功能：

{description}

代码风格: {style_instructions.get(style, style_instructions['clean'])}
"""
        
        if include_docs:
            prompt += "\n请添加适当的注释和文档字符串。\n"
        
        if context:
            prompt += f"\n上下文:\n{context}\n"
        
        return prompt
    
    async def _call_ai(self, prompt: str) -> str:
        """调用 AI API"""
        import aiohttp
        
        try:
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    f"{self.api_base}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.model if self.model != "default" else "gpt-3.5-turbo",
                        "messages": [
                            {"role": "system", "content": "你是一个专业的程序员，擅长编写高质量代码。"},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.7
                    }
                ) as response:
                    result = await response.json()
                    return result["choices"][0]["message"]["content"]
        except asyncio.TimeoutError as e:
            logger.warning(
                "AI 调用超时: timeout=30s, error_code=%s",
                ErrorCode.AI_API_TIMEOUT.value,
            )
            raise TimeoutError("AI API 调用超时（30秒）") from e
        
        except Exception as e:
            logger.error(f"AI 调用失败: {e}")
            raise
    
    def _template_generate(self, description: str, language: str) -> str:
        """模板生成（无 API 时使用）"""
        templates = {
            "python": f'''"""
{description}
"""

def main():
    """主函数"""
    # TODO: 实现 {description}
    pass


if __name__ == "__main__":
    main()
''',
            "javascript": f'''/**
 * {description}
 */

function main() {{
    // TODO: 实现 {description}
}}

// 调用
main();
''',
            "go": f'''package main

import "fmt"

// {description}
func main() {{
    // TODO: 实现 {description}
    fmt.Println("Hello")
}}
''',
            "rust": f'''/// {description}
fn main() {{
    // TODO: 实现 {description}
    println!("Hello");
}}
'''
        }
        
        return templates.get(language, templates["python"])
    
    def _parse_result(
        self,
        result: str,
        language: str,
        description: str
    ) -> GeneratedCode:
        """解析生成结果"""
        # 提取代码块
        code = result
        
        # 尝试提取 markdown 代码块
        if "```" in result:
            start = result.find("```")
            lang_marker = result[start:start+10].split("\n")[0]
            code_start = result.find("\n", start) + 1
            code_end = result.find("```", code_start)
            if code_end > code_start:
                code = result[code_start:code_end].strip()
        
        return GeneratedCode(
            code=code,
            language=language,
            description=description,
            explanation=result if code != result else None,
            success=True
        )
    
    def get_supported_languages(self) -> List[str]:
        """获取支持的语言列表"""
        return self.SUPPORTED_LANGUAGES.copy()
