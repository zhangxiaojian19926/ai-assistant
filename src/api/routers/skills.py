"""Skill routes."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Request, Response

from src.api.audit import record_audit_event
from src.api.schemas import SkillCallRequest, SkillCallResponse, SkillInfo
from src.errors import AppException

router = APIRouter(tags=["Skills"])


@router.get("/api/v1/skills", response_model=List[SkillInfo])
async def list_skills() -> list[SkillInfo]:
    from src.api import routes as routes_module

    registry = routes_module.get_skill_registry()
    skills = registry.list()

    return [
        SkillInfo(
            name=s["name"],
            description=s["description"],
            parameters=s.get("parameters", {}),
        )
        for s in skills
    ]


@router.post("/api/v1/skills/call", response_model=SkillCallResponse)
async def call_skill(
    request: Request,
    payload: SkillCallRequest,
    response: Response,
) -> SkillCallResponse | Response:
    from src.api import routes as routes_module

    limited = routes_module._check_rate_limit_compat(request)
    if limited is not None:
        return limited
    if payload.name not in routes_module.SKILL_WHITELIST:
        routes_module._apply_rate_limit_headers(response, request.url.path)
        return SkillCallResponse(
            success=False,
            code="SKILL_FORBIDDEN",
            message="技能不允许调用",
            error="技能不允许调用",
        )

    try:
        registry = routes_module.get_skill_registry()
        result = await registry.call(payload.name, **payload.arguments)
        routes_module._apply_rate_limit_headers(response, request.url.path)

        return SkillCallResponse(
            success=result.success,
            result={"output": result.output, "data": result.data} if result.success else None,
            error=None if result.success else "技能执行失败",
            code="OK" if result.success else "SKILL_EXECUTION_FAILED",
            message="ok" if result.success else "技能执行失败",
        )
    except AppException:
        raise
    except Exception as exc:
        routes_module._log_api_error(
            "exception",
            request,
            message="skill call failed",
            error_code="SKILL_EXECUTION_FAILED",
            status_code=500,
            exc=exc,
        )
        routes_module._apply_rate_limit_headers(response, request.url.path)
        return SkillCallResponse(
            success=False,
            code="SKILL_EXECUTION_FAILED",
            message="技能执行失败",
            error="技能执行失败",
        )
    finally:
        record_audit_event(
            request.app,
            action="skill.call",
            result="attempted",
            principal=getattr(request.state, "auth_principal", None),
            trace_id=getattr(request.state, "trace_id", None),
            details={"skill": payload.name},
        )
