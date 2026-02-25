"""第一阶段安全测试 - TDD 模式"""
import asyncio
import threading
import pytest

from src.agent.core import Agent, Intent, MAX_USER_INPUT_LENGTH, Plan
from src.memory.manager import MemoryManager


def test_memory_manager_thread_safety():
    """测试 MemoryManager 多线程并发安全"""
    # 修复：设置足够大的 max_short_term 以容纳所有消息
    memory = MemoryManager(max_short_term=2000)
    session_id = "thread-safe-session"
    thread_count = 8
    per_thread_messages = 200
    start_barrier = threading.Barrier(thread_count)
    errors = []

    def worker(worker_id: int):
        try:
            start_barrier.wait(timeout=5)
            for i in range(per_thread_messages):
                memory.add_to_short_term(
                    session_id,
                    {"role": "user", "content": f"w{worker_id}-{i}"},
                )
                if i % 20 == 0:
                    _ = memory.get_short_term(session_id)
                    _ = memory.stats()
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(thread_count)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"thread worker errors: {errors}"
    messages = memory.get_short_term(session_id)
    stats = memory.stats()
    # 验证所有消息都被正确存储
    assert len(messages) == thread_count * per_thread_messages
    assert stats["short_term_sessions"] == 1
    assert stats["short_term_total"] == thread_count * per_thread_messages


def test_agent_concurrent_process():
    """测试 Agent 多协程并发 process"""
    class SlowTestAgent(Agent):
        async def perceive(self, user_input: str) -> Intent:
            await asyncio.sleep(0.01)
            return Intent(user_input, intent_type="greeting")

        async def plan(self, intent: Intent, context: str) -> Plan:
            await asyncio.sleep(0.01)
            plan = Plan()
            plan.add_step("greet", {})
            return plan

        async def execute(self, plan: Plan) -> str:
            await asyncio.sleep(0.01)
            return "ok"

        async def learn(self, input_text: str, output_text: str):
            await asyncio.sleep(0.005)

    agent = SlowTestAgent("concurrent-agent")
    session_id = "concurrent-session"
    request_count = 10

    async def run_concurrent():
        tasks = [
            agent.process(f"hello-{i}", session_id=session_id)
            for i in range(request_count)
        ]
        return await asyncio.gather(*tasks)

    results = asyncio.run(run_concurrent())

    assert results == ["ok"] * request_count
    assert agent.total_requests == request_count
    assert agent.success_requests == request_count
    assert len(agent.memory.get_short_term(session_id)) == request_count * 2


def test_input_validation():
    """测试输入校验"""
    agent = Agent("validation-agent")

    async def run_invalid_type():
        return await agent.process(123, session_id="s1")  # type: ignore

    async def run_too_long():
        return await agent.process("x" * (MAX_USER_INPUT_LENGTH + 1), session_id="s1")

    async def run_empty_session():
        return await agent.process("hello", session_id="")

    with pytest.raises(ValueError, match="user_input 必须是字符串"):
        asyncio.run(run_invalid_type())

    with pytest.raises(ValueError, match="长度不能超过"):
        asyncio.run(run_too_long())

    with pytest.raises(ValueError, match="session_id 不能为空"):
        asyncio.run(run_empty_session())


def test_memory_manager_stats_thread_safety():
    """测试 stats() 并发读取安全"""
    memory = MemoryManager()
    session_id = "stats-test"
    
    # 添加一些数据
    for i in range(100):
        memory.add_to_short_term(session_id, {"role": "user", "content": f"msg-{i}"})
    
    errors = []
    
    def reader():
        try:
            for _ in range(50):
                stats = memory.stats()
                assert "short_term_sessions" in stats
                assert "short_term_total" in stats
        except Exception as e:
            errors.append(e)
    
    threads = [threading.Thread(target=reader) for _ in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    
    assert not errors
