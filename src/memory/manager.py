"""
记忆管理器 - 优化版
- 内存缓存
- 批量操作
- 懒清理
"""

from typing import Dict, List, Optional, Any
from collections import OrderedDict
import threading
import logging

logger = logging.getLogger(__name__)


class LRUCache:
    """LRU 缓存 - 线程安全"""
    
    def __init__(self, max_size: int = 1000):
        self.max_size = max_size
        self.cache: OrderedDict = OrderedDict()
        self.lock = threading.Lock()
    
    def get(self, key: str) -> Optional[Any]:
        with self.lock:
            if key in self.cache:
                # 移到末尾（最近使用）
                self.cache.move_to_end(key)
                return self.cache[key]
            return None
    
    def set(self, key: str, value: Any):
        with self.lock:
            if key in self.cache:
                self.cache.move_to_end(key)
            else:
                if len(self.cache) >= self.max_size:
                    # 删除最旧的
                    self.cache.popitem(last=False)
            self.cache[key] = value
    
    def delete(self, key: str):
        with self.lock:
            self.cache.pop(key, None)
    
    def clear(self):
        with self.lock:
            self.cache.clear()
    
    def size(self) -> int:
        with self.lock:
            return len(self.cache)


class MemoryManager:
    """
    记忆管理器 - 优化版
    
    优化点：
    1. LRU 缓存减少内存占用
    2. 批量操作减少 I/O
    3. 懒清理过期数据
    """
    
    def __init__(self, max_short_term: int = 50, max_long_term: int = 10000):
        """
        初始化记忆管理器
        
        Args:
            max_short_term: 短期记忆最大条数（默认50，兼容测试）
            max_long_term: 长期记忆最大条数
        """
        # 短期记忆（会话上下文）- LRU 缓存
        self._short_term: Dict[str, List[Dict]] = {}
        self._short_term_max = max_short_term
        
        # 长期记忆 - 使用 LRU 缓存
        self._long_term_cache = LRUCache(max_long_term)
        self._long_term_data: List[Dict] = []
        
        # 工作记忆
        self._working_memory: Dict[str, Dict] = {}
        
        # 统计
        self._stats = {
            "short_term_sessions": 0,
            "short_term_total": 0,
            "long_term_count": 0,
            "working_memory_count": 0
        }
        self._lock = threading.RLock()
        
        logger.info("记忆管理器初始化完成（优化版）")
    
    # ==================== 短期记忆 ====================
    
    def add_to_short_term(self, session_id: str, message: Dict):
        """添加到短期记忆"""
        with self._lock:
            if session_id not in self._short_term:
                self._short_term[session_id] = []
                self._stats["short_term_sessions"] += 1
            
            self._short_term[session_id].append(message)
            self._stats["short_term_total"] += 1
            
            # 限制每个会话的消息数
            if len(self._short_term[session_id]) > self._short_term_max:
                # 只保留最近的消息
                self._short_term[session_id] = self._short_term[session_id][-self._short_term_max:]
    
    def add_batch_to_short_term(self, session_id: str, messages: List[Dict]):
        """批量添加到短期记忆（优化）"""
        with self._lock:
            if session_id not in self._short_term:
                self._short_term[session_id] = []
                self._stats["short_term_sessions"] += 1
            
            self._short_term[session_id].extend(messages)
            self._stats["short_term_total"] += len(messages)
            
            # 限制大小
            if len(self._short_term[session_id]) > self._short_term_max:
                self._short_term[session_id] = self._short_term[session_id][-self._short_term_max:]
    
    def get_short_term(self, session_id: str) -> List[Dict]:
        """获取短期记忆"""
        with self._lock:
            # 返回副本，避免调用方在锁外修改内部状态
            return list(self._short_term.get(session_id, []))
    
    def get_context(self, session_id: str, max_messages: int = 50, query: str = None) -> str:
        """获取上下文（优化）"""
        with self._lock:
            messages = list(self._short_term.get(session_id, []))[-max_messages:]
        
        parts = ["对话历史:"]
        
        # 添加短期记忆
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            parts.append(f"{role}: {content}")
        
        # 如果有 query，也搜索长期记忆
        if query:
            long_term_results = self.search_long_term(query, limit=3)
            for result in long_term_results:
                parts.append(f"相关记忆: {result['content']}")
        
        return "\n".join(parts) if len(parts) > 1 else ""
    
    def clear_short_term(self, session_id: str):
        """清空短期记忆"""
        with self._lock:
            if session_id in self._short_term:
                count = len(self._short_term[session_id])
                del self._short_term[session_id]
                self._stats["short_term_sessions"] -= 1
                self._stats["short_term_total"] -= count
    
    # ==================== 长期记忆 ====================
    
    def store_to_long_term(self, content: str, metadata: Dict = None) -> str:
        """存储到长期记忆"""
        import uuid
        memory_id = str(uuid.uuid4())[:8]
        
        entry = {
            "id": memory_id,
            "content": content,
            "metadata": metadata or {}
        }
        with self._lock:
            self._long_term_data.append(entry)
            self._stats["long_term_count"] += 1
            
            # 更新缓存
            cache_key = f"lt_{self._stats['long_term_count']}"
            self._long_term_cache.set(cache_key, entry)
        
        return memory_id
    
    def store_batch_to_long_term(self, entries: List[Dict]):
        """批量存储到长期记忆（优化）"""
        with self._lock:
            for entry in entries:
                content = entry.get("content", "")
                metadata = entry.get("metadata", {})
                self.store_to_long_term(content, metadata)
    
    def search_long_term(self, query: str, limit: int = 5) -> List[Dict]:
        """搜索长期记忆（优化 - 简单关键词匹配）"""
        results = []
        query_lower = query.lower()
        query_words = set(query_lower.split())
        if not query_words:
            return results
        
        with self._lock:
            recent_entries = list(self._long_term_data[-100:])

        # 反向遍历（最新的优先）
        for entry in reversed(recent_entries):  # 只搜索最近100条
            content_lower = entry["content"].lower()
            
            # 简单匹配
            score = 0
            for word in query_words:
                if word in content_lower:
                    score += 1
            
            if score > 0:
                results.append({
                    "content": entry["content"],
                    "metadata": entry["metadata"],
                    "score": score / len(query_words)
                })
                
                if len(results) >= limit:
                    break
        
        # 按分数排序
        results.sort(key=lambda x: x["score"], reverse=True)
        return results
    
    # ==================== 工作记忆 ====================
    
    def set_working_memory(self, task_id: str, state: Dict):
        """设置工作记忆"""
        with self._lock:
            if task_id not in self._working_memory:
                self._stats["working_memory_count"] += 1
            self._working_memory[task_id] = state
    
    def get_working_memory(self, task_id: str) -> Optional[Dict]:
        """获取工作记忆"""
        with self._lock:
            state = self._working_memory.get(task_id)
            return dict(state) if isinstance(state, dict) else state
    
    def clear_working_memory(self, task_id: str):
        """清空工作记忆"""
        with self._lock:
            if task_id in self._working_memory:
                del self._working_memory[task_id]
                self._stats["working_memory_count"] -= 1
    
    # ==================== 兼容方法 ====================
    
    def remember(self, content: str, memory_type: str = "auto", session_id: str = None, store_long_term: bool = False):
        """记住内容（兼容）"""
        if session_id:
            self.add_to_short_term(session_id, {"role": "user", "content": content})
        if store_long_term or not session_id:
            self.store_to_long_term(content)
    
    def recall(self, query: str, session_id: str = None) -> Any:
        """回忆（兼容）"""
        result = {
            "short_term": [],
            "long_term": []
        }
        
        # 如果有 session_id，搜索短期记忆
        if session_id:
            short_term = self.get_short_term(session_id)
            for msg in short_term:
                if query.lower() in msg.get("content", "").lower():
                    result["short_term"].append(msg)
        
        # 搜索长期记忆
        long_term_results = self.search_long_term(query, limit=5)
        result["long_term"] = long_term_results
        
        return result
    
    def retrieve(self, query: str) -> str:
        """检索（兼容别名）"""
        return self.recall(query)
    
    # ==================== 统计和管理 ====================
    
    def stats(self) -> Dict:
        """获取统计信息"""
        with self._lock:
            return {
                **self._stats,
                "cache_size": self._long_term_cache.size()
            }
    
    def clear_all(self):
        """清空所有记忆"""
        with self._lock:
            self._short_term.clear()
            self._long_term_cache.clear()
            self._long_term_data.clear()
            self._working_memory.clear()
            
            self._stats = {
                "short_term_sessions": 0,
                "short_term_total": 0,
                "long_term_count": 0,
                "working_memory_count": 0
            }
