import time

from src.agent import session_store as session_store_module


class _FakeClock:
    def __init__(self):
        self.now = 1000.0

    def time(self):
        return self.now

    def advance(self, seconds: float):
        self.now += seconds


class _FakeRedisClient:
    def __init__(self, *, clock=None):
        self._clock = clock or time
        self._store = {}
        self.ping_calls = 0

    def ping(self):
        self.ping_calls += 1
        return True

    def set(self, key, value):
        self._store[key] = (value, None)
        return True

    def setex(self, key, ttl, value):
        self._store[key] = (value, self._clock.time() + ttl)
        return True

    def get(self, key):
        item = self._store.get(key)
        if item is None:
            return None
        value, expires_at = item
        if expires_at is not None and self._clock.time() >= expires_at:
            self._store.pop(key, None)
            return None
        if isinstance(value, str):
            return value.encode("utf-8")
        return value

    def delete(self, key):
        return 1 if self._store.pop(key, None) is not None else 0


class _FakeRedisModule:
    def __init__(self, client):
        self._client = client

        class _Pool:
            @classmethod
            def from_url(cls, *args, **kwargs):
                return {"args": args, "kwargs": kwargs}

        self.ConnectionPool = _Pool

    def Redis(self, connection_pool=None):
        return self._client


def test_session_store_redis_connection(monkeypatch):
    fake_client = _FakeRedisClient()
    monkeypatch.setattr(
        session_store_module, "redis", _FakeRedisModule(fake_client), raising=False
    )

    store = session_store_module.RedisSessionStore(redis_url="redis://localhost:6379/0")

    assert store.is_redis_enabled is True
    assert store.using_fallback is False
    assert store.health_check() is True
    assert fake_client.ping_calls >= 1


def test_session_store_set_get(monkeypatch):
    fake_client = _FakeRedisClient()
    monkeypatch.setattr(
        session_store_module, "redis", _FakeRedisModule(fake_client), raising=False
    )

    store = session_store_module.RedisSessionStore(redis_url="redis://localhost:6379/0")
    payload = {"messages": [{"role": "user", "content": "hello"}]}

    assert store.set("session:s1", payload) is True
    assert store.get("session:s1") == payload
    assert store.delete("session:s1") is True
    assert store.get("session:s1") is None


def test_session_store_ttl(monkeypatch):
    clock = _FakeClock()
    fake_client = _FakeRedisClient(clock=clock)
    monkeypatch.setattr(
        session_store_module, "redis", _FakeRedisModule(fake_client), raising=False
    )

    store = session_store_module.RedisSessionStore(
        redis_url="redis://localhost:6379/0", time_fn=clock.time
    )
    assert store.set("session:ttl", {"x": 1}, ttl=5) is True
    assert store.get("session:ttl") == {"x": 1}

    clock.advance(6)
    assert store.get("session:ttl") is None


def test_session_store_fallback_to_memory(monkeypatch):
    class _BrokenRedisModule:
        class ConnectionPool:
            @classmethod
            def from_url(cls, *args, **kwargs):
                return object()

        @staticmethod
        def Redis(connection_pool=None):
            raise RuntimeError("redis unavailable")

    monkeypatch.setattr(
        session_store_module, "redis", _BrokenRedisModule(), raising=False
    )

    store = session_store_module.RedisSessionStore(redis_url="redis://localhost:6379/0")

    assert store.using_fallback is True
    assert store.set("session:fallback", {"ok": True}, ttl=10) is True
    assert store.get("session:fallback") == {"ok": True}
    assert store.delete("session:fallback") is True
    assert store.get("session:fallback") is None
