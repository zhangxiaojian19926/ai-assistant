"""API 接口模块。"""

from importlib import import_module


__all__ = ["app", "get_agent", "get_skill_registry", "get_mcp"]


def __getattr__(name):
    """懒加载 routes，避免导入子模块时触发应用启动副作用。"""
    if name in __all__:
        routes = import_module(".routes", __name__)
        return getattr(routes, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
