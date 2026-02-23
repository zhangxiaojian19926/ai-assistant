#!/usr/bin/env python3
"""
代码执行器测试
"""

import unittest
import asyncio
from pathlib import Path
from unittest.mock import AsyncMock, patch

from src.executor.sandbox import CodeSandbox, ExecutionResult


class TestExecutionResult(unittest.TestCase):
    """执行结果测试"""
    
    def test_result_creation(self):
        """创建结果"""
        result = ExecutionResult(
            success=True,
            output="hello",
            error="",
            exit_code=0,
            duration=0.1
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.output, "hello")


class TestCodeSandbox(unittest.TestCase):
    """代码沙箱测试"""
    
    def setUp(self):
        """测试前准备"""
        self.sandbox = CodeSandbox(timeout=10, memory_limit=128)

    @staticmethod
    def _result(success=True, output="", error="", timed_out=False, exit_code=0):
        return ExecutionResult(
            success=success,
            output=output,
            error=error,
            exit_code=exit_code if success else (exit_code or 1),
            duration=0,
            timed_out=timed_out,
        )
    
    def test_sandbox_creation(self):
        """沙箱创建"""
        self.assertIsNotNone(self.sandbox)
        self.assertEqual(self.sandbox.timeout, 10)
    
    def test_sandbox_info(self):
        """沙箱信息"""
        info = self.sandbox.get_info()
        
        self.assertEqual(info["timeout"], 10)
        self.assertEqual(info["memory_limit"], 128)
    
    # ========== Python 执行测试 ==========
    
    def test_run_simple_python(self):
        """执行简单 Python 代码"""
        async def run():
            with patch.object(
                self.sandbox,
                "_run_in_docker",
                new=AsyncMock(return_value=self._result(success=True, output="hello\n")),
            ):
                return await self.sandbox.run("print('hello')")
        
        result = asyncio.run(run())
        
        self.assertTrue(result.success)
        self.assertIn("hello", result.output)
    
    def test_run_python_calculation(self):
        """执行 Python 计算"""
        async def run():
            with patch.object(
                self.sandbox,
                "_run_in_docker",
                new=AsyncMock(return_value=self._result(success=True, output="2\n")),
            ):
                return await self.sandbox.run("print(1 + 1)")
        
        result = asyncio.run(run())
        
        self.assertTrue(result.success)
        self.assertIn("2", result.output)
    
    def test_run_python_error(self):
        """执行 Python 错误代码"""
        async def run():
            with patch.object(
                self.sandbox,
                "_run_in_docker",
                new=AsyncMock(return_value=self._result(success=False, error="ZeroDivisionError")),
            ):
                return await self.sandbox.run("1/0")
        
        result = asyncio.run(run())
        
        self.assertFalse(result.success)
        self.assertIn("ZeroDivisionError", result.error)
    
    def test_run_python_syntax_error(self):
        """执行 Python 语法错误"""
        async def run():
            with patch.object(
                self.sandbox,
                "_run_in_docker",
                new=AsyncMock(return_value=self._result(success=False, error="SyntaxError")),
            ):
                return await self.sandbox.run("print('unclosed")
        
        result = asyncio.run(run())
        
        self.assertFalse(result.success)
    
    def test_run_python_multiline(self):
        """执行多行 Python"""
        code = """
for i in range(3):
    print(i)
"""
        async def run():
            with patch.object(
                self.sandbox,
                "_run_in_docker",
                new=AsyncMock(return_value=self._result(success=True, output="0\n1\n2\n")),
            ):
                return await self.sandbox.run(code)
        
        result = asyncio.run(run())
        
        self.assertTrue(result.success)
        self.assertIn("0", result.output)
        self.assertIn("1", result.output)
    
    # ========== Bash 执行测试 ==========
    
    def test_run_bash(self):
        """执行 Bash 代码"""
        async def run():
            with patch.object(
                self.sandbox,
                "_run_in_docker",
                new=AsyncMock(return_value=self._result(success=True, output="hello\n")),
            ):
                return await self.sandbox.run("echo hello", language="bash")
        
        result = asyncio.run(run())
        
        self.assertTrue(result.success)
        self.assertIn("hello", result.output)
    
    # ========== 超时测试 ==========
    
    def test_timeout(self):
        """禁用 Docker 时应拒绝执行（安全策略）"""
        sandbox = CodeSandbox(timeout=1, use_docker=False)
        
        code = """
import time
time.sleep(10)
print('done')
"""
        async def run():
            return await sandbox.run(code)
        
        result = asyncio.run(run())
        
        self.assertFalse(result.success)
        self.assertFalse(result.timed_out)
        self.assertIn("必须启用 Docker", result.error)

    def test_docker_timeout_triggers_cleanup(self):
        """Docker 超时后应触发容器清理"""
        async def run():
            sandbox = CodeSandbox(timeout=1, use_docker=True)

            fake_process = AsyncMock()
            fake_process.communicate = AsyncMock(side_effect=asyncio.TimeoutError)
            fake_process.returncode = 0

            with patch("src.executor.sandbox.asyncio.create_subprocess_exec", new=AsyncMock(return_value=fake_process)), \
                 patch.object(sandbox, "_cleanup_container", new=AsyncMock()) as cleanup_mock:
                result = await sandbox._run_in_docker("print(1)", "python")
                return result, cleanup_mock

        result, cleanup_mock = asyncio.run(run())
        self.assertFalse(result.success)
        self.assertTrue(result.timed_out)
        cleanup_mock.assert_awaited_once()
    
    # ========== 文件执行测试 ==========
    
    def test_execute_file(self):
        """执行文件"""
        import tempfile
        
        with tempfile.NamedTemporaryFile(
            mode='w',
            suffix='.py',
            delete=False
        ) as f:
            f.write("print('from file')")
            temp_file = f.name
        
        try:
            async def run():
                with patch.object(
                    self.sandbox,
                    "run",
                    new=AsyncMock(return_value=self._result(success=True, output="from file\n")),
                ) as mock_run:
                    result = await self.sandbox.execute_file(temp_file)
                    mock_run.assert_awaited_once()
                    return result
            
            result = asyncio.run(run())
            
            self.assertTrue(result.success)
            self.assertIn("from file", result.output)
        
        finally:
            Path(temp_file).unlink(missing_ok=True)
    
    def test_execute_nonexistent_file(self):
        """执行不存在的文件"""
        async def run():
            return await self.sandbox.execute_file("/nonexistent/file.py")
        
        result = asyncio.run(run())
        
        self.assertFalse(result.success)
        self.assertIn("不存在", result.error)


if __name__ == "__main__":
    unittest.main(verbosity=2)
