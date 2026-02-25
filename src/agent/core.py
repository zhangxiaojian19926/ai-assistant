"""
Agent 核心模块
感知 → 规划 → 执行 → 学习
"""

import asyncio
from typing import Optional, Dict, Any, List
from enum import Enum
import logging
import json
import threading

from src.memory.manager import MemoryManager
from src.observability.otel_compat import get_tracer as get_otel_tracer, safe_set_attribute, mark_span_ok, mark_span_error
try:
    from src.skills.registry import SkillRegistry
except Exception as e:  # pragma: no cover - 仅用于优雅降级
    SkillRegistry = None
    _SKILL_REGISTRY_IMPORT_ERROR = e
else:
    _SKILL_REGISTRY_IMPORT_ERROR = None

logger = logging.getLogger(__name__)
_TRACER = get_otel_tracer(__name__)
MAX_USER_INPUT_LENGTH = 10000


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
    
    def __init__(self, agent_id: str = "default", memory: Optional[MemoryManager] = None):
        """初始化 Agent"""
        self.agent_id = agent_id
        self.state = AgentState.IDLE
        self.memory = memory or MemoryManager()
        self.skill_registry = None
        self.skills = {}  # 向后兼容：保留原有技能字典

        if SkillRegistry is None:
            logger.warning(f"SkillRegistry 导入失败，使用兼容模式: {_SKILL_REGISTRY_IMPORT_ERROR}")
        else:
            try:
                self.skill_registry = SkillRegistry()
                self.skills = self.skill_registry.skills
                logger.info("SkillRegistry 初始化成功，启用统一技能编排")
            except Exception as e:
                logger.warning(f"SkillRegistry 初始化失败，使用兼容模式: {e}")
        
        # 统计
        self.total_requests = 0
        self.success_requests = 0
        self._state_lock = threading.RLock()
        
        logger.info(f"Agent 初始化完成: {self.agent_id}")

    def _set_state(self, state: AgentState):
        with self._state_lock:
            self.state = state
    
    # ==================== 核心流程 ====================
    
    async def process(self, user_input: str, session_id: str) -> str:
        """
        处理用户输入
        
        Args:
            user_input: 用户输入
            session_id: 会话 ID（显式传入）
        
        Returns:
            响应结果
        """
        with _TRACER.start_as_current_span("agent.process") as span:
            safe_set_attribute(span, "agent.id", self.agent_id)
            safe_set_attribute(span, "session.id", session_id or "")
            safe_set_attribute(span, "user_input.type", type(user_input).__name__)
            if isinstance(user_input, str):
                safe_set_attribute(span, "user_input.length", len(user_input))

            try:
                if not session_id:
                    raise ValueError("session_id 不能为空")
                if not isinstance(user_input, str):
                    logger.warning("非法 user_input 类型: %s", type(user_input).__name__)
                    raise ValueError("user_input 必须是字符串")
                if len(user_input) > MAX_USER_INPUT_LENGTH:
                    logger.warning("user_input 超长: length=%s limit=%s", len(user_input), MAX_USER_INPUT_LENGTH)
                    raise ValueError(f"user_input 长度不能超过 {MAX_USER_INPUT_LENGTH} 字符")
            except ValueError as e:
                mark_span_error(span, e)
                raise

            with self._state_lock:
                self.total_requests += 1
                safe_set_attribute(span, "agent.total_requests", self.total_requests)
            
            try:
                # 1. 感知
                self._set_state(AgentState.PERCEIVING)
                intent = await self.perceive(user_input)
                safe_set_attribute(span, "agent.intent_type", intent.intent_type)
                logger.info(f"感知意图: {intent.intent_type}")
                
                # 2. 检索记忆
                context = self.memory.get_context(session_id, query=user_input)
                safe_set_attribute(span, "agent.context_length", len(context) if isinstance(context, str) else 0)
                
                # 3. 规划
                self._set_state(AgentState.PLANNING)
                plan = await self.plan(intent, context)
                safe_set_attribute(span, "agent.plan_steps", len(plan.steps))
                logger.info(f"制定计划: {len(plan.steps)} 步")
                
                # 4. 执行
                self._set_state(AgentState.EXECUTING)
                result = await self.execute(plan)
                logger.info(f"执行完成")
                
                # 5. 学习
                self._set_state(AgentState.LEARNING)
                await self.learn(user_input, result)
                
                # 6. 记录对话
                self.memory.add_to_short_term(session_id, {
                    "role": "user",
                    "content": user_input
                })
                self.memory.add_to_short_term(session_id, {
                    "role": "assistant",
                    "content": result
                })
                
                with self._state_lock:
                    self.success_requests += 1
                    self.state = AgentState.IDLE
                    safe_set_attribute(span, "agent.success_requests", self.success_requests)

                safe_set_attribute(span, "agent.success", True)
                safe_set_attribute(span, "agent.result_length", len(result))
                mark_span_ok(span)
                return result
            
            except Exception as e:
                safe_set_attribute(span, "agent.success", False)
                self._set_state(AgentState.ERROR)
                mark_span_error(span, e)
                logger.error(f"处理失败: {e}")
                return "抱歉，处理请求时出错"
    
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
        action_to_skill = {
            "execute_code": "code_execute",
            "generate_code": "code_generate",
            "answer_question": "qa",
        }
        skill_name = action_to_skill.get(action)

        if self.skill_registry and skill_name:
            if self.skill_registry.has(skill_name):
                logger.debug(f"通过 SkillRegistry 执行动作: action={action}, skill={skill_name}")
                try:
                    result = await self.skill_registry.call(skill_name, **params)
                    if result.success:
                        return result.output
                    logger.warning(
                        f"技能调用失败，降级到兼容实现: skill={skill_name}, error={result.error}"
                    )
                except Exception as e:
                    logger.error(
                        f"SkillRegistry 调用异常，降级到兼容实现: action={action}, error={e}"
                    )
            else:
                logger.info(f"SkillRegistry 中未找到技能，降级到兼容实现: {skill_name}")

        return self._execute_action_legacy(action, params)

    def _execute_action_legacy(self, action: str, params: dict) -> str:
        """兼容模式下的动作执行"""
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

        if self.skill_registry:
            try:
                if hasattr(skill, "name") and skill.name != name:
                    logger.warning(
                        f"注册名与技能名不一致: register_name={name}, skill_name={skill.name}"
                    )
                self.skill_registry.register(skill)
                self.skills = self.skill_registry.skills
            except Exception as e:
                logger.warning(f"注册到 SkillRegistry 失败，仅保留兼容字典注册: {e}")

        logger.info(f"技能注册: {name}")
    
    # ==================== 状态查询 ====================
    
    def get_status(self) -> dict:
        """获取状态"""
        with self._state_lock:
            state = self.state.value
            total_requests = self.total_requests
            success_requests = self.success_requests
        return {
            "agent_id": self.agent_id,
            "state": state,
            "total_requests": total_requests,
            "success_requests": success_requests,
            "success_rate": success_requests / max(1, total_requests),
            "memory_stats": self.memory.stats()
        }
    
    def reset(self, session_id: str):
        """重置 Agent"""
        self.memory.clear_short_term(session_id)
        self._set_state(AgentState.IDLE)
        logger.info("Agent 已重置")
