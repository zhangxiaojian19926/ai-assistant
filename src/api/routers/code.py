"""Code execution routes."""

from __future__ import annotations

import time

from fastapi import APIRouter, Request, Response

from src.api.schemas import ExecuteRequest, ExecuteResponse
from src.errors import AppException

router = APIRouter(tags=["Code"])


@router.post("/api/v1/execute", response_model=ExecuteResponse)
async def execute(
    request: Request,
    payload: ExecuteRequest,
    response: Response,
) -> ExecuteResponse | Response:
    from src.api import routes as routes_module

    start_time = time.time()
    limited = routes_module._check_rate_limit_compat(request)
    if limited is not None:
        return limited

    try:
        sandbox = routes_module.CodeSandbox(timeout=payload.timeout, use_docker=True)
        result = await sandbox.run(payload.code, language=payload.language)
        routes_module._apply_rate_limit_headers(response, request.url.path)
        routes_module.record_audit_event(
            request.app,
            action="code.execute",
            result="success" if result.success else "failed",
            principal=getattr(request.state, "auth_principal", None),
            trace_id=getattr(request.state, "trace_id", None),
            details={"language": payload.language},
        )

        return ExecuteResponse(
            success=result.success,
            output=result.output,
            error=None if result.success else "代码执行失败",
            execution_time=result.duration,
            code="OK" if result.success else "EXECUTION_FAILED",
            message="ok" if result.success else "代码执行失败",
        )
    except AppException:
        raise
    except Exception as exc:
        routes_module._log_api_error(
            "exception",
            request,
            message="execute failed",
            error_code="EXECUTION_FAILED",
            status_code=500,
            exc=exc,
        )
        return ExecuteResponse(
            success=False,
            error="代码执行失败",
            execution_time=time.time() - start_time,
            code="EXECUTION_FAILED",
            message="代码执行失败",
        )
