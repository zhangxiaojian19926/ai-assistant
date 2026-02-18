# Scheduler 模块文档

## 概述

任务调度器提供灵活的任务调度能力，支持一次性任务、间隔执行和 Cron 表达式。

## 功能

| 功能 | 方法 | 描述 |
|------|------|------|
| 一次性任务 | `schedule_once()` | 指定时间执行一次 |
| 间隔任务 | `schedule_interval()` | 按固定间隔执行 |
| Cron 任务 | `schedule_cron()` | 使用 Cron 表达式 |
| 取消任务 | `cancel()` | 取消任务 |
| 立即执行 | `run_once()` | 立即执行指定任务 |

## 任务类型

### 1. 一次性任务

```python
from src.scheduler import TaskScheduler

scheduler = TaskScheduler()

# 延迟 60 秒执行
task_id = scheduler.schedule_once(
    name="清理临时文件",
    handler=cleanup_temp_files,
    delay_seconds=60
)

# 指定时间执行
from datetime import datetime, timedelta

run_at = datetime.now() + timedelta(hours=2)
task_id = scheduler.schedule_once(
    name="发送报告",
    handler=send_report,
    run_at=run_at
)
```

### 2. 间隔任务

```python
# 每 30 秒执行一次
task_id = scheduler.schedule_interval(
    name="健康检查",
    handler=health_check,
    interval_seconds=30,
    start_now=True  # 立即开始
)
```

### 3. Cron 任务

```python
# 每天 9:00 执行
task_id = scheduler.schedule_cron(
    name="每日报告",
    handler=daily_report,
    cron_expression="0 9 * * *"
)

# 每小时执行
task_id = scheduler.schedule_cron(
    name="每小时任务",
    handler=hourly_task,
    cron_expression="0 * * * *"
)
```

## 使用示例

### 启动调度器

```python
import asyncio

async def main():
    scheduler = TaskScheduler()

    # 添加任务...

    # 启动调度器
    await scheduler.start()

    # 运行一段时间
    await asyncio.sleep(3600)

    # 停止调度器
    await scheduler.stop()

asyncio.run(main())
```

### 任务处理函数

```python
async def my_task(param1: str, param2: int):
    """任务处理函数"""
    print(f"执行任务: {param1}, {param2}")
    # ... 执行逻辑
    return {"status": "success"}

# 调度时传递参数
scheduler.schedule_once(
    name="测试任务",
    handler=my_task,
    delay_seconds=10,
    param1="hello",  # 传递给 handler
    param2=123
)
```

### 立即执行

```python
# 立即执行指定任务（不等待调度）
result = await scheduler.run_once(task_id)
print(f"执行结果: {result.success}")
```

### 取消任务

```python
# 取消任务
scheduler.cancel(task_id)
```

### 查看统计

```python
stats = scheduler.get_stats()
print(f"总任务数: {stats['total_tasks']}")
print(f"已完成: {stats['completed_total']}")
print(f"错误数: {stats['errors_total']}")
```

## Cron 表达式

格式：`分 时 日 月 周`

| 表达式 | 描述 |
|--------|------|
| `0 9 * * *` | 每天 9:00 |
| `*/5 * * * *` | 每 5 分钟 |
| `0 */2 * * *` | 每 2 小时 |
| `0 9 * * 1` | 每周一 9:00 |
| `0 9 1 * *` | 每月 1 号 9:00 |

## 返回结构

### TaskResult

```python
@dataclass
class TaskResult:
    task_id: str        # 任务 ID
    success: bool       # 是否成功
    result: Any         # 返回结果
    error: str          # 错误信息
    duration: float     # 执行时长
    started_at: datetime
    completed_at: datetime
```

## 配置

任务可以配置以下参数：

- `max_retries`: 最大重试次数（默认 3）
- `retry_delay`: 重试延迟秒数（默认 5）
- `timeout`: 超时秒数（默认 300）
