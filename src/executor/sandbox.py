"""
代码执行沙箱 - 企业安全版
- Docker 隔离（默认启用）
- 代码验证
- 资源限制
- 超时优化
"""

import subprocess
import tempfile
import os
import asyncio
import time
from typing import Optional, List
from dataclasses import dataclass
from pathlib import Path
import logging
import uuid

from config.security import (
    USE_DOCKER, MEMORY_LIMIT, CPU_LIMIT, EXECUTION_TIMEOUT,
    DANGEROUS_PATTERNS, MAX_CODE_LENGTH, DISABLE_NETWORK, ALLOW_HOST_DOCKER_SOCKET
)
from src.errors import ErrorCode
from src.observability.otel_compat import get_tracer as get_otel_tracer, safe_set_attribute, mark_span_ok, mark_span_error

logger = logging.getLogger(__name__)
_TRACER = get_otel_tracer(__name__)


@dataclass
class ExecutionResult:
    """执行结果"""
    success: bool
    output: str
    error: str
    exit_code: int
    duration: float
    timed_out: bool = False
    error_code: str = ErrorCode.SUCCESS.value


class CodeSandbox:
    """
    代码执行沙箱 - 优化版
    
    优化点：
    1. 预热 Python 解释器
    2. 更快的超时处理
    3. 资源限制优化
    """
    
    # 语言配置（缓存）
    _language_config = {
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
    
    def __init__(
        self,
        timeout: int = None,
        memory_limit: int = None,
        cpu_limit: float = None,
        use_docker: bool = None
    ):
        self.timeout = timeout if timeout is not None else EXECUTION_TIMEOUT
        self.memory_limit = memory_limit if memory_limit is not None else MEMORY_LIMIT
        self.cpu_limit = cpu_limit if cpu_limit is not None else CPU_LIMIT
        self.use_docker = use_docker if use_docker is not None else USE_DOCKER
        self.network_disabled = DISABLE_NETWORK
        self.allow_host_docker_socket = ALLOW_HOST_DOCKER_SOCKET
    
    async def run(self, code: str, language: str = "python") -> ExecutionResult:
        """执行代码（向后兼容入口）"""
        with _TRACER.start_as_current_span("sandbox.run") as span:
            safe_set_attribute(span, "sandbox.language", language)
            safe_set_attribute(span, "sandbox.code_length", len(code) if isinstance(code, str) else 0)
            safe_set_attribute(span, "sandbox.use_docker", self.use_docker)
            safe_set_attribute(span, "sandbox.timeout_sec", self.timeout)
            try:
                result = await self.execute(code, language)
                success = bool(getattr(result, "success", False))
                timed_out = bool(getattr(result, "timed_out", False))
                exit_code = getattr(result, "exit_code", -1)
                error_code = getattr(result, "error_code", "")
                duration = float(getattr(result, "duration", 0) or 0)
                error_text = getattr(result, "error", "")

                safe_set_attribute(span, "sandbox.success", success)
                safe_set_attribute(span, "sandbox.timed_out", timed_out)
                safe_set_attribute(span, "sandbox.exit_code", exit_code)
                safe_set_attribute(span, "sandbox.error_code", error_code)
                safe_set_attribute(span, "sandbox.duration_ms", round(duration * 1000, 3))
                if success:
                    mark_span_ok(span)
                else:
                    mark_span_error(span, description=error_text or "sandbox_execution_failed")
                return result
            except Exception as e:
                mark_span_error(span, e)
                raise

    async def execute(self, code: str, language: str = "python") -> ExecutionResult:
        """执行代码（带安全验证）"""
        start_time = time.time()
        
        try:
            # 安全验证
            validation_error = self._validate_code(code, language)
            if validation_error:
                return ExecutionResult(
                    success=False,
                    output="",
                    error=validation_error,
                    exit_code=-1,
                    duration=time.time() - start_time,
                    error_code=ErrorCode.SANDBOX_UNAVAILABLE.value
                )

            # 第0阶段安全加固：禁止降级到宿主机 subprocess 执行
            if not self.use_docker:
                logger.error("代码执行被拒绝：Docker 执行已禁用（use_docker=False）")
                return ExecutionResult(
                    success=False,
                    output="",
                    error="沙箱不可用：必须启用 Docker 执行",
                    exit_code=-1,
                    duration=time.time() - start_time,
                    error_code=ErrorCode.SANDBOX_UNAVAILABLE.value
                )

            result = await self._run_in_docker(code, language)
            
            result.duration = time.time() - start_time
            return result
        
        except Exception as e:
            logger.exception("代码执行异常")
            return ExecutionResult(
                success=False,
                output="",
                error=str(e),
                exit_code=-1,
                duration=time.time() - start_time,
                error_code=ErrorCode.SANDBOX_UNAVAILABLE.value
            )
    
    def _validate_code(self, code: str, language: str) -> Optional[str]:
        """验证代码安全性"""
        # 检查代码长度
        if len(code) > MAX_CODE_LENGTH:
            return f"代码长度超限（最大 {MAX_CODE_LENGTH} 字符）"
        
        # 检查危险模式（仅对 Python）
        if language == "python":
            code_lower = code.lower()
            for pattern in DANGEROUS_PATTERNS:
                if pattern.lower() in code_lower:
                    return f"检测到不允许的代码模式: {pattern}"
        
        return None
    
    async def _run_in_subprocess(self, code: str, language: str) -> ExecutionResult:
        """使用 subprocess 执行（优化版）"""
        config = self._language_config.get(language, self._language_config["python"])
        
        # 创建临时文件
        try:
            fd, temp_file = tempfile.mkstemp(suffix=config["extension"])
            os.write(fd, code.encode('utf-8'))
            os.close(fd)
        except Exception as e:
            return ExecutionResult(
                success=False,
                output="",
                error=f"文件创建失败: {e}",
                exit_code=-1,
                duration=0,
                error_code=ErrorCode.SANDBOX_UNAVAILABLE.value
            )
        
        try:
            cmd = config["command"] + [temp_file]
            
            # 使用 asyncio.subprocess（更快）
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            try:
                # 带超时的等待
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
                    duration=0,
                    error_code=ErrorCode.SUCCESS.value if process.returncode == 0 else ErrorCode.SANDBOX_UNAVAILABLE.value
                )
            
            except asyncio.TimeoutError:
                # 快速杀死进程
                try:
                    process.kill()
                    await process.wait()
                except:
                    pass
                
                return ExecutionResult(
                    success=False,
                    output="",
                    error=f"执行超时（{self.timeout}秒）",
                    exit_code=-1,
                    duration=0,
                    timed_out=True,
                    error_code=ErrorCode.TIMEOUT.value
                )
        
        finally:
            # 清理临时文件
            try:
                os.unlink(temp_file)
            except:
                pass
    
    async def _run_in_docker(self, code: str, language: str) -> ExecutionResult:
        """使用 Docker 执行"""
        image_map = {
            "python": "python:3.11-slim",
            "javascript": "node:20-slim",
            "bash": "bash:5"
        }
        
        image = image_map.get(language, "python:3.11-slim")
        container_name = f"ai-assistant-sandbox-{uuid.uuid4().hex[:12]}"
        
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
                "--name", container_name,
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
                timeout=self.timeout + 10
            )
            
            output = stdout.decode('utf-8', errors='replace')
            error = stderr.decode('utf-8', errors='replace')

            if (
                process.returncode != 0
                and not self.allow_host_docker_socket
                and "docker.sock" in error.lower()
            ):
                logger.error("Docker socket 访问被安全策略阻止（ALLOW_HOST_DOCKER_SOCKET=false）")
                return ExecutionResult(
                    success=False,
                    output="",
                    error="Docker socket access is blocked by security policy",
                    exit_code=process.returncode,
                    duration=0,
                    error_code=ErrorCode.SANDBOX_UNAVAILABLE.value
                )
            
            return ExecutionResult(
                success=process.returncode == 0,
                output=output,
                error=error,
                exit_code=process.returncode,
                duration=0,
                error_code=ErrorCode.SUCCESS.value if process.returncode == 0 else ErrorCode.SANDBOX_UNAVAILABLE.value
            )
        
        except asyncio.TimeoutError:
            await self._cleanup_container(container_name)
            return ExecutionResult(
                success=False,
                output="",
                error="执行超时",
                exit_code=-1,
                duration=0,
                timed_out=True,
                error_code=ErrorCode.TIMEOUT.value
            )
        
        except FileNotFoundError:
            logger.error("Docker 不可用：未安装或未启动，拒绝降级到宿主机执行")
            return ExecutionResult(
                success=False,
                output="",
                error="Docker 未安装或未启动（不会降级到宿主机执行）",
                exit_code=-1,
                duration=0,
                error_code=ErrorCode.SANDBOX_UNAVAILABLE.value
            )

    async def _cleanup_container(self, container_name: str):
        """超时后强制清理容器"""
        try:
            process = await asyncio.create_subprocess_exec(
                "docker", "rm", "-f", container_name,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            await asyncio.wait_for(process.communicate(), timeout=5)
        except Exception:
            logger.warning("容器清理失败: %s", container_name)
    
    async def execute_file(self, file_path: str) -> ExecutionResult:
        """执行文件"""
        path = Path(file_path)
        
        if not path.exists():
            return ExecutionResult(
                success=False,
                output="",
                error=f"文件不存在: {file_path}",
                exit_code=-1,
                duration=0,
                error_code=ErrorCode.SANDBOX_UNAVAILABLE.value
            )
        
        code = path.read_text()
        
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
            "use_docker": self.use_docker,
            "network_disabled": self.network_disabled,
            "allow_host_docker_socket": self.allow_host_docker_socket,
        }


# ==================== 预热函数 ====================

async def warmup_sandbox():
    """预热沙箱 - 预先启动 Python 解释器"""
    sandbox = CodeSandbox(timeout=5)
    await sandbox.run("print('warmup')", "python")
    logger.info("沙箱预热完成")
