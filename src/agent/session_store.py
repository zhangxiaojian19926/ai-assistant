"""
会话存储
"""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from src.memory.manager import MemoryManager

try:  # pragma: no cover - 由测试通过 monkeypatch 覆盖
    import redis  # type: ignore
except Exception:  # pragma: no cover
    redis = None


@dataclass
class RedisPoolConfig:
    """Redis 连接池配置"""

    max_connections: int = int(os.getenv("SESSION_REDIS_MAX_CONNECTIONS", "10"))
    socket_timeout: float = float(os.getenv("SESSION_REDIS_SOCKET_TIMEOUT", "1.0"))
    socket_connect_timeout: float = float(
        os.getenv("SESSION_REDIS_CONNECT_TIMEOUT", "1.0")
    )
    health_check_interval: int = int(
        os.getenv("SESSION_REDIS_HEALTH_CHECK_INTERVAL", "30")
    )


class _InMemoryKVStore:
    """Redis 不可用时的轻量降级实现（支持 TTL）"""

    def __init__(self, time_fn: Callable[[], float] | None = None):
        self._data: Dict[str, tuple[str, Optional[float]]] = {}
        self._lock = threading.RLock()
        self._time_fn = time_fn or time.time

    def set(self, key: str, payload: str, ttl: Optional[int] = None) -> bool:
        expires_at = None if ttl is None else self._time_fn() + max(0, ttl)
        with self._lock:
            self._data[key] = (payload, expires_at)
        return True

    def get(self, key: str) -> Optional[str]:
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            payload, expires_at = item
            if expires_at is not None and self._time_fn() >= expires_at:
                self._data.pop(key, None)
                return None
            return payload

    def delete(self, key: str) -> bool:
        with self._lock:
            return self._data.pop(key, None) is not None

    def ping(self) -> bool:
        return True

    def size(self) -> int:
        with self._lock:
            # 懒清理
            for key in list(self._data.keys()):
                self.get(key)
            return len(self._data)


class RedisSessionStore:
    """基于 Redis 的会话键值存储，Redis 不可用时自动降级到内存"""

    def __init__(
        self,
        redis_url: str | None = None,
        *,
        default_ttl: Optional[int] = None,
        pool_config: Optional[RedisPoolConfig] = None,
        time_fn: Callable[[], float] | None = None,
    ):
        self.redis_url = (
            redis_url or os.getenv("SESSION_REDIS_URL", "redis://localhost:6379/0")
        )
        self.default_ttl = default_ttl
        self.pool_config = pool_config or RedisPoolConfig()
        self._time_fn = time_fn or time.time
        self._fallback = _InMemoryKVStore(time_fn=self._time_fn)
        self._client = None
        self._pool = None
        self.is_redis_enabled = False
        self.using_fallback = True
        self._connect()

    def _connect(self) -> None:
        if redis is None:
            self._set_fallback()
            return
        try:
            pool_cls = getattr(redis, "ConnectionPool")
            if hasattr(pool_cls, "from_url"):
                self._pool = pool_cls.from_url(
                    self.redis_url,
                    max_connections=self.pool_config.max_connections,
                    socket_timeout=self.pool_config.socket_timeout,
                    socket_connect_timeout=self.pool_config.socket_connect_timeout,
                    health_check_interval=self.pool_config.health_check_interval,
                    decode_responses=False,
                )
            else:  # 兼容简化 stub
                self._pool = pool_cls(self.redis_url)
            self._client = redis.Redis(connection_pool=self._pool)
            self._client.ping()
            self.is_redis_enabled = True
            self.using_fallback = False
        except Exception:
            self._set_fallback()

    def _set_fallback(self) -> None:
        self._client = None
        self._pool = None
        self.is_redis_enabled = False
        self.using_fallback = True

    @staticmethod
    def _serialize(value: Any) -> str:
        return json.dumps(value, ensure_ascii=False)

    @staticmethod
    def _deserialize(value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        if isinstance(value, str):
            return json.loads(value)
        return value

    def health_check(self) -> bool:
        if self._client is not None:
            try:
                return bool(self._client.ping())
            except Exception:
                self._set_fallback()
                return False
        return self._fallback.ping()

    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> bool:
        payload = self._serialize(value)
        ttl = self.default_ttl if ttl is None else ttl
        if self._client is not None:
            try:
                if ttl is not None:
                    self._client.setex(key, int(ttl), payload)
                else:
                    self._client.set(key, payload)
                return True
            except Exception:
                self._set_fallback()
        return self._fallback.set(key, payload, ttl=ttl)

    def get(self, key: str) -> Any:
        raw = None
        if self._client is not None:
            try:
                raw = self._client.get(key)
            except Exception:
                self._set_fallback()
        else:
            raw = self._fallback.get(key)
        return self._deserialize(raw)

    def delete(self, key: str) -> bool:
        if self._client is not None:
            try:
                return bool(self._client.delete(key))
            except Exception:
                self._set_fallback()
        return self._fallback.delete(key)

    def stats(self) -> Dict[str, Any]:
        return {
            "backend": "redis" if self._client is not None else "memory",
            "redis_enabled": self.is_redis_enabled,
            "using_fallback": self.using_fallback,
            "healthy": self.health_check(),
            "pool_max_connections": self.pool_config.max_connections,
            "fallback_size": self._fallback.size() if self.using_fallback else 0,
        }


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
