"""
代码生成技能
使用 AI 生成代码
"""

from ..base import BaseSkill, SkillResult
from typing import Optional
from src.generator.ai_generator import CodeGenerator


class CodeGenerateSkill(BaseSkill):
    """代码生成技能"""
    
    name = "code_generate"
    description = "根据描述生成代码"
    parameters = {
        "type": "object",
        "properties": {
            "description": {
                "type": "string",
                "description": "代码功能描述"
            },
            "language": {
                "type": "string",
                "description": "编程语言",
                "default": "python"
            }
        },
        "required": ["description"]
    }
    version = "1.0.0"

    def __init__(self):
        super().__init__()
        self.code_generator = None

        try:
            self.code_generator = CodeGenerator()
            self.logger.info("CodeGenerateSkill 已接入 CodeGenerator")
        except Exception as e:
            self.logger.warning(f"CodeGenerator 初始化失败，降级到模板生成: {e}")
    
    async def execute(
        self,
        description: str,
        language: str = "python"
    ) -> SkillResult:
        """
        生成代码
        
        Args:
            description: 功能描述
            language: 编程语言
        
        Returns:
            生成结果
        """
        if self.code_generator:
            try:
                generated = await self.code_generator.generate(
                    description=description,
                    language=language
                )
                if generated.success:
                    return SkillResult(
                        success=True,
                        output=generated.code,
                        data={
                            "language": generated.language,
                            "description": description
                        }
                    )
                self.logger.warning(
                    f"CodeGenerator 生成失败，降级到模板生成: {generated.error}"
                )
            except Exception as e:
                self.logger.warning(f"CodeGenerator 调用异常，降级到模板生成: {e}")

        # 模板代码（后续接入 AI）
        templates = {
            "python": self._generate_python,
            "javascript": self._generate_javascript,
            "java": self._generate_java
        }
        
        generator = templates.get(language, self._generate_python)
        code = generator(description)
        
        return SkillResult(
            success=True,
            output=code,
            data={
                "language": language,
                "description": description
            }
        )
    
    def _generate_python(self, description: str) -> str:
        """生成 Python 代码"""
        return f'''#!/usr/bin/env python3
"""
{description}
"""

def main():
    """主函数"""
    # TODO: 实现功能
    print("Hello, World!")

if __name__ == "__main__":
    main()
'''
    
    def _generate_javascript(self, description: str) -> str:
        """生成 JavaScript 代码"""
        return f'''/**
 * {description}
 */

function main() {{
    // TODO: 实现功能
    console.log("Hello, World!");
}}

main();
'''
    
    def _generate_java(self, description: str) -> str:
        """生成 Java 代码"""
        return f'''/**
 * {description}
 */
public class Main {{
    public static void main(String[] args) {{
        // TODO: 实现功能
        System.out.println("Hello, World!");
    }}
}}
'''
