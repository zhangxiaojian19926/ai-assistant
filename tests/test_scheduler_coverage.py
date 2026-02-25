"""调度器覆盖率测试 - 适配实际接口"""

import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import Mock, patch, AsyncMock

from src.scheduler.cron import TaskScheduler, Task, TaskStatus, TaskType, TaskResult


class TestTaskSchedulerCoverage:
    """调度器覆盖测试"""

    def test_scheduler_init(self):
        """测试调度器初始化"""
        scheduler = TaskScheduler()
        assert scheduler is not None
        assert hasattr(scheduler, 'tasks')
        assert scheduler.running is False

    def test_get_task_empty(self):
        """测试获取空任务"""
        scheduler = TaskScheduler()
        result = scheduler.get_task("nonexistent")
        assert result is None

    def test_list_tasks_empty(self):
        """测试列出空任务列表"""
        scheduler = TaskScheduler()
        tasks = scheduler.list_tasks()
        assert tasks == []

    def test_task_status_enum(self):
        """测试任务状态枚举"""
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.RUNNING.value == "running"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.FAILED.value == "failed"
        assert TaskStatus.CANCELLED.value == "cancelled"

    def test_task_type_enum(self):
        """测试任务类型枚举"""
        assert TaskType.ONCE.value == "once"
        assert TaskType.INTERVAL.value == "interval"
        assert TaskType.CRON.value == "cron"


class TestTaskResultCoverage:
    """任务结果覆盖测试"""

    def test_task_result_creation(self):
        """测试任务结果创建"""
        result = TaskResult(
            task_id="test-1",
            success=True,
            result="完成",
        )
        assert result.task_id == "test-1"
        assert result.success is True
        assert result.result == "完成"

    def test_task_result_with_error(self):
        """测试带错误的任务结果"""
        result = TaskResult(
            task_id="test-2",
            success=False,
            error="执行失败",
        )
        assert result.success is False
        assert result.error == "执行失败"

    def test_task_result_with_duration(self):
        """测试带执行时长的任务结果"""
        result = TaskResult(
            task_id="test-3",
            success=True,
            result={"data": "value"},
            duration=1.5,
        )
        assert result.duration == 1.5

    def test_task_result_with_timestamps(self):
        """测试带时间戳的任务结果"""
        now = datetime.now()
        result = TaskResult(
            task_id="test-4",
            success=True,
            started_at=now,
            completed_at=now + timedelta(seconds=1),
        )
        assert result.started_at is not None
        assert result.completed_at is not None


class TestTaskCoverage:
    """任务覆盖测试"""

    def test_task_with_handler(self):
        """测试带处理器的任务"""
        async def handler_func():
            return "done"
        
        task = Task(
            id="task-1",
            name="处理器任务",
            task_type=TaskType.ONCE,
            handler=handler_func,
        )
        assert task.id == "task-1"
        assert task.handler is not None
        assert task.task_type == TaskType.ONCE

    def test_task_with_cron(self):
        """测试 Cron 任务"""
        async def handler():
            pass
        
        task = Task(
            id="task-2",
            name="Cron任务",
            task_type=TaskType.CRON,
            handler=handler,
            schedule="0 9 * * *",
        )
        assert task.schedule == "0 9 * * *"
        assert task.task_type == TaskType.CRON

    def test_task_status_default(self):
        """测试任务默认状态"""
        async def handler():
            pass
        
        task = Task(
            id="task-3",
            name="默认状态任务",
            task_type=TaskType.ONCE,
            handler=handler,
        )
        assert task.status == TaskStatus.PENDING

    def test_task_with_metadata(self):
        """测试带元数据的任务"""
        async def handler():
            pass
        
        task = Task(
            id="task-4",
            name="元数据任务",
            task_type=TaskType.ONCE,
            handler=handler,
            metadata={"key": "value"},
        )
        assert task.metadata == {"key": "value"}

    def test_task_with_timeout(self):
        """测试带超时的任务"""
        async def handler():
            pass
        
        task = Task(
            id="task-5",
            name="超时任务",
            task_type=TaskType.ONCE,
            handler=handler,
            timeout=60,
        )
        assert task.timeout == 60

    def test_task_with_interval(self):
        """测试间隔任务"""
        async def handler():
            pass
        
        task = Task(
            id="task-6",
            name="间隔任务",
            task_type=TaskType.INTERVAL,
            handler=handler,
            interval_seconds=30,
        )
        assert task.interval_seconds == 30
        assert task.task_type == TaskType.INTERVAL

    def test_task_with_retry_config(self):
        """测试重试配置"""
        async def handler():
            pass
        
        task = Task(
            id="task-7",
            name="重试任务",
            task_type=TaskType.ONCE,
            handler=handler,
            max_retries=5,
            retry_delay=10,
        )
        assert task.max_retries == 5
        assert task.retry_delay == 10
