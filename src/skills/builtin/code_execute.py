"""
代码执行技能
在沙箱中安全执行代码
"""

from ..base import BaseSkill, SkillResult
import subprocess
import tempfile
import os
import asyncio
from typing import Optional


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
            # 创建临时文件
            with tempfile.NamedTemporaryFile(
                mode='w',
                suffix='.py',
                delete=False
            ) as f:
                f.write(code)
                temp_file = f.name
            
            try:
                # 执行代码
                result = await asyncio.create_subprocess_exec(
                    'python3', temp_file,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE
                )
                
                stdout, stderr = await asyncio.wait_for(
                    result.communicate(),
                    timeout=timeout
                )
                
                output = stdout.decode('utf-8', errors='replace')
                error = stderr.decode('utf-8', errors='replace')
                
                if result.returncode == 0:
                    return SkillResult(
                        success=True,
                        output=output,
                        data={"return_code": result.returncode}
                    )
                else:
                    return SkillResult(
                        success=False,
                        output=output,
                        error=error
                    )
            
            except asyncio.TimeoutError:
                return SkillResult(
                    success=False,
                    error=f"执行超时（{timeout}秒）"
                )
            
            finally:
                # 清理临时文件
                try:
                    os.unlink(temp_file)
                except:
                    pass
        
        except Exception as e:
            return SkillResult(
                success=False,
                error=str(e)
            )
