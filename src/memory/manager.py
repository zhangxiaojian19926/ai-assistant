"""
记忆管理器
整合短期、长期、工作记忆
"""

import json
import hashlib
from typing import List, Dict, Any, Optional
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class MemoryManager:
    """
    记忆管理器
    
    整合三种记忆类型：
    - 短期记忆：对话上下文
    - 长期记忆：向量存储
    - 工作记忆：任务状态
    """
    
    def __init__(
        self,
        short_term_capacity: int = 50,
        long_term_capacity: int = 10000
    ):
        """初始化记忆管理器"""
        self.short_term_capacity = short_term_capacity
        self.long_term_capacity = long_term_capacity
        
        # 内存存储（简化版，实际应使用 Redis/ChromaDB）
        self._short_term: Dict[str, List[dict]] = {}
        self._long_term: List[dict] = []
        self._working: Dict[str, dict] = {}
        
        logger.info("记忆管理器初始化完成")
    
    # ==================== 短期记忆 ====================
    
    def add_to_short_term(self, session_id: str, message: dict):
        """
        添加到短期记忆
        
        Args:
            session_id: 会话 ID
            message: 消息内容
        """
        if session_id not in self._short_term:
            self._short_term[session_id] = []
        
        # 添加时间戳
        message["timestamp"] = datetime.now().isoformat()
        
        self._short_term[session_id].append(message)
        
        # 限制容量
        if len(self._short_term[session_id]) > self.short_term_capacity:
            self._short_term[session_id] = self._short_term[session_id][-self.short_term_capacity:]
        
        logger.debug(f"短期记忆添加: {session_id}, 当前数量: {len(self._short_term[session_id])}")
    
    def get_short_term(self, session_id: str) -> List[dict]:
        """获取短期记忆"""
        return self._short_term.get(session_id, [])
    
    def clear_short_term(self, session_id: str):
        """清除短期记忆"""
        self._short_term.pop(session_id, None)
    
    # ==================== 长期记忆 ====================
    
    def store_to_long_term(self, content: str, metadata: dict = None) -> str:
        """
        存储到长期记忆
        
        Args:
            content: 内容
            metadata: 元数据
        
        Returns:
            记忆 ID
        """
        memory_id = hashlib.md5(f"{content}{datetime.now()}".encode()).hexdigest()[:12]
        
        memory = {
            "id": memory_id,
            "content": content,
            "metadata": metadata or {},
            "created_at": datetime.now().isoformat()
        }
        
        self._long_term.append(memory)
        
        # 限制容量
        if len(self._long_term) > self.long_term_capacity:
            self._long_term = self._long_term[-self.long_term_capacity:]
        
        logger.debug(f"长期记忆存储: {memory_id}")
        return memory_id
    
    def search_long_term(self, query: str, limit: int = 5) -> List[dict]:
        """
        搜索长期记忆（简单关键词匹配）
        
        实际应使用向量检索
        
        Args:
            query: 查询
            limit: 返回数量
        
        Returns:
            匹配的记忆列表
        """
        # 简单关键词匹配
        results = []
        query_lower = query.lower()
        
        for memory in self._long_term:
            if query_lower in memory["content"].lower():
                results.append(memory)
                if len(results) >= limit:
                    break
        
        return results
    
    # ==================== 工作记忆 ====================
    
    def set_working_memory(self, task_id: str, state: dict):
        """设置工作记忆"""
        state["updated_at"] = datetime.now().isoformat()
        self._working[task_id] = state
        logger.debug(f"工作记忆更新: {task_id}")
    
    def get_working_memory(self, task_id: str) -> Optional[dict]:
        """获取工作记忆"""
        return self._working.get(task_id)
    
    def clear_working_memory(self, task_id: str):
        """清除工作记忆"""
        self._working.pop(task_id, None)
    
    # ==================== 综合操作 ====================
    
    def remember(self, content: str, session_id: str = None, store_long_term: bool = False):
        """
        记住内容
        
        Args:
            content: 内容
            session_id: 会话 ID（短期记忆）
            store_long_term: 是否存储到长期记忆
        """
        # 存储到短期记忆
        if session_id:
            self.add_to_short_term(session_id, {
                "role": "user",
                "content": content
            })
        
        # 存储到长期记忆
        if store_long_term:
            self.store_to_long_term(content)
    
    def recall(self, query: str, session_id: str = None) -> dict:
        """
        回忆相关内容
        
        Args:
            query: 查询
            session_id: 会话 ID
        
        Returns:
            包含短期和长期记忆的结果
        """
        result = {
            "short_term": [],
            "long_term": []
        }
        
        # 获取短期记忆
        if session_id:
            result["short_term"] = self.get_short_term(session_id)
        
        # 搜索长期记忆
        result["long_term"] = self.search_long_term(query)
        
        return result
    
    def get_context(self, session_id: str, query: str = None) -> str:
        """
        获取上下文（用于 AI 生成）
        
        Args:
            session_id: 会话 ID
            query: 查询（用于检索长期记忆）
        
        Returns:
            格式化的上下文字符串
        """
        context_parts = []
        
        # 短期记忆
        short_term = self.get_short_term(session_id)
        if short_term:
            context_parts.append("=== 对话历史 ===")
            for msg in short_term[-10:]:  # 最近10条
                role = msg.get("role", "user")
                content = msg.get("content", "")
                context_parts.append(f"{role}: {content}")
        
        # 长期记忆
        if query:
            long_term = self.search_long_term(query, limit=3)
            if long_term:
                context_parts.append("\n=== 相关记忆 ===")
                for mem in long_term:
                    context_parts.append(f"- {mem['content']}")
        
        return "\n".join(context_parts)
    
    # ==================== 统计 ====================
    
    def stats(self) -> dict:
        """获取记忆统计"""
        return {
            "short_term_sessions": len(self._short_term),
            "short_term_total": sum(len(v) for v in self._short_term.values()),
            "long_term_count": len(self._long_term),
            "working_memory_count": len(self._working)
        }
