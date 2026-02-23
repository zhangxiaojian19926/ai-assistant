"""SessionStore 与 api.__getattr__ 边界覆盖测试"""

import pytest

from src.agent.session_store import SessionStore
from src import api as api_module


def test_session_store_methods_delegate_and_update_stats():
    store = SessionStore()

    store.add_message("s1", "user", "hello")
    store.add_message("s1", "assistant", "world")
    context = store.get_context("s1")
    assert "hello" in context
    assert "world" in context

    stats = store.stats()
    assert stats["short_term_sessions"] == 1
    assert stats["short_term_total"] == 2

    store.clear_session("s1")
    assert store.stats()["short_term_total"] == 0


def test_api_module_getattr_unknown_name_raises():
    with pytest.raises(AttributeError):
        getattr(api_module, "not_exists_symbol")
