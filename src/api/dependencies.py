"""API 依赖提供模块（第一阶段拆分入口，兼容 routes 导出）。"""

from src.api.routes import get_agent, get_skill_registry, get_mcp  # noqa: F401
