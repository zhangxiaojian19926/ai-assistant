"""
代码执行技能
在沙箱中安全执行代码
"""

from ..base import BaseSkill, SkillResult
from src.executor.sandbox import CodeSandbox


class CodeExecuteSkill(BaseSkill):
    """代码执行技能"""
    
    name = "code_execute"
    description = "执行 Python 代码"
    parameters = {
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "要执行的 Python 代码"
            },
            "timeout": {
                "type": "integer",
                "description": "超时时间（秒）",
                "default": 30
            }
        },
        "required": ["code"]
    }
    version = "1.0.0"
    
    async def execute(self, code: str, timeout: int = 30) -> SkillResult:
        """
        执行 Python 代码
        
        Args:
            code: Python 代码
            timeout: 超时时间
        
        Returns:
            执行结果
        """
        try:
            safe_timeout = max(1, min(timeout, 60))
            sandbox = CodeSandbox(timeout=safe_timeout, use_docker=True)
            result = await sandbox.run(code, language="python")

            if result.success:
                return SkillResult(
                    success=True,
                    output=result.output,
                    data={"return_code": result.exit_code, "duration": result.duration},
                )

            return SkillResult(
                success=False,
                output=result.output,
                error=result.error or "代码执行失败",
                data={"return_code": result.exit_code, "duration": result.duration},
            )
        except Exception as e:
            return SkillResult(success=False, error="代码执行失败")
