"""
任务调度器测试
"""

import pytest
import asyncio
from datetime import datetime, timedelta

from src.scheduler.cron import (
    TaskScheduler, Task, TaskStatus, TaskType, TaskResult
)


class TestTaskStatus:
    """任务状态测试"""

    def test_values(self):
        """测试状态值"""
        assert TaskStatus.PENDING.value == "pending"
        assert TaskStatus.RUNNING.value == "running"
        assert TaskStatus.COMPLETED.value == "completed"
        assert TaskStatus.FAILED.value == "failed"


class TestTaskType:
    """任务类型测试"""

    def test_values(self):
        """测试类型值"""
        assert TaskType.ONCE.value == "once"
        assert TaskType.INTERVAL.value == "interval"
        assert TaskType.CRON.value == "cron"


class TestTask:
    """任务定义测试"""

    def test_create(self):
        """测试创建任务"""
        async def handler():
            return "done"

        task = Task(
            id="test-1",
            name="测试任务",
            handler=handler
        )

        assert task.id == "test-1"
        assert task.name == "测试任务"
        assert task.status == TaskStatus.PENDING
        assert task.task_type == TaskType.ONCE

    def test_create_with_interval(self):
        """测试创建间隔任务"""
        async def handler():
            pass

        task = Task(
            id="test-2",
            name="间隔任务",
            handler=handler,
            task_type=TaskType.INTERVAL,
            interval_seconds=60
        )

        assert task.task_type == TaskType.INTERVAL
        assert task.interval_seconds == 60


class TestTaskResult:
    """任务结果测试"""

    def test_create_success(self):
        """测试成功结果"""
        result = TaskResult(
            task_id="test-1",
            success=True,
            result="done",
            duration=1.5
        )

        assert result.success == True
        assert result.result == "done"
        assert result.error is None

    def test_create_failure(self):
        """测试失败结果"""
        result = TaskResult(
            task_id="test-1",
            success=False,
            error="执行失败"
        )

        assert result.success == False
        assert result.error == "执行失败"


class TestTaskScheduler:
    """任务调度器测试"""

    @pytest.fixture
    def scheduler(self):
        """创建调度器"""
        return TaskScheduler()

    def test_init(self, scheduler):
        """测试初始化"""
        assert scheduler.running == False
        assert len(scheduler.tasks) == 0

    def test_schedule_once(self, scheduler):
        """测试调度一次性任务"""
        async def handler():
            return "done"

        task_id = scheduler.schedule_once(
            name="测试任务",
            handler=handler,
            delay_seconds=60
        )

        assert task_id is not None
        assert len(scheduler.tasks) == 1

        task = scheduler.get_task(task_id)
        assert task.name == "测试任务"
        assert task.task_type == TaskType.ONCE
        assert task.next_run is not None

    def test_schedule_interval(self, scheduler):
        """测试调度间隔任务"""
        async def handler():
            return "done"

        task_id = scheduler.schedule_interval(
            name="间隔任务",
            handler=handler,
            interval_seconds=30,
            start_now=True
        )

        assert task_id is not None

        task = scheduler.get_task(task_id)
        assert task.task_type == TaskType.INTERVAL
        assert task.interval_seconds == 30

    def test_schedule_cron(self, scheduler):
        """测试调度 Cron 任务"""
        async def handler():
            return "done"

        task_id = scheduler.schedule_cron(
            name="Cron 任务",
            handler=handler,
            cron_expression="0 9 * * *"
        )

        assert task_id is not None

        task = scheduler.get_task(task_id)
        assert task.task_type == TaskType.CRON
        assert task.schedule == "0 9 * * *"
        assert task.next_run is not None

    def test_schedule_cron_invalid(self, scheduler):
        """测试无效 Cron 表达式"""
        async def handler():
            pass

        with pytest.raises(ValueError):
            scheduler.schedule_cron(
                name="无效任务",
                handler=handler,
                cron_expression="invalid cron"
            )

    def test_cancel(self, scheduler):
        """测试取消任务"""
        async def handler():
            pass

        task_id = scheduler.schedule_once(
            name="测试",
            handler=handler
        )

        result = scheduler.cancel(task_id)
        assert result == True
        assert scheduler.get_task(task_id) is None

    def test_cancel_not_found(self, scheduler):
        """测试取消不存在的任务"""
        result = scheduler.cancel("nonexistent")
        assert result == False

    def test_list_tasks(self, scheduler):
        """测试列出任务"""
        async def handler():
            pass

        scheduler.schedule_once("任务1", handler)
        scheduler.schedule_once("任务2", handler)

        tasks = scheduler.list_tasks()
        assert len(tasks) == 2

    @pytest.mark.asyncio
    async def test_run_once(self, scheduler):
        """测试立即执行"""
        executed = []

        async def handler():
            executed.append(True)
            return "done"

        task_id = scheduler.schedule_once("测试", handler)

        result = await scheduler.run_once(task_id)

        assert result.success == True
        assert result.result == "done"
        assert len(executed) == 1

    @pytest.mark.asyncio
    async def test_run_once_with_error(self, scheduler):
        """测试执行失败"""
        async def handler():
            raise ValueError("测试错误")

        task_id = scheduler.schedule_once("测试", handler)

        result = await scheduler.run_once(task_id)

        assert result.success == False
        assert "测试错误" in result.error

    @pytest.mark.asyncio
    async def test_start_stop(self, scheduler):
        """测试启动停止"""
        await scheduler.start()
        assert scheduler.running == True

        await scheduler.stop()
        assert scheduler.running == False

    def test_get_stats(self, scheduler):
        """测试统计信息"""
        async def handler():
            pass

        scheduler.schedule_once("任务1", handler)
        scheduler.schedule_once("任务2", handler)

        stats = scheduler.get_stats()

        assert stats["total_tasks"] == 2
        assert stats["running"] == False

    @pytest.mark.asyncio
    async def test_execute_with_timeout(self, scheduler):
        """测试执行超时"""
        async def slow_handler():
            await asyncio.sleep(10)
            return "done"

        task_id = scheduler.schedule_once("慢任务", slow_handler)

        # 设置短超时
        task = scheduler.get_task(task_id)
        task.timeout = 1

        result = await scheduler.run_once(task_id)

        assert result.success == False
        assert "超时" in result.error

    @pytest.mark.asyncio
    async def test_scheduler_no_reentrant_dispatch(self, scheduler):
        """同一任务不应被并发重入执行"""
        started = asyncio.Event()
        release = asyncio.Event()
        execution_counter = 0

        async def handler():
            nonlocal execution_counter
            execution_counter += 1
            started.set()
            await release.wait()
            return "done"

        task_id = scheduler.schedule_once("防重入任务", handler, delay_seconds=0)
        task = scheduler.get_task(task_id)
        task.next_run = datetime.now()

        await scheduler._check_and_execute()
        await started.wait()
        await scheduler._check_and_execute()

        await asyncio.sleep(0.1)
        release.set()
        await asyncio.sleep(0.1)

        assert execution_counter == 1
