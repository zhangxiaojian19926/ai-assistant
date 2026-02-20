#!/usr/bin/env python3
"""
Agent 核心测试
"""

import unittest
import asyncio

from src.agent.core import Agent, AgentState, Intent, Plan


class TestIntent(unittest.TestCase):
    """意图测试"""
    
    def test_intent_creation(self):
        """创建意图"""
        intent = Intent("你好", intent_type="greeting")
        
        self.assertEqual(intent.raw_input, "你好")
        self.assertEqual(intent.intent_type, "greeting")
        self.assertEqual(intent.confidence, 1.0)
    
    def test_intent_to_dict(self):
        """意图转字典"""
        intent = Intent("test", entities={"key": "value"})
        data = intent.to_dict()
        
        self.assertIn("raw_input", data)
        self.assertIn("entities", data)


class TestPlan(unittest.TestCase):
    """计划测试"""
    
    def test_plan_creation(self):
        """创建计划"""
        plan = Plan()
        
        self.assertEqual(len(plan.steps), 0)
        self.assertTrue(plan.is_complete())
    
    def test_plan_add_step(self):
        """添加步骤"""
        plan = Plan()
        plan.add_step("greet", {"name": "test"})
        
        self.assertEqual(len(plan.steps), 1)
        self.assertFalse(plan.is_complete())
    
    def test_plan_advance(self):
        """前进步骤"""
        plan = Plan()
        plan.add_step("step1")
        plan.add_step("step2")
        
        self.assertEqual(plan.current_step, 0)
        
        plan.advance()
        self.assertEqual(plan.current_step, 1)
        
        plan.advance()
        self.assertTrue(plan.is_complete())


class TestAgent(unittest.TestCase):
    """Agent 测试"""
    
    def setUp(self):
        """测试前准备"""
        self.agent = Agent("test_agent")
    
    def test_agent_init(self):
        """Agent 初始化"""
        self.assertEqual(self.agent.agent_id, "test_agent")
        self.assertEqual(self.agent.state, AgentState.IDLE)
        self.assertIsNotNone(self.agent.memory)
    
    def test_agent_status(self):
        """获取状态"""
        status = self.agent.get_status()
        
        self.assertIn("agent_id", status)
        self.assertIn("state", status)
        self.assertIn("total_requests", status)
    
    def test_agent_reset(self):
        """重置 Agent"""
        session_id = "session-test-reset"
        self.agent.memory.add_to_short_term(session_id, {"role": "user", "content": "test"})
        self.agent.reset(session_id)
        self.assertEqual(len(self.agent.memory.get_short_term(session_id)), 0)
        self.assertEqual(self.agent.state, AgentState.IDLE)
    
    # ========== 异步测试 ==========
    
    def test_perceive(self):
        """感知测试"""
        async def run():
            intent = await self.agent.perceive("帮我写一个 Python 爬虫")
            return intent
        
        intent = asyncio.run(run())
        
        self.assertEqual(intent.intent_type, "code_generate")
        self.assertIn("python", intent.entities.get("language", ""))
    
    def test_perceive_greeting(self):
        """感知问候"""
        async def run():
            return await self.agent.perceive("你好")
        
        intent = asyncio.run(run())
        self.assertEqual(intent.intent_type, "greeting")
    
    def test_plan_code_execute(self):
        """规划代码执行"""
        async def run():
            intent = Intent("执行代码", intent_type="code_execute", entities={"code": "print('hi')"})
            return await self.agent.plan(intent, "")
        
        plan = asyncio.run(run())
        
        self.assertEqual(len(plan.steps), 1)
        self.assertEqual(plan.steps[0]["action"], "execute_code")
    
    def test_execute_greet(self):
        """执行问候"""
        async def run():
            plan = Plan()
            plan.add_step("greet", {})
            return await self.agent.execute(plan)
        
        result = asyncio.run(run())
        
        self.assertIn("你好", result)
    
    def test_process_greeting(self):
        """处理问候"""
        async def run():
            return await self.agent.process("你好", session_id="s1")
        
        result = asyncio.run(run())
        
        self.assertIn("你好", result)
        self.assertEqual(self.agent.total_requests, 1)
        self.assertEqual(self.agent.success_requests, 1)
    
    def test_process_flow(self):
        """完整流程测试"""
        async def run():
            # 第一次请求
            result1 = await self.agent.process("你好", session_id="s1")
            
            # 第二次请求
            result2 = await self.agent.process("帮我写一个爬虫", session_id="s1")
            
            return result1, result2
        
        r1, r2 = asyncio.run(run())
        
        self.assertIn("你好", r1)
        self.assertIn("爬虫", r2)
        self.assertEqual(self.agent.total_requests, 2)

    def test_process_requires_session_id(self):
        """process 必须显式传入 session_id"""
        async def run():
            return await self.agent.process("你好", session_id="")

        with self.assertRaises(ValueError):
            asyncio.run(run())


class TestAgentState(unittest.TestCase):
    """Agent 状态测试"""
    
    def test_state_values(self):
        """状态值"""
        self.assertEqual(AgentState.IDLE.value, "idle")
        self.assertEqual(AgentState.PERCEIVING.value, "perceiving")
        self.assertEqual(AgentState.PLANNING.value, "planning")
        self.assertEqual(AgentState.EXECUTING.value, "executing")
        self.assertEqual(AgentState.LEARNING.value, "learning")


if __name__ == "__main__":
    unittest.main(verbosity=2)
