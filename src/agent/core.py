"""
Agent 核心模块
感知 → 规划 → 执行 → 学习
"""

import asyncio
from typing import Optional, Dict, Any, List
from enum import Enum
from datetime import datetime
import logging
import json
import random

from src.memory.manager import MemoryManager

logger = logging.getLogger(__name__)


class AgentState(Enum):
    """Agent 状态"""
    IDLE = "idle"
    PERCEIVING = "perceiving"
    PLANNING = "planning"
    EXECUTING = "executing"
    LEARNING = "learning"
    ERROR = "error"


class Intent:
    """意图"""
    
    def __init__(self, raw_input: str, intent_type: str = "unknown", entities: dict = None):
        self.raw_input = raw_input
        self.intent_type = intent_type
        self.entities = entities or {}
        self.confidence = 1.0
    
    def to_dict(self) -> dict:
        return {
            "raw_input": self.raw_input,
            "intent_type": self.intent_type,
            "entities": self.entities,
            "confidence": self.confidence
        }


class Plan:
    """执行计划"""
    
    def __init__(self, steps: List[dict] = None):
        self.steps = steps or []
        self.current_step = 0
    
    def add_step(self, action: str, params: dict = None):
        """添加步骤"""
        self.steps.append({
            "action": action,
            "params": params or {},
            "status": "pending"
        })
    
    def get_current_step(self) -> Optional[dict]:
        """获取当前步骤"""
        if self.current_step < len(self.steps):
            return self.steps[self.current_step]
        return None
    
    def advance(self):
        """前进到下一步"""
        self.current_step += 1
    
    def is_complete(self) -> bool:
        """是否完成"""
        return self.current_step >= len(self.steps)
    
    def to_dict(self) -> dict:
        return {
            "steps": self.steps,
            "current_step": self.current_step,
            "is_complete": self.is_complete()
        }


