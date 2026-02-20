"""
会话存储
"""

from src.memory.manager import MemoryManager


class SessionStore:
    """外置会话存储（基于 MemoryManager）"""

    def __init__(self):
        self.memory = MemoryManager()

    def get_context(self, session_id: str, query: str = None) -> str:
        return self.memory.get_context(session_id, query=query)

    def add_message(self, session_id: str, role: str, content: str):
        self.memory.add_to_short_term(session_id, {"role": role, "content": content})

    def clear_session(self, session_id: str):
        self.memory.clear_short_term(session_id)

    def stats(self):
        return self.memory.stats()
