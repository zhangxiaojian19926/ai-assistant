"""
任务调度器
"""

from typing import Optional, List, Dict, Any, Callable, Awaitable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import asyncio
import logging
import uuid
import croniter

logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class TaskType(Enum):
    """任务类型"""
    ONCE = "once"          # 一次性
    INTERVAL = "interval"  # 间隔执行
    CRON = "cron"          # Cron 表达式


@dataclass
class Task:
    """任务定义"""
    id: str
    name: str
    handler: Callable[..., Awaitable[Any]]
    task_type: TaskType = TaskType.ONCE
    status: TaskStatus = TaskStatus.PENDING

    # 调度配置
    schedule: Optional[str] = None  # Cron 表达式
    interval_seconds: Optional[int] = None  # 间隔秒数
    run_at: Optional[datetime] = None  # 指定时间

    # 执行配置
    max_retries: int = 3
    retry_delay: int = 5  # 秒
    timeout: int = 300  # 秒

    # 执行记录
    last_run: Optional[datetime] = None
    next_run: Optional[datetime] = None
    run_count: int = 0
    error_count: int = 0
    last_error: Optional[str] = None

    # 元数据
    created_at: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TaskResult:
    """任务执行结果"""
    task_id: str
    success: bool
    result: Any = None
    error: Optional[str] = None
    duration: float = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class TaskScheduler:
    """
    任务调度器

    支持：
    - 一次性任务
    - 间隔执行
    - Cron 表达式
    """

    def __init__(self):
        """初始化调度器"""
        self.tasks: Dict[str, Task] = {}
        self.running: bool = False
        self._scheduler_task: Optional[asyncio.Task] = None
        self._max_concurrent: int = 10
        self._semaphore: asyncio.Semaphore = asyncio.Semaphore(self._max_concurrent)
        self._task_locks: Dict[str, asyncio.Lock] = {}
        self._dispatch_lock: asyncio.Lock = asyncio.Lock()

        logger.info("任务调度器初始化")

    def schedule_once(
        self,
        name: str,
        handler: Callable[..., Awaitable[Any]],
        run_at: datetime = None,
        delay_seconds: int = None,
        **kwargs
    ) -> str:
        """
        调度一次性任务

        Args:
            name: 任务名称
            handler: 处理函数
            run_at: 执行时间
            delay_seconds: 延迟秒数
            **kwargs: 传递给 handler 的参数

        Returns:
            任务 ID
        """
        task_id = str(uuid.uuid4())[:8]

        if delay_seconds:
            run_at = datetime.now() + timedelta(seconds=delay_seconds)

        task = Task(
            id=task_id,
            name=name,
            handler=handler,
            task_type=TaskType.ONCE,
            run_at=run_at,
            next_run=run_at,  # 设置下次执行时间
            metadata=kwargs
        )

        self.tasks[task_id] = task
        self._task_locks[task_id] = asyncio.Lock()
        logger.info(f"调度一次性任务: {name} (id={task_id})")

        return task_id

    def schedule_interval(
        self,
        name: str,
        handler: Callable[..., Awaitable[Any]],
        interval_seconds: int,
        start_now: bool = False,
        **kwargs
    ) -> str:
        """
        调度间隔任务

        Args:
            name: 任务名称
            handler: 处理函数
            interval_seconds: 间隔秒数
            start_now: 是否立即开始
            **kwargs: 传递给 handler 的参数

        Returns:
            任务 ID
        """
        task_id = str(uuid.uuid4())[:8]

        task = Task(
            id=task_id,
            name=name,
            handler=handler,
            task_type=TaskType.INTERVAL,
            interval_seconds=interval_seconds,
            next_run=datetime.now() if start_now else None,
            metadata=kwargs
        )

        self.tasks[task_id] = task
        self._task_locks[task_id] = asyncio.Lock()
        logger.info(f"调度间隔任务: {name} (id={task_id}, interval={interval_seconds}s)")

        return task_id

    def schedule_cron(
        self,
        name: str,
        handler: Callable[..., Awaitable[Any]],
        cron_expression: str,
        **kwargs
    ) -> str:
        """
        调度 Cron 任务

        Args:
            name: 任务名称
            handler: 处理函数
            cron_expression: Cron 表达式 (如 "0 9 * * *" 每天9点)
            **kwargs: 传递给 handler 的参数

        Returns:
            任务 ID
        """
        task_id = str(uuid.uuid4())[:8]

        # 计算下次执行时间
        try:
            cron = croniter.croniter(cron_expression, datetime.now())
            next_run = cron.get_next(datetime)
        except Exception as e:
            logger.error(f"无效的 Cron 表达式: {cron_expression}, {e}")
            raise ValueError(f"无效的 Cron 表达式: {cron_expression}")

        task = Task(
            id=task_id,
            name=name,
            handler=handler,
            task_type=TaskType.CRON,
            schedule=cron_expression,
            next_run=next_run,
            metadata=kwargs
        )

        self.tasks[task_id] = task
        self._task_locks[task_id] = asyncio.Lock()
        logger.info(f"调度 Cron 任务: {name} (id={task_id}, cron={cron_expression})")

        return task_id

    def cancel(self, task_id: str) -> bool:
        """
        取消任务

        Args:
            task_id: 任务 ID

        Returns:
            是否成功
        """
        if task_id not in self.tasks:
            return False

        task = self.tasks[task_id]
        task.status = TaskStatus.CANCELLED
        del self.tasks[task_id]
        self._task_locks.pop(task_id, None)

        logger.info(f"取消任务: {task.name} (id={task_id})")
        return True

    def get_task(self, task_id: str) -> Optional[Task]:
        """获取任务"""
        return self.tasks.get(task_id)

    def list_tasks(self, status: TaskStatus = None) -> List[Task]:
        """
        列出任务

        Args:
            status: 过滤状态

        Returns:
            任务列表
        """
        tasks = list(self.tasks.values())

        if status:
            tasks = [t for t in tasks if t.status == status]

        return tasks

    async def start(self):
        """启动调度器"""
        if self.running:
            logger.warning("调度器已在运行")
            return

        self.running = True
        self._scheduler_task = asyncio.create_task(self._run_scheduler())

        logger.info("调度器启动")

    async def stop(self):
        """停止调度器"""
        self.running = False

        if self._scheduler_task:
            self._scheduler_task.cancel()
            try:
                await self._scheduler_task
            except asyncio.CancelledError:
                pass

        logger.info("调度器停止")

    async def _run_scheduler(self):
        """调度循环"""
        while self.running:
            try:
                await self._check_and_execute()
                await asyncio.sleep(1)  # 每秒检查一次

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"调度循环错误: {e}")
                await asyncio.sleep(5)

    async def _check_and_execute(self):
        """检查并执行到期任务"""
        now = datetime.now()

        for task in list(self.tasks.values()):
            async with self._dispatch_lock:
                if task.status in (TaskStatus.CANCELLED, TaskStatus.RUNNING, TaskStatus.FAILED):
                    continue

                if task.next_run and task.next_run <= now:
                    # 调度时原子置位，防止并发重入
                    task.status = TaskStatus.RUNNING
                    asyncio.create_task(self._execute_task_with_limit(task))

    async def _execute_task_with_limit(self, task: Task):
        """使用信号量限制执行"""
        task_lock = self._task_locks.setdefault(task.id, asyncio.Lock())
        async with task_lock:
            async with self._semaphore:
                await self._execute_task(task)

    async def _execute_task(self, task: Task) -> TaskResult:
        """
        执行任务

        Args:
            task: 任务

        Returns:
            执行结果
        """
        import time

        started_at = datetime.now()
        start_time = time.time()

        logger.info(f"执行任务: {task.name} (id={task.id})")

        try:
            # 执行（带超时）
            result = await asyncio.wait_for(
                task.handler(**task.metadata),
                timeout=task.timeout
            )

            duration = time.time() - start_time
            task.status = TaskStatus.COMPLETED
            task.last_run = started_at
            task.run_count += 1

            # 计算下次执行时间
            self._calculate_next_run(task)
            if task.task_type != TaskType.ONCE:
                task.status = TaskStatus.PENDING

            logger.info(f"任务完成: {task.name} (duration={duration:.2f}s)")

            return TaskResult(
                task_id=task.id,
                success=True,
                result=result,
                duration=duration,
                started_at=started_at,
                completed_at=datetime.now()
            )

        except asyncio.TimeoutError:
            error = f"任务超时 ({task.timeout}s)"
            task.status = TaskStatus.FAILED
            task.error_count += 1
            task.last_error = error

            logger.error(f"任务超时: {task.name}")

            return TaskResult(
                task_id=task.id,
                success=False,
                error=error,
                duration=time.time() - start_time,
                started_at=started_at
            )

        except Exception as e:
            error = str(e)
            task.status = TaskStatus.FAILED
            task.error_count += 1
            task.last_error = error

            logger.error(f"任务失败: {task.name}, {error}")

            return TaskResult(
                task_id=task.id,
                success=False,
                error=error,
                duration=time.time() - start_time,
                started_at=started_at
            )

        finally:
            # 如果是一次性任务，完成后移除
            if task.task_type == TaskType.ONCE and task.status == TaskStatus.COMPLETED:
                self.tasks.pop(task.id, None)
                self._task_locks.pop(task.id, None)

    def _calculate_next_run(self, task: Task):
        """计算下次执行时间"""
        now = datetime.now()

        if task.task_type == TaskType.INTERVAL:
            task.next_run = now + timedelta(seconds=task.interval_seconds)

        elif task.task_type == TaskType.CRON:
            try:
                cron = croniter.croniter(task.schedule, now)
                task.next_run = cron.get_next(datetime)
            except:
                pass

        else:
            task.next_run = None

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        return {
            "running": self.running,
            "total_tasks": len(self.tasks),
            "pending": len([t for t in self.tasks.values() if t.status == TaskStatus.PENDING]),
            "running_count": len([t for t in self.tasks.values() if t.status == TaskStatus.RUNNING]),
            "completed_total": sum(t.run_count for t in self.tasks.values()),
            "errors_total": sum(t.error_count for t in self.tasks.values())
        }

    async def run_once(self, task_id: str) -> TaskResult:
        """
        立即执行任务

        Args:
            task_id: 任务 ID

        Returns:
            执行结果
        """
        task = self.get_task(task_id)
        if not task:
            return TaskResult(
                task_id=task_id,
                success=False,
                error="任务不存在"
            )

        if task.status == TaskStatus.RUNNING:
            return TaskResult(
                task_id=task_id,
                success=False,
                error="任务正在运行"
            )

        task.status = TaskStatus.RUNNING
        return await self._execute_task(task)
