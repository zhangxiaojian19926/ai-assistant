#!/usr/bin/env python3
"""
记忆系统测试
"""

import unittest

from src.memory.manager import MemoryManager, LRUCache


class TestMemoryManager(unittest.TestCase):
    """记忆管理器测试"""
    
    def setUp(self):
        """测试前准备"""
        self.memory = MemoryManager()
    
    def test_init(self):
        """初始化测试"""
        self.assertIsNotNone(self.memory)
        stats = self.memory.stats()
        self.assertEqual(stats["short_term_sessions"], 0)
        self.assertEqual(stats["long_term_count"], 0)
    
    # ========== 短期记忆测试 ==========
    
    def test_short_term_add(self):
        """添加短期记忆"""
        self.memory.add_to_short_term("session1", {
            "role": "user",
            "content": "你好"
        })
        
        messages = self.memory.get_short_term("session1")
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["content"], "你好")
    
    def test_short_term_capacity(self):
        """短期记忆容量限制"""
        for i in range(60):
            self.memory.add_to_short_term("session1", {
                "role": "user",
                "content": f"消息{i}"
            })
        
        messages = self.memory.get_short_term("session1")
        self.assertLessEqual(len(messages), 50)
    
    def test_short_term_clear(self):
        """清除短期记忆"""
        self.memory.add_to_short_term("session1", {"content": "test"})
        self.memory.clear_short_term("session1")
        
        messages = self.memory.get_short_term("session1")
        self.assertEqual(len(messages), 0)
    
    # ========== 长期记忆测试 ==========
    
    def test_long_term_store(self):
        """存储长期记忆"""
        memory_id = self.memory.store_to_long_term(
            "Python 是一门编程语言",
            {"category": "programming"}
        )
        
        self.assertTrue(memory_id)
        stats = self.memory.stats()
        self.assertEqual(stats["long_term_count"], 1)
    
    def test_long_term_search(self):
        """搜索长期记忆"""
        self.memory.store_to_long_term("Python 是编程语言")
        self.memory.store_to_long_term("Java 也是编程语言")
        self.memory.store_to_long_term("今天天气不错")
        
        results = self.memory.search_long_term("编程")
        self.assertGreater(len(results), 0)
    
    # ========== 工作记忆测试 ==========
    
    def test_working_memory(self):
        """工作记忆"""
        self.memory.set_working_memory("task1", {
            "step": 1,
            "status": "running"
        })
        
        state = self.memory.get_working_memory("task1")
        self.assertEqual(state["step"], 1)
        self.assertEqual(state["status"], "running")
    
    def test_working_memory_clear(self):
        """清除工作记忆"""
        self.memory.set_working_memory("task1", {"step": 1})
        self.memory.clear_working_memory("task1")
        
        state = self.memory.get_working_memory("task1")
        self.assertIsNone(state)
    
    # ========== 综合操作测试 ==========
    
    def test_remember(self):
        """记住内容"""
        self.memory.remember(
            "学习 Python",
            session_id="session1",
            store_long_term=True
        )
        
        short_term = self.memory.get_short_term("session1")
        self.assertEqual(len(short_term), 1)
        
        stats = self.memory.stats()
        self.assertEqual(stats["long_term_count"], 1)
    
    def test_recall(self):
        """回忆内容"""
        self.memory.remember("Python 是编程语言", session_id="s1", store_long_term=True)
        
        result = self.memory.recall("Python", session_id="s1")
        
        self.assertIn("short_term", result)
        self.assertIn("long_term", result)
        self.assertEqual(len(result["short_term"]), 1)
    
    def test_get_context(self):
        """获取上下文"""
        self.memory.add_to_short_term("s1", {"role": "user", "content": "你好"})
        self.memory.add_to_short_term("s1", {"role": "assistant", "content": "你好！"})
        self.memory.store_to_long_term("Python 是编程语言")
        
        context = self.memory.get_context("s1", query="Python")
        
        self.assertIn("对话历史", context)
        self.assertIn("你好", context)
        self.assertIn("Python", context)
    
    def test_stats(self):
        """统计信息"""
        self.memory.add_to_short_term("s1", {"content": "test"})
        self.memory.store_to_long_term("test content")
        self.memory.set_working_memory("t1", {"step": 1})
        
        stats = self.memory.stats()
        
        self.assertEqual(stats["short_term_sessions"], 1)
        self.assertEqual(stats["long_term_count"], 1)
        self.assertEqual(stats["working_memory_count"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)


class TestMemoryManagerCoverageExtras(unittest.TestCase):
    def setUp(self):
        self.memory = MemoryManager(max_short_term=3, max_long_term=3)

    def test_add_batch_short_term_trims_to_limit(self):
        self.memory.add_batch_to_short_term("s1", [
            {"content": "1"},
            {"content": "2"},
            {"content": "3"},
            {"content": "4"},
        ])
        msgs = self.memory.get_short_term("s1")
        self.assertEqual([m["content"] for m in msgs], ["2", "3", "4"])

    def test_get_short_term_returns_copy(self):
        self.memory.add_to_short_term("s1", {"content": "x"})
        msgs = self.memory.get_short_term("s1")
        msgs.append({"content": "tamper"})
        self.assertEqual(len(self.memory.get_short_term("s1")), 1)

    def test_get_context_without_messages_returns_empty(self):
        self.assertEqual(self.memory.get_context("unknown"), "")

    def test_store_batch_and_search_limit_and_empty_query(self):
        self.memory.store_batch_to_long_term([
            {"content": "python async await", "metadata": {"k": 1}},
            {"content": "python unittest mock", "metadata": {"k": 2}},
            {"content": "golang channels", "metadata": {"k": 3}},
        ])
        self.assertEqual(self.memory.search_long_term(""), [])
        results = self.memory.search_long_term("python mock", limit=1)
        self.assertEqual(len(results), 1)
        self.assertIn("python", results[0]["content"].lower())

    def test_working_memory_returns_copy_for_dict(self):
        self.memory.set_working_memory("t1", {"step": 1})
        state = self.memory.get_working_memory("t1")
        state["step"] = 99
        self.assertEqual(self.memory.get_working_memory("t1")["step"], 1)

    def test_retrieve_alias_and_clear_all(self):
        self.memory.remember("hello python", session_id="s1", store_long_term=True)
        result = self.memory.retrieve("python")
        self.assertIn("long_term", result)

        self.memory.clear_all()
        stats = self.memory.stats()
        self.assertEqual(stats["short_term_sessions"], 0)
        self.assertEqual(stats["long_term_count"], 0)
        self.assertEqual(stats["working_memory_count"], 0)
        self.assertEqual(stats["cache_size"], 0)


class TestLRUCache(unittest.TestCase):
    def test_lru_eviction_and_delete_clear(self):
        cache = LRUCache(max_size=2)
        cache.set("a", 1)
        cache.set("b", 2)
        self.assertEqual(cache.get("a"), 1)  # mark a as recent
        cache.set("c", 3)  # evict b

        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.size(), 2)

        cache.delete("a")
        self.assertIsNone(cache.get("a"))
        cache.clear()
        self.assertEqual(cache.size(), 0)
