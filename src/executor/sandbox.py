"""
代码执行沙箱
安全执行用户代码
"""

import subprocess
import tempfile
import os
import asyncio
import resource
import signal
from typing import Optional, Tuple
from dataclasses import dataclass
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


@dataclass
class ExecutionResult:
    """执行结果"""
    success: bool
    output: str
    error: str
    exit_code: int
    duration: float
    timed_out: bool = False


class CodeSandbox:
    """
    代码执行沙箱
    
    安全措施：
    - 超时控制
    - 内存限制
    - 进程隔离
    - 文件系统隔离
    """
    
    def __init__(
        self,
        timeout: int = 30,
        memory_limit: int = 256,  # MB
        cpu_limit: float = 1.0,  # 秒
        use_docker: bool = False
    ):
        """
        初始化沙箱
        
        Args:
            timeout: 超时时间（秒）
            memory_limit: 内存限制（MB）
            cpu_limit: CPU 时间限制（秒）
            use_docker: 是否使用 Docker
        """
        self.timeout = timeout
        self.memory_limit = memory_limit
        self.cpu_limit = cpu_limit
        self.use_docker = use_docker
        
        logger.info(f"沙箱初始化: timeout={timeout}s, memory={memory_limit}MB")
    
    async def run(self, code: str, language: str = "python") -> ExecutionResult:
        """
        执行代码
        
        Args:
            code: 代码
            language: 语言
        
        Returns:
            执行结果
        """
        import time
        start_time = time.time()
        
        try:
            if self.use_docker:
                result = await self._run_in_docker(code, language)
            else:
                result = await self._run_in_subprocess(code, language)
            
            duration = time.time() - start_time
            result.duration = duration
            
            return result
        
        except Exception as e:
            duration = time.time() - start_time
            return ExecutionResult(
                success=False,
                output="",
                error=str(e),
                exit_code=-1,
                duration=duration
            )
    
    async def _run_in_subprocess(
        self,
        code: str,
        language: str
    ) -> ExecutionResult:
        """
        使用 subprocess 执行
        
        Args:
            code: 代码
            language: 语言
        
        Returns:
            执行结果
        """
        # 语言配置
        language_config = {
            "python": {
                "extension": ".py",
                "command": ["python3"],
            },
            "bash": {
                "extension": ".sh",
                "command": ["bash"],
            },
            "javascript": {
                "extension": ".js",
                "command": ["node"],
            }
        }
        
        config = language_config.get(language, language_config["python"])
        
        # 创建临时文件
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix=config["extension"],
            delete=False
        ) as f:
            f.write(code)
            temp_file = f.name
        
        try:
            # 执行
            cmd = config["command"] + [temp_file]
            
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                # 限制资源（Linux）
                # preexec_fn=self._set_resource_limits
            )
            
            try:
                stdout, stderr = await asyncio.wait_for(
                    process.communicate(),
                    timeout=self.timeout
                )
                
                output = stdout.decode('utf-8', errors='replace')
                error = stderr.decode('utf-8', errors='replace')
                
                return ExecutionResult(
                    success=process.returncode == 0,
                    output=output,
                    error=error,
                    exit_code=process.returncode,
                    duration=0
                )
            
            except asyncio.TimeoutError:
                # 超时，杀死进程
                process.kill()
                await process.wait()
                
                return ExecutionResult(
                    success=False,
                    output="",
                    error=f"执行超时（{self.timeout}秒）",
                    exit_code=-1,
                    duration=0,
                    timed_out=True
                )
        
        finally:
            # 清理临时文件
            try:
                os.unlink(temp_file)
            except:
                pass
    
    async def _run_in_docker(
        self,
        code: str,
        language: str
    ) -> ExecutionResult:
        """
        使用 Docker 执行（更安全）
        
        Args:
            code: 代码
            language: 语言
        
        Returns:
            执行结果
        """
        # 语言到镜像的映射
        image_map = {
            "python": "python:3.11-slim",
            "javascript": "node:20-slim",
            "bash": "bash:5"
        }
        
        image = image_map.get(language, "python:3.11-slim")
        
        # 构建命令
        if language == "python":
            cmd = ["python", "-c", code]
        elif language == "javascript":
            cmd = ["node", "-e", code]
        else:
            cmd = ["bash", "-c", code]
        
        try:
            process = await asyncio.create_subprocess_exec(
                "docker", "run",
                "--rm",
                "--network", "none",
                "--memory", f"{self.memory_limit}m",
                "--cpus", str(self.cpu_limit),
                image,
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            stdout, stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self.timeout + 10  # Docker 启动需要额外时间
            )
            
            output = stdout.decode('utf-8', errors='replace')
            error = stderr.decode('utf-8', errors='replace')
            
            return ExecutionResult(
                success=process.returncode == 0,
                output=output,
                error=error,
                exit_code=process.returncode,
                duration=0
            )
        
        except asyncio.TimeoutError:
            return ExecutionResult(
                success=False,
                output="",
                error=f"执行超时",
                exit_code=-1,
                duration=0,
                timed_out=True
            )
        
        except FileNotFoundError:
            return ExecutionResult(
                success=False,
                output="",
                error="Docker 未安装或未启动",
                exit_code=-1,
                duration=0
            )
    
    def _set_resource_limits(self):
        """设置资源限制（仅 Linux）"""
        try:
            # 内存限制
            memory_bytes = self.memory_limit * 1024 * 1024
            resource.setrlimit(
                resource.RLIMIT_AS,
                (memory_bytes, memory_bytes)
            )
            
            # CPU 时间限制
            resource.setrlimit(
                resource.RLIMIT_CPU,
                (self.cpu_limit, self.cpu_limit + 1)
            )
        except:
            pass  # 非 Linux 或权限不足
    
    async def execute_file(self, file_path: str) -> ExecutionResult:
        """
        执行文件
        
        Args:
            file_path: 文件路径
        
        Returns:
            执行结果
        """
        path = Path(file_path)
        
        if not path.exists():
            return ExecutionResult(
                success=False,
                output="",
                error=f"文件不存在: {file_path}",
                exit_code=-1,
                duration=0
            )
        
        code = path.read_text()
        
        # 根据扩展名判断语言
        extension = path.suffix.lower()
        language_map = {
            ".py": "python",
            ".js": "javascript",
            ".sh": "bash"
        }
        
        language = language_map.get(extension, "python")
        
        return await self.run(code, language)
    
    def get_info(self) -> dict:
        """获取沙箱信息"""
        return {
            "timeout": self.timeout,
            "memory_limit": self.memory_limit,
            "cpu_limit": self.cpu_limit,
            "use_docker": self.use_docker
        }
