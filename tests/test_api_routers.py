import importlib


def _route_paths(app):
    return {
        (tuple(sorted(getattr(route, "methods", set()))), getattr(route, "path", None))
        for route in app.routes
        if getattr(route, "path", None)
    }


def test_health_router_imports():
    module = importlib.import_module("src.api.routers.health")
    assert hasattr(module, "router")


def test_metrics_router_imports():
    module = importlib.import_module("src.api.routers.metrics")
    assert hasattr(module, "router")


def test_chat_router_imports():
    module = importlib.import_module("src.api.routers.chat")
    assert hasattr(module, "router")


def test_routers_mount_correctly():
    from src.api.routes import app

    paths = _route_paths(app)

    assert (("GET",), "/health") in paths
    assert (("GET",), "/ready") in paths
    assert (("GET",), "/metrics") in paths
    assert (("POST",), "/api/v1/chat") in paths
    assert (("POST",), "/api/v1/execute") in paths
    assert (("GET",), "/api/v1/skills") in paths
    assert (("POST",), "/api/v1/skills/call") in paths
    assert (("GET",), "/api/v1/mcp/tools") in paths
    assert (("GET",), "/api/v1/mcp/resources") in paths
    assert (("GET",), "/api/v1/mcp/prompts") in paths
