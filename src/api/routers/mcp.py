"""MCP routes."""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter(tags=["MCP"])


@router.get("/api/v1/mcp/tools")
async def list_mcp_tools() -> object:
    from src.api import routes as routes_module

    mcp = routes_module.get_mcp()
    return mcp.list_tools()


@router.get("/api/v1/mcp/resources")
async def list_mcp_resources() -> object:
    from src.api import routes as routes_module

    mcp = routes_module.get_mcp()
    return mcp.list_resources()


@router.get("/api/v1/mcp/prompts")
async def list_mcp_prompts() -> object:
    from src.api import routes as routes_module

    mcp = routes_module.get_mcp()
    return mcp.list_prompts()