class Agent:
    """
    Agent 核心
    
    职责：协调各模块完成用户请求
    
    工作流程：
    1. 感知：理解用户意图
    2. 检索：查询相关记忆
    3. 规划：制定执行计划
    4. 执行：调用技能
    5. 学习：存储经验
    """
    
    def __init__(self, agent_id: str = "default"):
        """初始化 Agent"""
        self.agent_id = agent_id
        self.state = AgentState.IDLE
        self.memory = MemoryManager()
        self.skills = {}  # 技能注册表（后续实现）
        self.session_id = self._generate_session_id()
        
        # 统计
        self.total_requests = 0
        self.success_requests = 0
        
        logger.info(f"Agent 初始化完成: {self.agent_id}")
    
    def _generate_session_id(self) -> str:
        """生成唯一的会话 ID"""
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        random_suffix = random.randint(1000, 9999)
        return f"session_{timestamp}_{random_suffix}"
    
    # ==================== 核心流程 ====================
    
    async def process(self, user_input: str) -> str:
        """
        处理用户输入
        
        Args:
            user_input: 用户输入
        
        Returns:
            响应结果
        """
        self.total_requests += 1
        
        try:
            # 1. 感知
            self.state = AgentState.PERCEIVING
            intent = await self.perceive(user_input)
            logger.info(f"感知意图: {intent.intent_type}")
            
            # 2. 检索记忆
            context = self.memory.get_context(self.session_id, query=user_input)
            
            # 3. 规划
            self.state = AgentState.PLANNING
            plan = await self.plan(intent, context)
            logger.info(f"制定计划: {len(plan.steps)} 步")
            
            # 4. 执行
            self.state = AgentState.EXECUTING
            result = await self.execute(plan)
            logger.info(f"执行完成")
            
            # 5. 学习
            self.state = AgentState.LEARNING
            await self.learn(user_input, result)
            
            # 6. 记录对话
            self.memory.add_to_short_term(self.session_id, {
                "role": "user",
                "content": user_input
            })
            self.memory.add_to_short_term(self.session_id, {
                "role": "assistant",
                "content": result
            })
            
            self.success_requests += 1
            self.state = AgentState.IDLE
            return result
        
        except Exception as e:
            self.state = AgentState.ERROR
            logger.error(f"处理失败: {e}")
            return f"抱歉，处理请求时出错: {str(e)}"
    
    # ==================== 感知 ====================
    
    async def perceive(self, user_input: str) -> Intent:
        """
        感知：理解用户意图
        
        Args:
            user_input: 用户输入
        
        Returns:
            意图对象
        """
        # 简单意图识别（实际应使用 NLU 模型）
        intent_type = self._classify_intent(user_input)
        entities = self._extract_entities(user_input)
        
        return Intent(
            raw_input=user_input,
            intent_type=intent_type,
            entities=entities
        )
    
    def _classify_intent(self, text: str) -> str:
        """分类意图"""
        text_lower = text.lower()
        
        # 执行代码
        if any(kw in text_lower for kw in ["执行", "运行", "execute", "run"]):
            return "code_execute"
        
        # 生成代码
        if any(kw in text_lower for kw in ["生成", "写", "generate", "write", "帮我写"]):
            return "code_generate"
        
        # 问答
        if any(kw in text_lower for kw in ["什么是", "怎么", "如何", "为什么", "?", "？"]):
            return "qa"
        
        # 闲聊
        if any(kw in text_lower for kw in ["你好", "hello", "hi", "早上好"]):
            return "greeting"
        
        return "general"
    
    def _extract_entities(self, text: str) -> dict:
        """提取实体"""
        entities = {}
        
        # 提取代码
        if "```" in text:
            start = text.find("```") + 3
            end = text.find("```", start)
            if end > start:
                entities["code"] = text[start:end].strip()
        
        # 提取语言
        for lang in ["python", "java", "javascript", "go", "rust"]:
            if lang in text.lower():
                entities["language"] = lang
                break
        
        return entities
    
    # ==================== 规划 ====================
    
    async def plan(self, intent: Intent, context: str) -> Plan:
        """
        规划：制定执行计划
        
        Args:
            intent: 意图
            context: 上下文
        
        Returns:
            执行计划
        """
        plan = Plan()
        
        if intent.intent_type == "code_execute":
            plan.add_step("execute_code", {"code": intent.entities.get("code", intent.raw_input)})
        
        elif intent.intent_type == "code_generate":
            plan.add_step("generate_code", {
                "description": intent.raw_input,
                "language": intent.entities.get("language", "python")
            })
        
        elif intent.intent_type == "qa":
            plan.add_step("answer_question", {"question": intent.raw_input})
        
        elif intent.intent_type == "greeting":
            plan.add_step("greet", {})
        
        else:
            plan.add_step("chat", {"message": intent.raw_input})
        
        return plan
    
    # ==================== 执行 ====================
    
    async def execute(self, plan: Plan) -> str:
        """
        执行：执行计划
        
        Args:
            plan: 执行计划
        
        Returns:
            执行结果
        """
        results = []
        
        while not plan.is_complete():
            step = plan.get_current_step()
            if not step:
                break
            
            action = step["action"]
            params = step["params"]
            
            logger.debug(f"执行步骤: {action}")
            
            # 调用技能
            result = await self._execute_action(action, params)
            results.append(result)
            
            # 前进
            plan.advance()
        
        return "\n".join(results) if results else "执行完成"
    
    async def _execute_action(self, action: str, params: dict) -> str:
        """执行单个动作"""
        # 这里应该调用技能系统
        # 目前使用简单实现
        
        if action == "greet":
            return "你好！我是 AI 助手，有什么可以帮助你的？"
        
        elif action == "chat":
            return f"我理解你说的是：{params.get('message', '')}"
        
        elif action == "answer_question":
            # 简单问答（后续接入 RAG）
            return f"关于「{params.get('question', '')}」的问题，我正在思考..."
        
        elif action == "execute_code":
            # 代码执行（后续接入沙箱）
            return f"执行代码: {params.get('code', '')[:50]}..."
        
        elif action == "generate_code":
            # 代码生成（后续接入 AI）
            return f"生成 {params.get('language', 'python')} 代码: {params.get('description', '')}"
        
        else:
            return f"未知动作: {action}"
    
    # ==================== 学习 ====================
    
    async def learn(self, input_text: str, output_text: str):
        """
        学习：存储经验
        
        Args:
            input_text: 输入
            output_text: 输出
        """
        # 存储有价值的对话到长期记忆
        if len(input_text) > 10 and len(output_text) > 10:
            self.memory.store_to_long_term(
                f"Q: {input_text}\nA: {output_text}",
                {"type": "conversation"}
            )
            logger.debug("学习：存储对话经验")
    
    # ==================== 技能注册 ====================
    
    def register_skill(self, name: str, skill):
        """注册技能"""
        self.skills[name] = skill
        logger.info(f"技能注册: {name}")
    
    # ==================== 状态查询 ====================
    
    def get_status(self) -> dict:
        """获取状态"""
        return {
            "agent_id": self.agent_id,
            "state": self.state.value,
            "session_id": self.session_id,
            "total_requests": self.total_requests,
            "success_requests": self.success_requests,
            "success_rate": self.success_requests / max(1, self.total_requests),
            "memory_stats": self.memory.stats()
        }
    
    def reset(self):
        """重置 Agent"""
        self.memory.clear_short_term(self.session_id)
        self.session_id = self._generate_session_id()
        self.state = AgentState.IDLE
        logger.info("Agent 已重置")
